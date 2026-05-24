"""
A-万用卡 APKG 构建脚本
生成包含统一模板和示例卡片的 .apkg 文件
"""

import json
import os
import sys
import sqlite3
import tempfile
import shutil
import time
import zipfile
import hashlib
import random

# ========================================
# 模板内容定义
# ========================================

MODEL_NAME = "A-万用卡"
MODEL_ID = 1700000000001  # Custom stable ID

FIELDS = [
    "正面内容",
    "背面内容",
    "扩展",
    "编码",
    "例子",
    "《》",
    "SyncMeta",
]

# CSS 样式
CSS = r"""
/*说明：针对卡片全局的设置*/
.card {
  font-family: Times New Roman, LXGW WenKai Screen;
  font-size: 20px;
  word-spacing: 0.1em;
  letter-spacing: 0.05em;
  text-align: left;
  color: #2c2c2c;
  background-color: #F5F5F7;
  padding: 16px;
  line-height: 1.6;
}

/* ===================== 模式指示器 ===================== */
.mode-indicator {
  font-size: 11px;
  color: #b0b0b0;
  text-align: right;
  margin-bottom: 8px;
  font-family: Arial, sans-serif;
  letter-spacing: 0.1em;
  font-weight: 600;
}

/* ===================== 内容区域 ===================== */
.content {
  margin-bottom: 12px;
}

.content-center {
  text-align: center;
}

.content-left {
  text-align: left;
}

/* ===================== 来源信息 ===================== */
.source {
  font-family: Arial, sans-serif;
  font-size: 12px;
  color: #b0b0b0;
  margin-top: 8px;
  text-align: center;
}

/* ===================== 隐藏自动插入的空 cloze ===================== */
.auto-cloze {
  display: none !important;
}

/* ===================== 标签显示（深灰胶囊） ===================== */
.tags-display {
  margin-top: 16px;
  font-size: 12px;
  line-height: 1.8;
}

.tag-pill {
  display: inline-block;
  background-color: #555;
  color: #fff;
  border-radius: 12px;
  padding: 2px 10px;
  margin: 2px 4px 2px 0;
  font-family: Arial, sans-serif;
  font-size: 11px;
  font-weight: 500;
}

/* ===================== 分隔线 ===================== */
hr#answer {
  border: none;
  border-top: 1px solid #d0d0d0;
  margin: 16px 0;
}

/* ===================== 答案区域 ===================== */
.answer-section {
  text-align: left;
  margin-bottom: 12px;
}

/* ===================== 辅助字段（直接展示，iRead 模式） ===================== */
.aux-field {
  font-size: 16px;
  color: #888;
  text-align: left;
  margin-top: 0.5em;
  margin-bottom: 0.5em;
  clear: both;
  width: 100%;
  box-sizing: border-box;
}

/* ===================== hint 字段容器 ===================== */
.hint-field {
  font-size: 16px;
  color: #999;
  text-align: left;
  margin-top: 0.5em;
  margin-bottom: 0.5em;
}

.hint-field a {
  color: #999;
  text-decoration: underline dotted;
}

/* ===================== Cloze 样式 ===================== */
.cloze {
  font-weight: bold;
  color: #1a73e8;
}

.nightMode .cloze {
  color: #8ab4f8;
}

/* ===================== 语义标记样式（兼容 mubu2anki / Roam） ===================== */

/*红底白字 - 重要内容*/
.bold {
  font-weight: bold;
  background-color: #FF4F58;
  color: white;
  border-radius: 5px;
  padding: 2px 5px;
  margin: 0px 1px;
}

/*斜体/下划线标记 - Roam 下划线*/
.italic {
  font-style: normal;
  border-bottom: 1px solid gray;
  text-decoration: none;
  padding: 2px 2px;
  margin: 0px 1px;
}
i {
  font-style: normal;
  border-bottom: 1px solid gray;
  text-decoration: none;
  padding: 2px 2px;
  margin: 0px 1px;
}

/*奶黄底黑字 - 强调标记 (微调：原 #EDFA00 → #FFF3B0)*/
.underline {
  font-weight: bold;
  background-color: #FFF3B0;
  color: #4d4d4d;
  border-radius: 5px;
  padding: 2px 5px;
  margin: 0px 1px;
}
u {
  font-weight: bold;
  background-color: #FFF3B0;
  color: #4d4d4d;
  border-radius: 5px;
  padding: 2px 5px;
  margin: 0px 1px;
}

/*薄荷绿底深绿字 - 高亮标记 (微调：原 #69E147 → #D4EDDA)*/
.highlight {
  font-weight: bold;
  background-color: #D4EDDA;
  color: #155724;
  border-radius: 5px;
  padding: 2px 5px;
  margin: 0px 1px;
}
b {
  font-weight: bold;
  background-color: #D4EDDA;
  color: #155724;
  border-radius: 5px;
  padding: 2px 5px;
  margin: 0px 1px;
}

/*页面引用*/
.page {
  border: 1px solid lightgray;
  border-radius: 5px;
  padding: 2px;
  margin: 0px 1px 0px 1px;
  font-weight: bold;
  background-color: #FFF3B0;
  color: #4d4d4d;
}

/* ===================== 图片加框 ===================== */
img {
  border: solid 2px #d0d0d0;
  border-radius: 10px;
  margin-top: 10px;
  margin-bottom: 10px;
  display: block;
  max-width: 100%;
}

/* ===================== 列表 ===================== */
ol {
  padding-left: 20px;
}

li {
  margin-bottom: 1em;
}

/* ===================== 幕布笔记颜色标记 ===================== */
.text-color-red { color: red; }
.text-color-yellow { color: #d4a017; }
.text-color-blue { color: blue; }
.text-color-green { color: green; }
.text-color-purple { color: purple; }

/* ===================== 自定义字体 ===================== */
@font-face { font-family: myfont; src: url('_yuwen.ttf'); }
"""

