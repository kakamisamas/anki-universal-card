"""Shared A/B note type contract and legacy field transforms.

This module intentionally has no Anki/Qt imports.  The APKG builder, migration
add-on and unit tests all consume the same definitions.
"""

from __future__ import annotations

import re
from html import unescape


A_MODEL_NAME = "A"
A_MODEL_ID = 1700000000002
A_FIELDS = ("front", "back", "note", "memory", "audio", "source", "sync_meta")

B_MODEL_NAME = "B"
B_MODEL_ID = 1700000000003
B_FIELDS = ("front", "note", "memory", "audio", "source", "sync_meta")

LEGACY_MODEL_NAME = "A-万用卡"
LEGACY_FIELDS = ("正面内容", "背面内容", "扩展", "编码", "例子", "《》", "SyncMeta")

LEGACY_QA_MODEL_NAME = "B-问答题"
LEGACY_QA_FIELDS = ("问题Question", "答案Answer", "扩展", "编码", "例子", "正反", "《》", "SyncMeta")

LEGACY_CLOZE_MODEL_NAME = "C-填空题"
LEGACY_CLOZE_FIELDS = ("文字", "扩展", "编码", "例子", "《》", "SyncMeta")

LEGACY_IREAD_MODEL_NAME = "D-IRead"
LEGACY_IREAD_FIELDS = ("Text", "《》", "编码", "例子", "拓展", "SyncMeta")


CSS = r"""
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
.mode-indicator {
  font-size: 11px;
  color: #b0b0b0;
  text-align: right;
  margin-bottom: 8px;
  font-family: Arial, sans-serif;
  letter-spacing: 0.1em;
  font-weight: 600;
}
.content { margin-bottom: 12px; }
.content-center { text-align: center; }
.content-left { text-align: left; }
.audio { margin: 8px 0; text-align: center; }
.audio .replay-button { transform: scale(.85); }
.source {
  font-family: Arial, sans-serif;
  font-size: 12px;
  color: #b0b0b0;
  margin-top: 8px;
  text-align: center;
}
.tags-display { margin-top: 16px; font-size: 12px; line-height: 1.8; }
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
hr#answer { border: none; border-top: 1px solid #d0d0d0; margin: 16px 0; }
.answer-section { text-align: left; margin-bottom: 12px; }
.aux-field {
  font-size: 16px;
  color: #888;
  text-align: left;
  margin: .5em 0;
  clear: both;
  width: 100%;
  box-sizing: border-box;
}
.iread-blur {
  filter: blur(7px);
  -webkit-filter: blur(7px);
  transition: filter .35s ease, -webkit-filter .35s ease;
  cursor: pointer;
  user-select: none;
  -webkit-user-select: none;
}
.iread-blur.revealed {
  filter: blur(0);
  -webkit-filter: blur(0);
  cursor: default;
  user-select: auto;
  -webkit-user-select: auto;
}
.iread-reveal-hint {
  font-family: Arial, sans-serif;
  font-size: 13px;
  color: #FF4F58;
  text-align: center;
  margin-bottom: 14px;
  letter-spacing: .05em;
  font-weight: 600;
  cursor: pointer;
}
.hint-field { font-size: 16px; color: #999; text-align: left; margin: .5em 0; }
.hint-field a { color: #999; text-decoration: underline dotted; }
.cloze { font-weight: bold; color: #1a73e8; }
.nightMode .cloze { color: #8ab4f8; }
.bold {
  font-weight: bold; background-color: #FF4F58; color: white;
  border-radius: 5px; padding: 2px 5px; margin: 0 1px;
}
.italic, i {
  font-style: normal; border-bottom: 1px solid gray;
  text-decoration: none; padding: 2px; margin: 0 1px;
}
.underline, u {
  font-weight: bold; background-color: #FFF3B0; color: #4d4d4d;
  border-radius: 5px; padding: 2px 5px; margin: 0 1px;
}
.highlight, b {
  font-weight: bold; background-color: #D4EDDA; color: #155724;
  border-radius: 5px; padding: 2px 5px; margin: 0 1px;
}
.page {
  border: 1px solid lightgray; border-radius: 5px; padding: 2px;
  margin: 0 1px; font-weight: bold; background-color: #FFF3B0; color: #4d4d4d;
}
img {
  border: solid 2px #d0d0d0; border-radius: 10px; margin: 10px 0;
  display: block; max-width: 100%;
}
ol { padding-left: 20px; }
li { margin-bottom: 1em; }
.text-color-red { color: red; }
.text-color-yellow { color: #d4a017; }
.text-color-blue { color: blue; }
.text-color-green { color: green; }
.text-color-purple { color: purple; }
@font-face { font-family: myfont; src: url('_yuwen.ttf'); }
"""


