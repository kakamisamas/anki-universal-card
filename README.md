# Anki A/B 原生笔记类型

本项目把旧 `A-万用卡`、`B-问答题`、`C-填空题`、`D-IRead` 收敛为两个原生笔记类型：

- `A`（Standard）：问答题和 iRead。`back` 有内容是问答题，留空是 iRead。
- `B`（Cloze）：只处理真正包含 `{{c1::...}}` 等标记的填空题。

这样问答题/iRead 不再依赖隐藏空 cloze，也不需要插件拦截 Anki 或 AnkiConnect 的保存流程。

## 开始使用

只需要安装新的 A/B 类型时，在 Anki 桌面端选择“文件 → 导入”，导入 `A-万用卡.apkg`。包内含 A 问答题、A iRead 和 B 多空填空题三个示例笔记；确认模板正常后可以删除示例。

已有旧笔记类型时，不要先手动改类型，按下文的迁移流程使用一次性插件。迁移插件只在桌面端运行；迁移完成并同步后，手机端不需要安装插件。

## 文件

| 文件 | 用途 |
|---|---|
| `A-万用卡.apkg` | 包含 A/B 两种笔记类型及示例的本地导入包 |
| `build_apkg.py` | 从共享契约重新构建 `.apkg` |
| `universal_card_helper/schema.py` | A/B 字段、模板和旧字段映射的唯一事实来源 |
| `universal_card_helper/migration.py` | 显式 dry-run、备份、迁移和验证 |
| `universal_card_helper/` | 一次性迁移插件；迁移完成后卸载 |

## 字段契约

`A`：

```text
front, back, note, memory, audio, source, sync_meta
```

`B`：

```text
front, note, memory, audio, source, sync_meta
```

`audio` 放 Anki 原生的 `[sound:filename.mp3]`；模板会在主内容下方显示并按牌组设置自动播放。

## 显示行为

- A 问答题：正面显示 `front`；答案面显示 `back`，`note` / `memory` 为提示字段。
- A iRead：正面直接显示正文和辅助信息；答案面先模糊，点击后揭晓。
- B 填空题：使用原生 Cloze 渲染；`front` 只在答案面允许 EFDRN 编辑。
- `source` 和标签保留；A/B 都支持音频。

推荐的复习中编辑插件是 `Edit Field During Review (Native) [EFDRN]`，AnkiWeb 代码 `2117554822`。

## 迁移现有旧类型

1. 把 `universal_card_helper` 复制到 Anki 插件目录并重启 Anki。
2. 在 Anki 的“工具”菜单先运行 **A/B 万用卡：迁移分析（只读）**。
3. 确认 dry-run 没有阻断项后，运行 **A/B 万用卡：执行一次性迁移…**。
4. 再次核对摘要并确认；插件随后创建 Anki 原生备份、把 JSON 审计清单写入备份目录，然后执行迁移。
5. 验证 A/B 数量、卡片调度和显示正常后，卸载 `universal_card_helper`。

`A-万用卡` 会在清理历史隐藏空 cloze 后分类：仍含真实 cloze 的笔记进入 B，其余进入 A。其余旧类型固定映射：

- `B-问答题 -> A`
- `C-填空题 -> B`
- `D-IRead -> A`，且 `back` 留空

辅助字段按以下方式合并：

- `扩展 + 例子 -> note`
- `编码 -> memory`
- `《》 -> source`
- `SyncMeta -> sync_meta`
- B 额外把旧 `背面内容` 放在 `note` 最前面，各非空部分以 `<hr>` 分隔

旧问答题如果真的生成过反向卡，或旧填空题的 cloze 编号与 card ord 不一致，dry-run 会阻断迁移，避免静默丢失调度。

迁移不会自动运行，也不会处理上述四种来源之外的旧笔记类型。

## 能力边界

- 本仓库提供 A/B 笔记类型、构建脚本和一次性迁移器，不包含 Zotero 端的创建路由代码。
- 创建端必须在新增笔记前选择 A 或 B；已存在的笔记不会因字段内容改变而自动切换类型。
- 真实库迁移必须由用户在 Anki 界面确认；测试和自动化不会代替这一步。

## 构建与测试

```powershell
python build_apkg.py
python -m unittest discover -s tests -v
```

生成文件仍命名为 `A-万用卡.apkg`，是为了兼容现有本地分发路径；包内笔记类型已经是 A/B。
