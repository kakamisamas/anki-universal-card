import json
import os
import sqlite3
import tempfile
import unittest
import zipfile

from build_apkg import build_apkg
from universal_card_helper.schema import (
    A_FIELDS,
    A_MODEL_ID,
    A_MODEL_NAME,
    B_FIELDS,
    B_MODEL_ID,
    B_MODEL_NAME,
    MIGRATION_SOURCES,
    MODEL_SPECS,
    classify_legacy_front,
    map_legacy_fields,
    map_legacy_cloze_fields,
    map_legacy_iread_fields,
    map_legacy_qa_fields,
    meaningful_cloze_numbers,
    strip_legacy_auto_cloze,
)


class SchemaTest(unittest.TestCase):
    def test_contract_uses_native_standard_and_cloze_models(self):
        self.assertEqual(A_FIELDS, ("front", "back", "note", "memory", "audio", "source", "sync_meta"))
        self.assertEqual(B_FIELDS, ("front", "note", "memory", "audio", "source", "sync_meta"))
        self.assertEqual(MODEL_SPECS[A_MODEL_NAME]["type"], 0)
        self.assertEqual(MODEL_SPECS[B_MODEL_NAME]["type"], 1)
        self.assertNotIn("auto-cloze", MODEL_SPECS[A_MODEL_NAME]["qfmt"])
        self.assertNotIn("auto-cloze", MODEL_SPECS[B_MODEL_NAME]["qfmt"])
        self.assertIn("{{cloze:front}}", MODEL_SPECS[B_MODEL_NAME]["qfmt"])
        self.assertNotIn("{{edit:cloze:front}}", MODEL_SPECS[B_MODEL_NAME]["qfmt"])
        self.assertIn("{{edit:cloze:front}}", MODEL_SPECS[B_MODEL_NAME]["afmt"])

    def test_only_meaningful_clozes_route_to_b(self):
        cases = (
            ("问题<span class=\"auto-cloze\">{{c1::}}</span>", A_MODEL_NAME),
            ("<span class=\"auto-cloze\">问题{{c1::}}&nbsp;</span>", A_MODEL_NAME),
            ("问题 {{c1::答案}}", B_MODEL_NAME),
            ("{{c2::<b>答案</b>::提示}}", B_MODEL_NAME),
        )
        for front, expected in cases:
            with self.subTest(front=front):
                self.assertEqual(classify_legacy_front(front), expected)

    def test_cleanup_preserves_accidentally_wrapped_content(self):
        malformed = '<span class="auto-cloze">正文{{c1::}}&nbsp;</span>'
        self.assertEqual(strip_legacy_auto_cloze(malformed), "正文")
        outside = '<span class="auto-cloze">正文</span>{{c1::}}'
        self.assertEqual(strip_legacy_auto_cloze(outside), "正文")

    def test_cloze_numbers_are_unique_and_ignore_empty_gates(self):
        front = "{{c2::二}} {{c1::一}} {{c2::再二::hint}} {{c3::}}"
        self.assertEqual(meaningful_cloze_numbers(front), (1, 2))

    def test_legacy_fields_map_to_a(self):
        target, fields = map_legacy_fields(
            {
                "正面内容": "问题<span class=\"auto-cloze\">{{c1::}}</span>",
                "背面内容": "答案",
                "扩展": "扩展",
                "编码": "编码",
                "例子": "例子",
                "《》": "来源",
                "SyncMeta": "meta",
            }
        )
        self.assertEqual(target, A_MODEL_NAME)
        self.assertEqual(
            fields,
            {
                "front": "问题",
                "back": "答案",
                "note": "扩展<hr>例子",
                "memory": "编码",
                "audio": "",
                "source": "来源",
                "sync_meta": "meta",
            },
        )

    def test_legacy_fields_map_to_b_and_fold_back_into_note(self):
        target, fields = map_legacy_fields(
            {
                "正面内容": "{{c1::答案}}",
                "背面内容": "旧背面",
                "扩展": "",
                "编码": "编码",
                "例子": "例子",
                "《》": "来源",
                "SyncMeta": "meta",
            }
        )
        self.assertEqual(target, B_MODEL_NAME)
        self.assertEqual(fields["note"], "旧背面<hr>例子")
        self.assertNotIn("back", fields)

    def test_supported_legacy_sources_have_explicit_field_maps(self):
        self.assertEqual(
            set(MIGRATION_SOURCES),
            {"A-万用卡", "B-问答题", "C-填空题", "D-IRead"},
        )

    def test_legacy_question_answer_maps_to_a(self):
        target, fields = map_legacy_qa_fields(
            {
                "问题Question": "问题",
                "答案Answer": "答案",
                "扩展": "扩展",
                "编码": "编码",
                "例子": "例子",
                "正反": "",
                "《》": "来源",
                "SyncMeta": "meta",
            }
        )
        self.assertEqual(target, A_MODEL_NAME)
        self.assertEqual(fields["front"], "问题")
        self.assertEqual(fields["back"], "答案")
        self.assertEqual(fields["note"], "扩展<hr>例子")

    def test_legacy_cloze_maps_to_b(self):
        target, fields = map_legacy_cloze_fields(
            {"文字": "{{c1::答案}}", "扩展": "扩展", "编码": "", "例子": "", "《》": "来源", "SyncMeta": ""}
        )
        self.assertEqual(target, B_MODEL_NAME)
        self.assertEqual(fields["front"], "{{c1::答案}}")
        self.assertEqual(fields["note"], "扩展")

    def test_legacy_iread_maps_to_a_with_empty_back(self):
        target, fields = map_legacy_iread_fields(
            {"Text": "正文", "《》": "来源", "编码": "编码", "例子": "例子", "拓展": "拓展", "SyncMeta": "meta"}
        )
        self.assertEqual(target, A_MODEL_NAME)
        self.assertEqual(fields["front"], "正文")
        self.assertEqual(fields["back"], "")
        self.assertEqual(fields["note"], "拓展<hr>例子")


class ApkgBuildTest(unittest.TestCase):
    def test_generated_apkg_contains_a_b_and_four_cards(self):
        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "ab.apkg")
            build_apkg(output)
            with zipfile.ZipFile(output) as archive:
                archive.extract("collection.anki2", directory)
            db = sqlite3.connect(os.path.join(directory, "collection.anki2"))
            try:
                models = json.loads(db.execute("select models from col").fetchone()[0])
                self.assertEqual(set(models), {str(A_MODEL_ID), str(B_MODEL_ID)})
                self.assertEqual(models[str(A_MODEL_ID)]["name"], A_MODEL_NAME)
                self.assertEqual(models[str(A_MODEL_ID)]["type"], 0)
                self.assertEqual(models[str(B_MODEL_ID)]["name"], B_MODEL_NAME)
                self.assertEqual(models[str(B_MODEL_ID)]["type"], 1)
                self.assertEqual(db.execute("select count() from notes").fetchone()[0], 3)
                self.assertEqual(db.execute("select count() from cards").fetchone()[0], 4)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
