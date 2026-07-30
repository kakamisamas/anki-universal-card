"""Build the local APKG containing native Standard A and native Cloze B."""

from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import sqlite3
import tempfile
import time
import zipfile

from universal_card_helper.schema import CSS, MODEL_SPECS


OUTPUT_FILENAME = "A-万用卡.apkg"


def create_model(spec):
    fields = []
    for index, name in enumerate(spec["fields"]):
        fields.append(
            {
                "name": name,
                "ord": index,
                "sticky": False,
                "rtl": False,
                "font": "Times New Roman",
                "size": 20,
                "description": "",
                "plainText": False,
                "collapsed": False,
                "excludeFromSearch": False,
                "tag": None,
                "preventDeletion": False,
            }
        )

    template = {
        "name": spec["name"],
        "ord": 0,
        "qfmt": spec["qfmt"],
        "afmt": spec["afmt"],
        "bqfmt": "",
        "bafmt": "",
        "did": None,
        "bfont": "",
        "bsize": 0,
    }
    return {
        "id": spec["id"],
        "name": spec["name"],
        "type": spec["type"],
        "mod": int(time.time()),
        "usn": -1,
        "sortf": 0,
        "did": 1,
        "tmpls": [template],
        "flds": fields,
        "css": CSS,
        "latexPre": r"""\documentclass[12pt]{article}
\special{papersize=3in,5in}
\usepackage[utf8]{inputenc}
\usepackage{amssymb,amsmath}
\pagestyle{empty}
\setlength{\parindent}{0in}
\begin{document}""",
        "latexPost": r"\end{document}",
        "latexsvg": False,
        "req": [[0, "any", [0]]],
        "vers": [],
        "tags": [],
    }


def create_note(model_id, fields, tags="", guid=None):
    note_id = int(time.time() * 1000) + random.randint(0, 999)
    guid = guid or hashlib.md5(str(note_id).encode()).hexdigest()[:10]
    front = fields[0]
    return {
        "id": note_id,
        "guid": guid,
        "mid": model_id,
        "mod": int(time.time()),
        "usn": -1,
        "tags": tags,
        "flds": "\x1f".join(fields),
        "sfld": front,
        "csum": int(hashlib.sha1(front.encode("utf-8")).hexdigest()[:8], 16),
        "flags": 0,
        "data": "",
    }


def create_card(note_id, ord_value=0):
    card_id = int(time.time() * 1000) + random.randint(0, 999)
    return {
        "id": card_id,
        "nid": note_id,
        "did": 1,
        "ord": ord_value,
        "mod": int(time.time()),
        "usn": -1,
        "type": 0,
        "queue": 0,
        "due": card_id,
        "ivl": 0,
        "factor": 0,
        "reps": 0,
        "lapses": 0,
        "left": 0,
        "odue": 0,
        "odid": 0,
        "flags": 0,
        "data": "",
    }


def _create_schema(cursor):
    cursor.executescript(
        """
        CREATE TABLE col (
            id integer primary key, crt integer not null, mod integer not null,
            scm integer not null, ver integer not null, dty integer not null,
            usn integer not null, ls integer not null, conf text not null,
            models text not null, decks text not null, dconf text not null,
            tags text not null
        );
        CREATE TABLE notes (
            id integer primary key, guid text not null, mid integer not null,
            mod integer not null, usn integer not null, tags text not null,
            flds text not null, sfld integer not null, csum integer not null,
            flags integer not null, data text not null
        );
        CREATE TABLE cards (
            id integer primary key, nid integer not null, did integer not null,
            ord integer not null, mod integer not null, usn integer not null,
            type integer not null, queue integer not null, due integer not null,
            ivl integer not null, factor integer not null, reps integer not null,
            lapses integer not null, left integer not null, odue integer not null,
            odid integer not null, flags integer not null, data text not null
        );
        CREATE TABLE revlog (
            id integer primary key, cid integer not null, usn integer not null,
            ease integer not null, ivl integer not null, lastIvl integer not null,
            factor integer not null, time integer not null, type integer not null
        );
        CREATE TABLE graves (usn integer not null, oid integer not null, type integer not null);
        """
    )


def _default_deck():
    return {
        "1": {
            "id": 1,
            "name": "Default",
            "mod": int(time.time()),
            "usn": -1,
            "lrnToday": [0, 0],
            "revToday": [0, 0],
            "newToday": [0, 0],
            "timeToday": [0, 0],
            "collapsed": False,
            "browserCollapsed": False,
            "desc": "",
            "dyn": 0,
            "conf": 1,
            "extendNew": 10,
            "extendRev": 50,
        }
    }