TAG_JS = r"""
<script>
(function() {
  document.querySelectorAll('.tags-display').forEach(function(el) {
    var raw = el.textContent.trim();
    if (!raw) { return; }
    el.innerHTML = raw.split(/\s+/).map(function(tag) {
      return '<span class="tag-pill">' + tag.replace(/::/g, ' › ') + '</span>';
    }).join('');
  });
})();
</script>
"""


IREAD_REVEAL_JS = r"""
<script>
(function() {
  var targets = Array.prototype.slice.call(document.querySelectorAll('.iread-blur-target'));
  if (!targets.length) { return; }
  targets.forEach(function(el) { el.classList.add('iread-blur'); });
  var hint = document.createElement('div');
  hint.className = 'iread-reveal-hint';
  hint.textContent = '🧠 先回忆，点击揭晓';
  targets[0].parentNode.insertBefore(hint, targets[0]);
  var revealed = false;
  var reveal = function() {
    if (revealed) { return; }
    revealed = true;
    targets.forEach(function(el) { el.classList.add('revealed'); });
    hint.style.display = 'none';
  };
  hint.addEventListener('click', reveal);
  targets.forEach(function(el) { el.addEventListener('click', reveal); });
})();
</script>
"""


A_QFMT = r"""{{#back}}
<div class="content content-center">{{front}}</div>
{{/back}}
{{^back}}
<div class="mode-indicator">IREAD</div>
<div class="content content-left">{{front}}</div>
{{/back}}
{{#audio}}<div class="audio">{{audio}}</div>{{/audio}}
{{^back}}
{{#memory}}<div class="aux-field"><u>memory</u>：{{memory}}</div>{{/memory}}
{{#note}}<div class="aux-field"><u>note</u>：{{note}}</div>{{/note}}
{{/back}}
{{#source}}<div class="source">{{source}}</div>{{/source}}
<div class="tags-display">{{Tags}}</div>
""" + TAG_JS


A_AFMT = r"""{{#back}}
<div class="content content-center">{{edit:front}}</div>
{{/back}}
{{^back}}
<div class="mode-indicator">IREAD</div>
<div class="content content-left iread-blur-target">{{edit:front}}</div>
{{/back}}
{{#audio}}<div class="audio">{{audio}}</div>{{/audio}}
{{#source}}<div class="source">{{source}}</div>{{/source}}
{{#back}}
<hr id="answer">
<div class="answer-section">{{edit:back}}</div>
{{#memory}}<div class="hint-field">{{hint:memory}}</div>{{/memory}}
{{#note}}<div class="hint-field">{{hint:note}}</div>{{/note}}
{{/back}}
{{^back}}
{{#memory}}<div class="aux-field iread-blur-target"><u>memory</u>：{{edit:memory}}</div>{{/memory}}
{{#note}}<div class="aux-field iread-blur-target"><u>note</u>：{{edit:note}}</div>{{/note}}
{{/back}}
<div class="tags-display">{{Tags}}</div>
""" + IREAD_REVEAL_JS + TAG_JS


