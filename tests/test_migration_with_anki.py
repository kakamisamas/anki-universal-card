"""Integration tests; run with Anki's bundled Python when available."""

import shutil
import tempfile
import time
import unittest
from pathlib import Path

try:
    from anki.collection import Collection, ImportAnkiPackageRequest
except ImportError:
    Collection = None
    ImportAnkiPackageRequest = None

from universal_card_helper.migration import build_migration_plan, execute_migration
from universal_card_helper.schema import (
    LEGACY_CLOZE_FIELDS,
    LEGACY_CLOZE_MODEL_NAME,
    LEGACY_FIELDS,
    LEGACY_IREAD_FIELDS,
    LEGACY_IREAD_MODEL_NAME,
    LEGACY_MODEL_NAME,
    LEGACY_QA_FIELDS,
    LEGACY_QA_MODEL_NAME,
)


@unittest.skipUnless(Collection is not None, "requires Anki's bundled Python")
class MigrationIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="universal-card-migration-test-")
        self.collection = Collection(self.directory + "/collection.anki2")
        self.legacy_model = self.collection.models.new(LEGACY_MODEL_NAME)
        self.legacy_model["type"] = 1
        for field_name in LEGACY_FIELDS:
            self.collection.models.add_field(
                self.legacy_model, self.collection.models.new_field(field_name)
            )
        template = self.collection.models.new_template(LEGACY_MODEL_NAME)
        template["qfmt"] = "{{cloze:正面内容}}"
        template["afmt"] = "{{cloze:正面内容}}"
        self.collection.models.add_template(self.legacy_model, template)
        self.collection.models.add(self.legacy_model)

    def tearDown(self):
        self.collection.close()
        shutil.rmtree(self.directory, ignore_errors=True)

    def _add_note(self, values):
        note = self.collection.new_note(self.legacy_model)
        for name, value in zip(LEGACY_FIELDS, values):
            note[name] = value
        note.tags = ["迁移测试", "知识::测试"]
        self.collection.add_note(note, 1)
        return int(note.id)

    def _create_model(self, name, fields, model_type, templates):
        model = self.collection.models.new(name)
        model["type"] = model_type
        for field_name in fields:
            self.collection.models.add_field(model, self.collection.models.new_field(field_name))
        for template_name, qfmt, afmt in templates:
            template = self.collection.models.new_template(template_name)
            template["qfmt"] = qfmt
            template["afmt"] = afmt
            self.collection.models.add_template(model, template)
        self.collection.models.add(model)
        return model

    def _add_to_model(self, model, fields, values):
        note = self.collection.new_note(model)
        for name, value in zip(fields, values):
            note[name] = value
        note.tags = ["旧类型", "迁移::集成"]
        self.collection.add_note(note, 1)
        return int(note.id)

    def _set_review_state(self, note_ids):
        states = {}
        for note_id in note_ids:
            for card_id in self.collection.card_ids_of_note(note_id):
                card = self.collection.get_card(card_id)
                card.queue = 2
                card.type = 2
                card.due = 456
                card.ivl = 31
                card.factor = 2375
                card.reps = 12
                self.collection.update_card(card)
                states[int(card_id)] = (
                    int(card.nid),
                    int(card.ord),
                    int(card.queue),
                    int(card.type),
                    int(card.due),
                    int(card.ivl),
                    int(card.factor),
                    int(card.reps),
                )
                self.collection.db.execute(
                    "insert into revlog values (?,?,?,?,?,?,?,?,?)",
                    int(time.time() * 1000) + len(states),
                    int(card_id),
                    -1,
                    3,
                    31,
                    20,
                    2375,
                    1000,
                    1,
                )
        return states

    def test_migration_preserves_note_cards_scheduling_and_revlog(self):
        a_note_id = self._add_note(
            [
                '问题<span class="auto-cloze">{{c1::}}</span>',
                "答案",
                "扩展",
                "编码",
                "例子",
                "来源",
                "meta-a",
            ]
        )
        b_note_id = self._add_note(
            ["{{c1::一}}与{{c2::二}}", "旧背面", "扩展", "编码", "例子", "来源", "meta-b"]
        )
        original_cards = {}
        for note_id in (a_note_id, b_note_id):
            for card_id in self.collection.card_ids_of_note(note_id):
                card = self.collection.get_card(card_id)
                card.queue = 2
                card.type = 2
                card.due = 123
                card.ivl = 17
                card.factor = 2450
                card.reps = 9
                self.collection.update_card(card)
                original_cards[int(card_id)] = (
                    int(card.queue), int(card.type), int(card.due), int(card.ivl), int(card.factor), int(card.reps)
                )
                self.collection.db.execute(
                    "insert into revlog values (?,?,?,?,?,?,?,?,?)",
                    int(time.time() * 1000) + len(original_cards),
                    int(card_id),
                    -1,
                    3,
                    17,
                    10,
                    2450,
                    1000,
                    1,
                )

        plan = build_migration_plan(self.collection)
        self.assertEqual(plan.blockers, [])
        self.assertEqual((len(plan.a_notes), len(plan.b_notes), plan.card_count), (1, 1, 3))
        report = execute_migration(self.collection, plan)
        self.assertEqual((report["a_notes"], report["b_notes"], report["cards"]), (1, 1, 3))
        self.assertIsNone(self.collection.models.by_name(LEGACY_MODEL_NAME))
        self.assertEqual(self.collection.get_note(a_note_id).note_type()["name"], "A")
        self.assertEqual(self.collection.get_note(b_note_id).note_type()["name"], "B")
        self.assertEqual(self.collection.get_note(a_note_id)["front"], "问题")
        self.assertEqual(self.collection.get_note(b_note_id)["note"], "旧背面<hr>扩展<hr>例子")

        for card_id, expected in original_cards.items():
            card = self.collection.get_card(card_id)
            actual = (
                int(card.queue), int(card.type), int(card.due), int(card.ivl), int(card.factor), int(card.reps)
            )
            self.assertEqual(actual, expected)
            self.assertEqual(
                self.collection.db.scalar("select count() from revlog where cid = ?", card_id), 1
            )

        self.collection.undo()
        self.assertIsNotNone(self.collection.models.by_name(LEGACY_MODEL_NAME))
        self.assertEqual(self.collection.get_note(a_note_id).note_type()["name"], LEGACY_MODEL_NAME)
        self.assertEqual(self.collection.get_note(b_note_id).note_type()["name"], LEGACY_MODEL_NAME)
        self.assertEqual(
            {int(card_id) for card_id in self.collection.card_ids_of_note(b_note_id)},
            {card_id for card_id in original_cards if int(self.collection.get_card(card_id).nid) == b_note_id},
        )

    def test_legacy_question_cloze_and_iread_migrate_together(self):
        qa_model = self._create_model(
            LEGACY_QA_MODEL_NAME,
            LEGACY_QA_FIELDS,
            0,
            (
                ("正面>>背面", "{{问题Question}}", "{{问题Question}}<hr>{{答案Answer}}"),
                ("背面>>正面", "{{#正反}}{{答案Answer}}{{/正反}}", "{{答案Answer}}<hr>{{问题Question}}"),
            ),
        )
        cloze_model = self._create_model(
            LEGACY_CLOZE_MODEL_NAME,
            LEGACY_CLOZE_FIELDS,
            1,
            (("填空题", "{{cloze:文字}}", "{{cloze:文字}}"),),
        )
        iread_model = self._create_model(
            LEGACY_IREAD_MODEL_NAME,
            LEGACY_IREAD_FIELDS,
            0,
            (("IRead2 review", "{{Text}}", "{{Text}}"),),
        )

        qa_note_id = self._add_to_model(
            qa_model,
            LEGACY_QA_FIELDS,
            ["旧问题", "旧答案", "扩展", "编码", "例子", "", "问答来源", "qa-meta"],
        )
        cloze_note_id = self._add_to_model(
            cloze_model,
            LEGACY_CLOZE_FIELDS,
            ["{{c1::一}}与{{c2::二}}", "填空扩展", "填空编码", "", "填空来源", "cloze-meta"],
        )
        iread_note_id = self._add_to_model(
            iread_model,
            LEGACY_IREAD_FIELDS,
            ["阅读正文", "阅读来源", "阅读编码", "阅读例子", "阅读拓展", "iread-meta"],
        )
        original_states = self._set_review_state((qa_note_id, cloze_note_id, iread_note_id))

        plan = build_migration_plan(self.collection)
        self.assertEqual(plan.blockers, [])
        self.assertEqual((len(plan.a_notes), len(plan.b_notes), plan.card_count), (2, 1, 4))
        report = execute_migration(self.collection, plan)
        self.assertEqual((report["a_notes"], report["b_notes"], report["cards"]), (2, 1, 4))

        for old_name in (
            LEGACY_MODEL_NAME,
            LEGACY_QA_MODEL_NAME,
            LEGACY_CLOZE_MODEL_NAME,
            LEGACY_IREAD_MODEL_NAME,
        ):
            self.assertIsNone(self.collection.models.by_name(old_name))
        qa_note = self.collection.get_note(qa_note_id)
        cloze_note = self.collection.get_note(cloze_note_id)
        iread_note = self.collection.get_note(iread_note_id)
        self.assertEqual(qa_note.note_type()["name"], "A")
        self.assertEqual(qa_note["front"], "旧问题")
        self.assertEqual(qa_note["back"], "旧答案")
        self.assertEqual(qa_note["note"], "扩展<hr>例子")
        self.assertEqual(cloze_note.note_type()["name"], "B")
        self.assertEqual(cloze_note["front"], "{{c1::一}}与{{c2::二}}")
        self.assertEqual(iread_note.note_type()["name"], "A")
        self.assertEqual(iread_note["back"], "")
        self.assertEqual(iread_note["note"], "阅读拓展<hr>阅读例子")

        for card_id, expected in original_states.items():
            card = self.collection.get_card(card_id)
            actual = (
                int(card.nid),
                int(card.ord),
                int(card.queue),
                int(card.type),
                int(card.due),
                int(card.ivl),
                int(card.factor),
                int(card.reps),
            )
            self.assertEqual(actual, expected)
            self.assertEqual(
                self.collection.db.scalar("select count() from revlog where cid = ?", card_id), 1
            )

        self.collection.undo()
        self.assertEqual(self.collection.get_note(qa_note_id).note_type()["name"], LEGACY_QA_MODEL_NAME)
        self.assertEqual(
            self.collection.get_note(cloze_note_id).note_type()["name"], LEGACY_CLOZE_MODEL_NAME
        )
        self.assertEqual(
            self.collection.get_note(iread_note_id).note_type()["name"], LEGACY_IREAD_MODEL_NAME
        )


@unittest.skipUnless(Collection is not None, "requires Anki's bundled Python")
class ApkgImportIntegrationTest(unittest.TestCase):
    def test_current_anki_backend_imports_generated_package(self):
        directory = tempfile.mkdtemp(prefix="universal-card-apkg-import-test-")
        collection = Collection(directory + "/collection.anki2")
        try:
            package_path = Path(__file__).resolve().parents[1] / "A-万用卡.apkg"
            collection.import_anki_package(
                ImportAnkiPackageRequest(package_path=str(package_path))
            )
            self.assertIsNotNone(collection.models.by_name("A"))
            self.assertIsNotNone(collection.models.by_name("B"))
            self.assertEqual(len(collection.find_notes('note:"A" or note:"B"')), 3)
            self.assertEqual(len(collection.find_cards('note:"A" or note:"B"')), 4)
        finally:
            collection.close()
            shutil.rmtree(directory, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