def _default_deck_config():
    return {
        "1": {
            "id": 1,
            "name": "Default",
            "mod": 0,
            "usn": 0,
            "maxTaken": 60,
            "autoplay": True,
            "timer": 0,
            "replayq": True,
            "new": {
                "bury": False,
                "delays": [1, 10],
                "initialFactor": 2500,
                "ints": [1, 4, 0],
                "order": 1,
                "perDay": 20,
            },
            "rev": {
                "bury": False,
                "ease4": 1.3,
                "ivlFct": 1,
                "maxIvl": 36500,
                "perDay": 200,
                "hardFactor": 1.2,
            },
            "lapse": {
                "delays": [10],
                "leechAction": 1,
                "leechFails": 8,
                "minInt": 1,
                "mult": 0,
            },
        }
    }


def _insert_note_and_cards(cursor, model_name, field_values, tags, card_ords):
    spec = MODEL_SPECS[model_name]
    note = create_note(spec["id"], field_values, tags=tags)
    cursor.execute("INSERT INTO notes VALUES(?,?,?,?,?,?,?,?,?,?,?)", tuple(note.values()))
    for ord_value in card_ords:
        time.sleep(0.01)
        card = create_card(note["id"], ord_value)
        cursor.execute("INSERT INTO cards VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", tuple(card.values()))


def build_apkg(output_path):
    tmpdir = tempfile.mkdtemp(prefix="universal-card-apkg-")
    try:
        dbpath = os.path.join(tmpdir, "collection.anki2")
        connection = sqlite3.connect(dbpath)
        cursor = connection.cursor()
        _create_schema(cursor)

        models = {str(spec["id"]): create_model(spec) for spec in MODEL_SPECS.values()}
        now = int(time.time())
        config = {
            "activeDecks": [1],
            "curDeck": 1,
            "newSpread": 0,
            "collapseTime": 1200,
            "timeLim": 0,
            "estTimes": True,
            "dueCounts": True,
            "curModel": str(MODEL_SPECS["A"]["id"]),
            "nextPos": 1,
            "sortType": "noteFld",
            "sortBackwards": False,
            "addToCur": True,
        }
        cursor.execute(
            "INSERT INTO col VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                1,
                now,
                now,
                int(time.time() * 1000),
                11,
                0,
                0,
                0,
                json.dumps(config),
                json.dumps(models),
                json.dumps(_default_deck()),
                json.dumps(_default_deck_config()),
                json.dumps({}),
            ),
        )

        _insert_note_and_cards(
            cursor,
            "B",
            [
                "知识管理的核心目标是建立{{c1::可回看}}、{{c2::可连接}}、{{c1::可复用}}的知识结构。",
                "与 Zettelkasten 方法相关<hr>例如 Obsidian 的双链笔记系统",
                "KM = Review + Connect + Reuse",
                "",
                "认知科学导论",
                "",
            ],
            "知识管理 方法论",
            (0, 1),
        )
        _insert_note_and_cards(
            cursor,
            "A",
            [
                "什么是间隔重复（Spaced Repetition）？",
                "间隔重复是一种在逐渐增加的时间间隔后复习材料的学习方法。",
                "与遗忘曲线理论密切相关<hr>Anki 是典型工具",
                "SR = Space + Repeat + Recall",
                "",
                "学习科学",
                "",
            ],
            "学习方法 认知科学::记忆",
            (0,),
        )
        _insert_note_and_cards(
            cursor,
            "A",
            [
                "元认知是对自身认知过程的认知，包括学习的计划、监控和评估。",
                "",
                "阅读时完整呈现，答案面先模糊再揭晓。",
                "",
                "",
                "教育心理学概论 第三章",
                "",
            ],
            "心理学::教育心理学 元认知",
            (0,),
        )

        connection.commit()
        connection.close()
        media_path = os.path.join(tmpdir, "media")
        with open(media_path, "w", encoding="utf-8") as media_file:
            media_file.write("{}")
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(dbpath, "collection.anki2")
            archive.write(media_path, "media")

        print(f"Successfully created: {output_path}")
        print("  - 2 note types: A (Standard), B (Cloze)")
        print("  - 3 sample notes: A Q&A, A iRead, B multi-cloze")
        print("  - 4 cards")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    output = os.path.join(os.path.dirname(os.path.abspath(__file__)), OUTPUT_FILENAME)
    build_apkg(output)