B_QFMT = r"""<div class="content content-center">{{cloze:front}}</div>
{{#audio}}<div class="audio">{{audio}}</div>{{/audio}}
{{#source}}<div class="source">{{source}}</div>{{/source}}
<div class="tags-display">{{Tags}}</div>
""" + TAG_JS


B_AFMT = r"""<div class="content content-center">{{edit:cloze:front}}</div>
{{#audio}}<div class="audio">{{audio}}</div>{{/audio}}
{{#source}}<div class="source">{{source}}</div>{{/source}}
{{#memory}}<div class="hint-field">{{hint:memory}}</div>{{/memory}}
{{#note}}<div class="hint-field">{{hint:note}}</div>{{/note}}
<div class="tags-display">{{Tags}}</div>
""" + TAG_JS


MODEL_SPECS = {
    A_MODEL_NAME: {
        "id": A_MODEL_ID,
        "name": A_MODEL_NAME,
        "type": 0,
        "fields": A_FIELDS,
        "qfmt": A_QFMT,
        "afmt": A_AFMT,
    },
    B_MODEL_NAME: {
        "id": B_MODEL_ID,
        "name": B_MODEL_NAME,
        "type": 1,
        "fields": B_FIELDS,
        "qfmt": B_QFMT,
        "afmt": B_AFMT,
    },
}


AUTO_CLOZE_SPAN_RE = re.compile(
    r"<span(?P<attrs>[^>]*)class=(?P<quote>[\"'])(?P<classes>[^\"']*\bauto-cloze\b[^\"']*)(?P=quote)(?P<tail>[^>]*)>"
    r"(?P<body>.*?)</span>",
    re.IGNORECASE | re.DOTALL,
)
EMPTY_CLOZE_RE = re.compile(r"\{\{c\d+::\s*\}\}", re.IGNORECASE)
CLOZE_RE = re.compile(r"\{\{c(?P<number>\d+)::(?P<body>.*?)\}\}", re.IGNORECASE | re.DOTALL)
HTML_TAG_RE = re.compile(r"<[^>]+>", re.DOTALL)
EMPTY_HTML_RE = re.compile(r"<br\s*/?>|</?(?:div|p|span)[^>]*>", re.IGNORECASE)


def _unwrap_auto_cloze(match: re.Match[str]) -> str:
    """Preserve accidentally wrapped user content, but discard empty clozes."""
    return EMPTY_CLOZE_RE.sub("", match.group("body"))


def strip_legacy_auto_cloze(value: str) -> str:
    """Remove normal and malformed historical auto-cloze structures."""
    cleaned = AUTO_CLOZE_SPAN_RE.sub(_unwrap_auto_cloze, value or "")
    cleaned = EMPTY_CLOZE_RE.sub("", cleaned)
    cleaned = re.sub(r"(?:&nbsp;|\s|<br\s*/?>)+$", "", cleaned, flags=re.IGNORECASE)
    return cleaned


def _meaningful_html(value: str) -> bool:
    if re.search(r"<(?:img|audio)\b|\[sound:[^\]]+\]", value or "", re.IGNORECASE):
        return True
    text = unescape(value or "").replace("\xa0", " ")
    text = EMPTY_HTML_RE.sub(" ", text)
    text = HTML_TAG_RE.sub("", text)
    return bool(text.strip())


def meaningful_cloze_numbers(value: str) -> tuple[int, ...]:
    """Return cloze numbers that hide meaningful content, ignoring empty gates."""
    numbers = set()
    for match in CLOZE_RE.finditer(value or ""):
        answer = match.group("body").split("::", 1)[0]
        if _meaningful_html(answer):
            numbers.add(int(match.group("number")))
    return tuple(sorted(numbers))


def classify_legacy_front(value: str) -> str:
    return B_MODEL_NAME if meaningful_cloze_numbers(strip_legacy_auto_cloze(value)) else A_MODEL_NAME


def join_html_sections(*values: str) -> str:
    return "<hr>".join(value for value in values if value and value.strip())