# JavaScript for tag pills and mode detection
FRONT_JS = r"""
<script>
(function() {
  // 标签胶囊化
  var tagsEl = document.querySelector('.tags-display');
  if (tagsEl) {
    var raw = tagsEl.textContent.trim();
    if (raw) {
      var tags = raw.split(/\s+/);
      tagsEl.innerHTML = tags.map(function(t) {
        return '<span class="tag-pill">' + t.replace(/::/g, ' › ') + '</span>';
      }).join('');
    }
  }
})();
</script>
"""

BACK_JS = r"""
<script>
(function() {
  // 标签胶囊化
  var tagsEl = document.querySelector('.tags-display');
  if (tagsEl) {
    var raw = tagsEl.textContent.trim();
    if (raw) {
      var tags = raw.split(/\s+/);
      tagsEl.innerHTML = tags.map(function(t) {
        return '<span class="tag-pill">' + t.replace(/::/g, ' › ') + '</span>';
      }).join('');
    }
  }

  // 检测是否为填空题模式（页面上存在 .cloze 元素）
  var hasCloze = document.querySelectorAll('.cloze').length > 0;
  var hasBack = document.querySelector('.answer-section');

  // 辅助字段显示逻辑
  var auxDirect = document.querySelectorAll('.aux-direct');
  var auxHint = document.querySelectorAll('.aux-hint');

  if (hasBack) {
    // 问答题模式：用 hint
    auxDirect.forEach(function(el) { el.style.display = 'none'; });
    auxHint.forEach(function(el) { el.style.display = 'block'; });
  } else if (hasCloze) {
    // 填空题模式：用 hint
    auxDirect.forEach(function(el) { el.style.display = 'none'; });
    auxHint.forEach(function(el) { el.style.display = 'block'; });
  } else {
    // iRead 模式：直接展示
    auxDirect.forEach(function(el) { el.style.display = 'block'; });
    auxHint.forEach(function(el) { el.style.display = 'none'; });
  }
})();
</script>
"""

