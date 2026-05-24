"""
A-万用卡 配套插件（Universal Card Helper）

功能：
- 在保存 A-万用卡 类型的笔记时，自动检测「正面内容」字段
- 如果没有 cloze 标记（{{c数字::...}}），自动在末尾插入不可见的 cloze
- 用户完全无感，不需要手动添加空 cloze 标记
"""

import re
from aqt import gui_hooks

MODEL_NAME = "A-万用卡"
FRONT_FIELD = "正面内容"
CLOZE_PATTERN = re.compile(r'\{\{c\d+::')
EMPTY_CLOZE = '<span class="auto-cloze">{{c1::}}</span>'


def _auto_insert_empty_cloze(note):
    """Check if the note is A-万用卡 type and auto-insert empty cloze if needed."""
    model = note.note_type()
    if model is None or model['name'] != MODEL_NAME:
        return

    # Find the 正面内容 field index
    field_idx = None
    for i, fld in enumerate(model['flds']):
        if fld['name'] == FRONT_FIELD:
            field_idx = i
            break

    if field_idx is None:
        return

    front_content = note.fields[field_idx]

    # Check if there's already a cloze marker
    if CLOZE_PATTERN.search(front_content):
        return

    # No cloze found - append invisible empty cloze
    note.fields[field_idx] = front_content + EMPTY_CLOZE


def on_add_will_add_note(problem, note):
    """Hook: fires BEFORE a note is added from the Add dialog."""
    _auto_insert_empty_cloze(note)
    return problem


def on_editor_did_unfocus_field(changed, note, field_idx):
    """Hook: fires when a field loses focus in the editor."""
    _auto_insert_empty_cloze(note)
    return changed


# Register hooks
gui_hooks.add_cards_will_add_note.append(on_add_will_add_note)
gui_hooks.editor_did_unfocus_field.append(on_editor_did_unfocus_field)