def map_legacy_fields(fields: dict[str, str]) -> tuple[str, dict[str, str]]:
    front = strip_legacy_auto_cloze(fields.get("正面内容", ""))
    target = classify_legacy_front(front)
    common = {
        "front": front,
        "memory": fields.get("编码", ""),
        "audio": "",
        "source": fields.get("《》", ""),
        "sync_meta": fields.get("SyncMeta", ""),
    }
    if target == A_MODEL_NAME:
        return target, {
            "front": common["front"],
            "back": fields.get("背面内容", ""),
            "note": join_html_sections(fields.get("扩展", ""), fields.get("例子", "")),
            "memory": common["memory"],
            "audio": common["audio"],
            "source": common["source"],
            "sync_meta": common["sync_meta"],
        }
    return target, {
        "front": common["front"],
        "note": join_html_sections(
            fields.get("背面内容", ""),
            fields.get("扩展", ""),
            fields.get("例子", ""),
        ),
        "memory": common["memory"],
        "audio": common["audio"],
        "source": common["source"],
        "sync_meta": common["sync_meta"],
    }


def map_legacy_qa_fields(fields: dict[str, str]) -> tuple[str, dict[str, str]]:
    return A_MODEL_NAME, {
        "front": fields.get("问题Question", ""),
        "back": fields.get("答案Answer", ""),
        "note": join_html_sections(fields.get("扩展", ""), fields.get("例子", "")),
        "memory": fields.get("编码", ""),
        "audio": "",
        "source": fields.get("《》", ""),
        "sync_meta": fields.get("SyncMeta", ""),
    }


def map_legacy_cloze_fields(fields: dict[str, str]) -> tuple[str, dict[str, str]]:
    return B_MODEL_NAME, {
        "front": fields.get("文字", ""),
        "note": join_html_sections(fields.get("扩展", ""), fields.get("例子", "")),
        "memory": fields.get("编码", ""),
        "audio": "",
        "source": fields.get("《》", ""),
        "sync_meta": fields.get("SyncMeta", ""),
    }


def map_legacy_iread_fields(fields: dict[str, str]) -> tuple[str, dict[str, str]]:
    return A_MODEL_NAME, {
        "front": fields.get("Text", ""),
        "back": "",
        "note": join_html_sections(fields.get("拓展", ""), fields.get("例子", "")),
        "memory": fields.get("编码", ""),
        "audio": "",
        "source": fields.get("《》", ""),
        "sync_meta": fields.get("SyncMeta", ""),
    }


MIGRATION_SOURCES = {
    LEGACY_MODEL_NAME: {
        "fields": LEGACY_FIELDS,
        "mapper": map_legacy_fields,
        "field_maps": {
            A_MODEL_NAME: (0, 1, 2, 3, -1, 5, 6),
            B_MODEL_NAME: (0, 2, 3, -1, 5, 6),
        },
    },
    LEGACY_QA_MODEL_NAME: {
        "fields": LEGACY_QA_FIELDS,
        "mapper": map_legacy_qa_fields,
        "field_maps": {A_MODEL_NAME: (0, 1, 2, 3, -1, 6, 7)},
    },
    LEGACY_CLOZE_MODEL_NAME: {
        "fields": LEGACY_CLOZE_FIELDS,
        "mapper": map_legacy_cloze_fields,
        "field_maps": {B_MODEL_NAME: (0, 1, 2, -1, 4, 5)},
    },
    LEGACY_IREAD_MODEL_NAME: {
        "fields": LEGACY_IREAD_FIELDS,
        "mapper": map_legacy_iread_fields,
        "field_maps": {A_MODEL_NAME: (0, -1, 4, 2, -1, 1, 5)},
    },
}


def map_source_fields(source_model: str, fields: dict[str, str]) -> tuple[str, dict[str, str]]:
    try:
        mapper = MIGRATION_SOURCES[source_model]["mapper"]
    except KeyError as error:
        raise ValueError(f"Unsupported migration source: {source_model}") from error
    return mapper(fields)