# 正面模板
QFMT = r"""{{#背面内容}}
<div class="content content-center">
  {{cloze:正面内容}}
</div>
{{/背面内容}}

{{^背面内容}}
<div class="mode-indicator" id="iread-indicator" style="display:none;">IREAD</div>
<div class="content content-left">
  {{cloze:正面内容}}
</div>
{{/背面内容}}

{{#《》}}
<div class="source">《{{《》}}》</div>
{{/《》}}

<div class="tags-display">{{Tags}}</div>

<script>
(function() {
  // 标签胶囊化
  var tagsEl = document.querySelector('.tags-display');
  if (tagsEl) {
    var raw = tagsEl.textContent.trim();
    if (raw) {
      var tags = raw.split(/\s+/);
      tagsEl.innerHTML = tags.map(function(t) {
        return '<span class="tag-pill">' + t.replace(/::/g, ' \u203a ') + '</span>';
      }).join('');
    }
  }
  // iRead 指示器：检查是否有可见的 .cloze 元素（不在 .auto-cloze 内的）
  var visibleCloze = 0;
  document.querySelectorAll('.cloze').forEach(function(el) {
    if (!el.closest('.auto-cloze')) { visibleCloze++; }
  });
  var indicator = document.getElementById('iread-indicator');
  if (indicator && visibleCloze === 0) {
    indicator.style.display = 'block';
  }
})();
</script>
"""

# 背面模板
AFMT = r"""{{#背面内容}}
<div class="content content-center">
  {{cloze:正面内容}}
</div>
{{/背面内容}}

{{^背面内容}}
<div class="mode-indicator" id="iread-indicator-back" style="display:none;">IREAD</div>
<div class="content content-left">
  {{cloze:正面内容}}
</div>
{{/背面内容}}

{{#《》}}
<div class="source">《{{《》}}》</div>
{{/《》}}

<!-- 问答题：分隔线 + 答案 -->
{{#背面内容}}
<hr id="answer">
<div class="answer-section">
  {{edit:背面内容}}
</div>
{{/背面内容}}

<!-- 辅助字段：直接展示版本（iRead 模式使用） -->
{{#编码}}
<div class="aux-direct aux-field">
  <u>编码</u>：{{edit:编码}}
</div>
{{/编码}}
{{#扩展}}
<div class="aux-direct aux-field">
  <u>扩展</u>：{{edit:扩展}}
</div>
{{/扩展}}
{{#例子}}
<div class="aux-direct aux-field">
  <u>例子</u>：{{edit:例子}}
</div>
{{/例子}}

<!-- 辅助字段：hint 版本（填空题/问答题使用） -->
{{#编码}}
<div class="aux-hint hint-field" style="display:none;">{{hint:编码}}</div>
{{/编码}}
{{#扩展}}
<div class="aux-hint hint-field" style="display:none;">{{hint:扩展}}</div>
{{/扩展}}
{{#例子}}
<div class="aux-hint hint-field" style="display:none;">{{hint:例子}}</div>
{{/例子}}

<!-- 标签 -->
<div class="tags-display">{{Tags}}</div>

<script>
(function() {
  // 标签胶囊化
  var tagsEl = document.querySelector('.tags-display');
  if (tagsEl) {
    var raw = tagsEl.textContent.trim();
    if (raw) {
      var tags = raw.split(/\s+/);
      tagsEl.innerHTML = tags.map(function(t) {
        return '<span class="tag-pill">' + t.replace(/::/g, ' › ') + '</span>';
      }).join('');
    }
  }

  // iRead 指示器：检查是否有可见的 .cloze 元素
  var visibleCloze = 0;
  document.querySelectorAll('.cloze').forEach(function(el) {
    if (!el.closest('.auto-cloze')) { visibleCloze++; }
  });
  var indicator = document.getElementById('iread-indicator-back');
  var hasBack = document.querySelector('.answer-section');
  if (indicator && visibleCloze === 0 && !hasBack) {
    indicator.style.display = 'block';
  }

  // 辅助字段显示逻辑：iRead 直接展示，其余用 hint
  var isIRead = (visibleCloze === 0 && !hasBack);
  var auxDirect = document.querySelectorAll('.aux-direct');
  var auxHint = document.querySelectorAll('.aux-hint');

  if (isIRead) {
    // iRead 模式：直接展示
    auxDirect.forEach(function(el) { el.style.display = 'block'; });
    auxHint.forEach(function(el) { el.style.display = 'none'; });
  } else {
    // 问答题或填空题模式：用 hint
    auxDirect.forEach(function(el) { el.style.display = 'none'; });
    auxHint.forEach(function(el) { el.style.display = 'block'; });
  }
})();
</script>
"""


