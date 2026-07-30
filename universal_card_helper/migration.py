"""One-time, explicit migration from supported legacy note types to native A/B."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime

from .schema import (
    A_MODEL_NAME,
    B_MODEL_NAME,
    CSS,
    LEGACY_CLOZE_MODEL_NAME,
    LEGACY_QA_MODEL_NAME,
    MIGRATION_SOURCES,
    MODEL_SPECS,
    map_source_fields,
    meaningful_cloze_numbers,
)


CARD_STATE_FIELDS = ("id", "nid", "did", "ord", "type", "queue", "due", "ivl", "factor", "reps", "lapses")


@dataclass
class PlannedNote:
    note_id: int
    guid: str
    tags: list[str]
    source_model: str
    source_fields: dict[str, str]
    target_model: str
    target_fields: dict[str, str]
    cloze_numbers: list[int]
    cards: list[dict]
    revlog_counts: dict[str, int]


@dataclass
class MigrationPlan:
    source_models: list[str] = field(default_factory=list)
    notes: list[PlannedNote] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    already_migrated: bool = False

    @property
    def a_notes(self):
        return [note for note in self.notes if note.target_model == A_MODEL_NAME]

    @property
    def b_notes(self):
        return [note for note in self.notes if note.target_model == B_MODEL_NAME]

    @property
    def card_count(self):
        return sum(len(note.cards) for note in self.notes)

    def to_dict(self):
        return {
            "created_at": datetime.now().astimezone().isoformat(),
            "source_models": self.source_models,
            "already_migrated": self.already_migrated,
            "blockers": self.blockers,
            "warnings": self.warnings,
            "notes": [asdict(note) for note in self.notes],
        }


def _note_field_dict(note):
    model = note.note_type()
    return {field["name"]: note.fields[index] for index, field in enumerate(model["flds"])}


def _card_state(card):
    return {name: int(getattr(card, name)) for name in CARD_STATE_FIELDS}


def _revlog_count(col, card_id):
    return int(col.db.scalar("select count() from revlog where cid = ?", card_id) or 0)


def _field_names(model):
    return tuple(field["name"] for field in model["flds"])


def _model_contract_errors(model, spec):
    errors = []
    if model["name"] != spec["name"]:
        errors.append(f"笔记类型名称不符：{model['name']}")
    if model["type"] != spec["type"]:
        errors.append(f"{spec['name']} 的类型不符")
    if _field_names(model) != tuple(spec["fields"]):
        errors.append(f"{spec['name']} 的字段不符：{_field_names(model)}")
    templates = model.get("tmpls") or []
    if len(templates) != 1:
        errors.append(f"{spec['name']} 必须只有一个模板")
    elif templates[0].get("qfmt") != spec["qfmt"] or templates[0].get("afmt") != spec["afmt"]:
        errors.append(f"{spec['name']} 的模板内容不符")
    return errors


def _validate_target_contracts(col, plan):
    for spec in MODEL_SPECS.values():
        by_name = col.models.by_name(spec["name"])
        if by_name:
            plan.blockers.extend(_model_contract_errors(by_name, spec))


def build_migration_plan(col):
    plan = MigrationPlan()
    _validate_target_contracts(col, plan)
    for source_name, source_spec in MIGRATION_SOURCES.items():
        source_model = col.models.by_name(source_name)
        if source_model is None:
            continue
        plan.source_models.append(source_name)
        note_ids = list(col.find_notes(f'note:"{source_name}"'))
        if not note_ids:
            plan.warnings.append(f"{source_name} 已经没有笔记")
            continue

        for note_id in note_ids:
            note = col.get_note(note_id)
            source_fields = _note_field_dict(note)
            missing = [name for name in source_spec["fields"] if name not in source_fields]
            if missing:
                plan.blockers.append(
                    f"{source_name} / Note {int(note_id)} 缺少旧字段：{', '.join(missing)}"
                )
                continue

            target_model, target_fields = map_source_fields(source_name, source_fields)
            cloze_numbers = list(meaningful_cloze_numbers(target_fields["front"]))
            cards = [_card_state(col.get_card(card_id)) for card_id in col.card_ids_of_note(note_id)]
            expected_ords = {0} if target_model == A_MODEL_NAME else {number - 1 for number in cloze_numbers}
            actual_ords = {card["ord"] for card in cards}
            if actual_ords != expected_ords:
                plan.blockers.append(
                    f"{source_name} / Note {int(note_id)} 卡片 ord 将变化："
                    f"当前 {sorted(actual_ords)}，目标 {sorted(expected_ords)}"
                )
            if not target_fields["front"].strip():
                plan.blockers.append(f"{source_name} / Note {int(note_id)} 清理后 front 为空")
            if source_name == LEGACY_QA_MODEL_NAME and source_fields["正反"].strip():
                plan.blockers.append(
                    f"{source_name} / Note {int(note_id)} 含正反标记，A 无法保留反向卡语义"
                )
            if source_name == LEGACY_CLOZE_MODEL_NAME and not cloze_numbers:
                plan.blockers.append(f"{source_name} / Note {int(note_id)} 没有真实 cloze")

            plan.notes.append(
                PlannedNote(
                    note_id=int(note_id),
                    guid=str(note.guid),
                    tags=list(note.tags),
                    source_model=source_name,
                    source_fields=source_fields,
                    target_model=target_model,
                    target_fields=target_fields,
                    cloze_numbers=cloze_numbers,
                    cards=cards,
                    revlog_counts={str(card["id"]): _revlog_count(col, card["id"]) for card in cards},
                )
            )

    if not plan.source_models:
        targets_ready = all(col.models.by_name(spec["name"]) for spec in MODEL_SPECS.values())
        plan.already_migrated = targets_ready and not plan.blockers
        if not plan.already_migrated:
            plan.blockers.append("找不到支持的旧笔记类型，且 A/B 契约不完整")

    return plan


def format_plan_summary(plan):
    source_counts = {
        source_name: sum(1 for note in plan.notes if note.source_model == source_name)
        for source_name in plan.source_models
    }
    lines = [
        "A/B 迁移 dry-run",
        "",
        "源笔记类型：" + ("、".join(plan.source_models) or "无"),
        f"笔记：{len(plan.notes)}",
        f"A（Standard）：{len(plan.a_notes)}",
        f"B（Cloze）：{len(plan.b_notes)}",
        f"现有卡片：{plan.card_count}",
        f"阻断项：{len(plan.blockers)}",
        f"警告：{len(plan.warnings)}",
    ]
    if source_counts:
        lines.extend(["", "按来源：", *[f"- {name}：{count}" for name, count in source_counts.items()]])
    if plan.already_migrated:
        lines.extend(["", "状态：已迁移，无需重复执行。"])
    if plan.blockers:
        lines.extend(["", "阻断项：", *[f"- {item}" for item in plan.blockers]])
    if plan.warnings:
        lines.extend(["", "警告：", *[f"- {item}" for item in plan.warnings]])
    return "\n".join(lines)


def write_audit_snapshot(plan, backup_folder):
    os.makedirs(backup_folder, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(backup_folder, f"universal-card-migration-{timestamp}.json")
    with open(path, "w", encoding="utf-8") as output:
        json.dump(plan.to_dict(), output, ensure_ascii=False, indent=2)
    return path


def _build_target_model(col, spec):
    model = col.models.new(spec["name"])
    model["type"] = spec["type"]
    model["flds"] = []
    model["tmpls"] = []
    for name in spec["fields"]:
        col.models.add_field(model, col.models.new_field(name))
    template = col.models.new_template(spec["name"])
    template["qfmt"] = spec["qfmt"]
    template["afmt"] = spec["afmt"]
    col.models.add_template(model, template)
    model["css"] = CSS
    model["req"] = [[0, "any", [0]]]
    return model


def _install_target_models(col):
    created = []
    for spec in MODEL_SPECS.values():
        existing = col.models.by_name(spec["name"])
        if existing is not None:
            errors = _model_contract_errors(existing, spec)
            if errors:
                raise RuntimeError("; ".join(errors))
            continue
        model = _build_target_model(col, spec)
        col.models.add(model)
        created.append(spec["name"])
    return created


def _change_notes_to_target(col, source_model, target_name, planned_notes, field_map):
    if not planned_notes:
        return
    target_model = col.models.by_name(target_name)
    info = col.models.change_notetype_info(
        old_notetype_id=source_model["id"], new_notetype_id=target_model["id"]
    )
    request = info.input
    del request.new_fields[:]
    request.new_fields.extend(field_map)
    request.note_ids.extend([planned.note_id for planned in planned_notes])
    col.models.change_notetype_of_notes(request)


def _apply_target_fields(col, plan):
    notes = []
    for planned in plan.notes:
        note = col.get_note(planned.note_id)
        for name, value in planned.target_fields.items():
            note[name] = value
        notes.append(note)
    if notes:
        col.update_notes(notes)


def _verify_migration(col, plan):
    failures = []
    for planned in plan.notes:
        note = col.get_note(planned.note_id)
        model = note.note_type()
        if model["name"] != planned.target_model:
            failures.append(f"Note {planned.note_id} 目标类型不符")
        if str(note.guid) != planned.guid or list(note.tags) != planned.tags:
            failures.append(f"Note {planned.note_id} GUID/tags 发生变化")
        for name, value in planned.target_fields.items():
            if note[name] != value:
                failures.append(f"Note {planned.note_id} 字段 {name} 不符")

        expected_cards = {card["id"]: card for card in planned.cards}
        actual_cards = {
            int(card_id): _card_state(col.get_card(card_id))
            for card_id in col.card_ids_of_note(planned.note_id)
        }
        if set(actual_cards) != set(expected_cards):
            failures.append(f"Note {planned.note_id} card ID 发生变化")
            continue
        for card_id, expected in expected_cards.items():
            if actual_cards[card_id] != expected:
                failures.append(f"Card {card_id} 排程字段发生变化")
            if _revlog_count(col, card_id) != planned.revlog_counts[str(card_id)]:
                failures.append(f"Card {card_id} revlog 数量发生变化")
    return failures


def _remove_empty_created_models(col, names):
    for name in names:
        model = col.models.by_name(name)
        if model and not col.find_notes(f'note:"{name}"'):
            col.models.remove(model["id"])


def execute_migration(col, plan):
    if plan.blockers:
        raise RuntimeError("迁移被 dry-run 阻断")
    if plan.already_migrated:
        return {"already_migrated": True, "a_notes": 0, "b_notes": 0, "cards": 0}
    if not plan.notes:
        raise RuntimeError("没有可迁移笔记")

    source_models = {}
    for source_name in plan.source_models:
        source_model = col.models.by_name(source_name)
        if source_model is None:
            raise RuntimeError(f"找不到 {source_name}")
        source_models[source_name] = source_model

    created_models = _install_target_models(col)
    undo_id = col.add_custom_undo_entry("A/B 万用卡迁移")
    merged = False
    try:
        for source_name, source_model in source_models.items():
            source_spec = MIGRATION_SOURCES[source_name]
            for target_name in (A_MODEL_NAME, B_MODEL_NAME):
                planned_notes = [
                    note
                    for note in plan.notes
                    if note.source_model == source_name and note.target_model == target_name
                ]
                if not planned_notes:
                    continue
                _change_notes_to_target(
                    col,
                    source_model,
                    target_name,
                    planned_notes,
                    source_spec["field_maps"][target_name],
                )
        _apply_target_fields(col, plan)
        failures = _verify_migration(col, plan)
        if failures:
            raise RuntimeError("; ".join(failures))
        for source_name, source_model in source_models.items():
            remaining = col.find_notes(f'note:"{source_name}"')
            if remaining:
                raise RuntimeError(f"{source_name} 仍有 {len(remaining)} 条笔记")
            col.models.remove(source_model["id"])
        col.merge_undo_entries(undo_id)
        merged = True
    except Exception:
        try:
            if not merged:
                col.merge_undo_entries(undo_id)
            col.undo()
        except Exception:
            pass
        _remove_empty_created_models(col, created_models)
        raise

    return {
        "already_migrated": False,
        "a_notes": len(plan.a_notes),
        "b_notes": len(plan.b_notes),
        "cards": plan.card_count,
        "created_models": created_models,
    }


_ACTIONS = []


def register_menu():
    from aqt import mw
    from aqt.qt import QAction
    from aqt.utils import askUser, showText, showWarning

    def analyze():
        showText(format_plan_summary(build_migration_plan(mw.col)), parent=mw)

    def migrate():
        plan = build_migration_plan(mw.col)
        summary = format_plan_summary(plan)
        if plan.blockers:
            showWarning(summary, parent=mw)
            return
        if plan.already_migrated:
            showText(summary, parent=mw)
            return
        confirmation = summary + "\n\n将先创建 Anki 原生完整备份和 JSON 审计清单，然后迁移。是否继续？"
        if not askUser(confirmation, parent=mw):
            return
        try:
            mw.create_backup_now()
            snapshot_path = write_audit_snapshot(plan, mw.pm.backupFolder())
            report = execute_migration(mw.col, plan)
            mw.reset()
            showText(
                "迁移完成。\n\n"
                f"A：{report['a_notes']} 条\n"
                f"B：{report['b_notes']} 条\n"
                f"卡片：{report['cards']} 张\n"
                f"JSON 审计清单：{snapshot_path}\n\n"
                "请先验证卡片，再卸载 universal_card_helper 并完整同步。",
                parent=mw,
            )
        except Exception as error:
            showWarning(f"迁移失败，已尝试撤销。\n\n{error}", parent=mw)

    for label, callback in (
        ("A/B 万用卡：迁移分析（只读）", analyze),
        ("A/B 万用卡：执行一次性迁移…", migrate),
    ):
        action = QAction(label, mw)
        action.triggered.connect(callback)
        mw.form.menuTools.addAction(action)
        _ACTIONS.append(action)
