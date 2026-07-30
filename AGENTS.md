# AGENTS.md

## 项目定位

- 本项目维护两个原生 Anki 笔记类型：`A`（Standard）和 `B`（Cloze）。
- `A` 根据 `back` 是否为空区分问答题与 iRead；`B` 只负责真正包含 cloze 的填空题。
- 不再用隐藏空 cloze 把问答题/iRead 塞进 Cloze 类型，也不再修改 AnkiConnect 运行时。
- `universal_card_helper` 只负责把旧 `A-万用卡`、`B-问答题`、`C-填空题`、`D-IRead` 显式迁移到 A/B；迁移验证完成后应卸载。
- 复习中编辑字段交给 `Edit Field During Review (Native) [EFDRN]`（AnkiWeb 代码 `2117554822`）。

## 固定数据契约

- `A`：`front, back, note, memory, audio, source, sync_meta`。
- `B`：`front, note, memory, audio, source, sync_meta`。
- `A` 必须是 Standard，`B` 必须是 Cloze；现有笔记不得因字段内容变化自动切换类型。
- `B.front` 只能在答案面提供复习中编辑入口，避免提前暴露 cloze 答案。
- 音频字段使用 Anki 原生 `[sound:...]` 自动播放能力，不自行实现播放器。

## 迁移规则

- 迁移必须由用户从菜单显式触发；先 dry-run 并确认，确认后依次创建 Anki 原生备份、写审计快照和执行迁移。
- 只迁移旧 `A-万用卡`、`B-问答题`、`C-填空题`、`D-IRead`；其他旧笔记类型不动。
- 有真实 cloze 的旧笔记迁到 `B`，其余迁到 `A`；历史隐藏空 cloze 必须清理。
- 字段映射：`扩展 + 例子 -> note`、`编码 -> memory`、`《》 -> source`、`SyncMeta -> sync_meta`。
- 迁到 `B` 时，旧 `背面内容 + 扩展 + 例子` 按非空顺序用 `<hr>` 合并到 `note`。
- `B-问答题` 固定迁到 A：`问题Question -> front`、`答案Answer -> back`；若实际存在反向卡必须阻断，不能静默丢调度。
- `C-填空题` 固定迁到 B：`文字 -> front`；cloze 编号必须与现有 card ord 完全一致。
- `D-IRead` 固定迁到 A：`Text -> front`、`back` 留空、`拓展 + 例子 -> note`。
- 必须保留 note/card ID、牌组、调度、标签和复习历史；任何 card ord 变化都应阻断迁移。
- 只有全部验证成功后才能删除已为空的来源笔记类型。
- 不得通过直接修改 Anki SQLite 的 `mid` 实施迁移；使用 Anki Collection API。

## 维护与验证

- 默认只改项目内源文件。若改动迁移插件，必须同步到：
  `C:\Users\DavidL\AppData\Roaming\Anki2\addons21\universal_card_helper`
- 同步后必须提醒用户重启 Anki。
- Python 改动至少运行 `python -m py_compile` 和项目测试；安装目录里的插件也要做语法检查。
- 能连接 AnkiConnect 时，用真实数据做只读 dry-run；未经用户在 Anki 界面确认，不迁移真实卡片。
- 涉及契约、迁移行为或使用流程时，同步 `README.md`、`docs/DECISIONS.md` 和 `docs/CONVENTIONS.md`。
- `.codegraph/`、会话计划、真实库备份、迁移审计快照和 `*.bak-*` 仅保留在本机，不得提交。