# ========================================
# APKG 构建逻辑
# ========================================

def create_model():
    """Create the note type (model) dictionary."""
    flds = []
    for i, name in enumerate(FIELDS):
        flds.append({
            "name": name,
            "ord": i,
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
        })

    tmpls = [{
        "name": "万用卡",
        "ord": 0,
        "qfmt": QFMT,
        "afmt": AFMT,
        "bqfmt": "",
        "bafmt": "",
        "did": None,
        "bfont": "",
        "bsize": 0,
    }]

    model = {
        "id": MODEL_ID,
        "name": MODEL_NAME,
        "type": 1,  # Cloze type
        "mod": int(time.time()),
        "usn": -1,
        "sortf": 0,
        "did": 1,
        "tmpls": tmpls,
        "flds": flds,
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
    return model


def create_note(model_id, fields, tags="", guid=None):
    """Create a note dictionary."""
    note_id = int(time.time() * 1000) + random.randint(0, 999)
    if guid is None:
        guid = hashlib.md5(str(note_id).encode()).hexdigest()[:10]

    flds_str = "\x1f".join(fields)
    sfld = fields[0]
    csum = int(hashlib.sha1(sfld.encode('utf-8')).hexdigest()[:8], 16)

    return {
        "id": note_id,
        "guid": guid,
        "mid": model_id,
        "mod": int(time.time()),
        "usn": -1,
        "tags": tags,
        "flds": flds_str,
        "sfld": sfld,
        "csum": csum,
        "flags": 0,
        "data": "",
    }


def create_card(note_id, ord_val=0):
    """Create a card dictionary."""
    card_id = int(time.time() * 1000) + random.randint(0, 999)
    return {
        "id": card_id,
        "nid": note_id,
        "did": 1,
        "ord": ord_val,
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


def build_apkg(output_path):
    """Build the .apkg file."""
    tmpdir = tempfile.mkdtemp()

    try:
        dbpath = os.path.join(tmpdir, 'collection.anki2')
        conn = sqlite3.connect(dbpath)
        cur = conn.cursor()

        # Create schema
        cur.executescript("""
            CREATE TABLE col (
                id integer primary key,
                crt integer not null,
                mod integer not null,
                scm integer not null,
                ver integer not null,
                dty integer not null,
                usn integer not null,
                ls integer not null,
                conf text not null,
                models text not null,
                decks text not null,
                dconf text not null,
                tags text not null
            );
            CREATE TABLE notes (
                id integer primary key,
                guid text not null,
                mid integer not null,
                mod integer not null,
                usn integer not null,
                tags text not null,
                flds text not null,
                sfld integer not null,
                csum integer not null,
                flags integer not null,
                data text not null
            );
            CREATE TABLE cards (
                id integer primary key,
                nid integer not null,
                did integer not null,
                ord integer not null,
                mod integer not null,
                usn integer not null,
                type integer not null,
                queue integer not null,
                due integer not null,
                ivl integer not null,
                factor integer not null,
                reps integer not null,
                lapses integer not null,
                left integer not null,
                odue integer not null,
                odid integer not null,
                flags integer not null,
                data text not null
            );
            CREATE TABLE revlog (
                id integer primary key,
                cid integer not null,
                usn integer not null,
                ease integer not null,
                ivl integer not null,
                lastIvl integer not null,
                factor integer not null,
                time integer not null,
                type integer not null
            );
            CREATE TABLE graves (
                usn integer not null,
                oid integer not null,
                type integer not null
            );
        """)

        # Create model
        model = create_model()
        models = {str(MODEL_ID): model}

        # Default deck
        decks = {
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

        dconf = {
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

        conf = json.dumps({
            "activeDecks": [1],
            "curDeck": 1,
            "newSpread": 0,
            "collapseTime": 1200,
            "timeLim": 0,
            "estTimes": True,
            "dueCounts": True,
            "curModel": str(MODEL_ID),
            "nextPos": 1,
            "sortType": "noteFld",
            "sortBackwards": False,
            "addToCur": True,
        })

        # Insert col
        cur.execute(
            "INSERT INTO col VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                1,
                int(time.time()),
                int(time.time()),
                int(time.time() * 1000),
                11,
                0,
                0,
                0,
                conf,
                json.dumps(models),
                json.dumps(decks),
                json.dumps(dconf),
                json.dumps({}),
            ),
        )

        # ===== 示例卡片 =====

        # 1. 填空题示例
        time.sleep(0.01)
        note1 = create_note(
            MODEL_ID,
            [
                "知识管理的核心目标是建立{{c1::可回看}}、{{c2::可连接}}、{{c1::可复用}}的知识结构。",
                "",  # 背面内容为空（填空题）
                "与 Zettelkasten 方法相关",  # 扩展
                "KM = Review + Connect + Reuse",  # 编码
                "例如 Obsidian 的双链笔记系统",  # 例子
                "认知科学导论",  # 《》
                "",  # SyncMeta
            ],
            tags="知识管理 方法论",
        )
        cur.execute(
            "INSERT INTO notes VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            tuple(note1.values()),
        )
        # c1 generates card 0, c2 generates card 1
        card1a = create_card(note1["id"], 0)
        time.sleep(0.01)
        card1b = create_card(note1["id"], 1)
        cur.execute(
            "INSERT INTO cards VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            tuple(card1a.values()),
        )
        cur.execute(
            "INSERT INTO cards VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            tuple(card1b.values()),
        )

        # 2. 问答题示例
        time.sleep(0.01)
        note2 = create_note(
            MODEL_ID,
            [
                '什么是间隔重复（Spaced Repetition）？<span class="auto-cloze">{{c1::}}</span>',
                "间隔重复是一种学习技巧，通过在逐渐增加的时间间隔后复习所学材料来提高长期记忆保持率。它利用了心理学中的「间隔效应」，即分散学习比集中学习更有效。",
                "与遗忘曲线（Ebbinghaus）理论密切相关",
                "SR = Space + Repeat + Recall",
                "Anki 就是间隔重复的典型工具",
                "学习科学",
                "",
            ],
            tags="学习方法 认知科学::记忆",
        )
        cur.execute(
            "INSERT INTO notes VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            tuple(note2.values()),
        )
        card2 = create_card(note2["id"], 0)
        cur.execute(
            "INSERT INTO cards VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            tuple(card2.values()),
        )

        # 3. iRead 示例
        time.sleep(0.01)
        note3 = create_note(
            MODEL_ID,
            [
                '元认知（Metacognition）是指对自身认知过程的认知，包括<span class="bold">对学习的计划、监控和评估</span>。研究表明，具备良好元认知能力的学习者能更有效地<span class="underline">调整学习策略</span>，在面对困难时更善于<span class="highlight">寻求替代方法</span>。<span class="auto-cloze">{{c1::}}</span>',
                "",  # 背面为空（iRead）
                "",  # 扩展
                "",  # 编码
                "",  # 例子
                "教育心理学概论 第三章",
                "",
            ],
            tags="心理学::教育心理学 元认知",
        )
        cur.execute(
            "INSERT INTO notes VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            tuple(note3.values()),
        )
        card3 = create_card(note3["id"], 0)
        cur.execute(
            "INSERT INTO cards VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            tuple(card3.values()),
        )

        conn.commit()
        conn.close()

        # Create media file (empty)
        media_path = os.path.join(tmpdir, 'media')
        with open(media_path, 'w') as f:
            f.write('{}')

        # Create zip
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(dbpath, 'collection.anki2')
            zf.write(media_path, 'media')

        print(f"Successfully created: {output_path}")
        print(f"  - 1 note type: {MODEL_NAME}")
        print(f"  - {len(FIELDS)} fields")
        print(f"  - 3 sample notes (填空题 + 问答题 + iRead)")
        print(f"  - 4 cards (填空题有 2 张, 问答题 1 张, iRead 1 张)")

    finally:
        shutil.rmtree(tmpdir)


if __name__ == "__main__":
    output = os.path.join(os.path.dirname(os.path.abspath(__file__)), "A-万用卡.apkg")
    build_apkg(output)
