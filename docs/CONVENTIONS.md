# 开发约定

## 唯一事实来源

- A/B 字段、模板、CSS，以及 APKG 使用的 model ID 都定义在 `universal_card_helper/schema.py`。
- 迁移时由 Anki 为新建类型分配 ID；现有 A/B 按名称、类型、字段和正背面模板识别，不把 APKG 的 ID 当运行时约束，也不因用户自定义 CSS 阻断迁移。
- APKG 构建器和迁移器只能引用这份契约，不能各自复制一套字段定义。

## 命名与职责

- `A`：Standard；`B`：Cloze。
- 英文字段名固定使用小写 snake_case，不再增加旧中文字段别名。
- `schema.py` 不依赖 `aqt`，保证构建脚本和普通 Python 测试可导入。
- `migration.py` 可以依赖 Anki/Qt，但只在 Anki 宿主加载菜单时导入。
- 迁移插件不得注册保存、编辑器失焦或 AnkiConnect monkey patch。
- 支持的迁移来源固定为 `A-万用卡`、`B-问答题`、`C-填空题`、`D-IRead`；每个来源的字段映射集中定义，不在菜单或执行函数中散落字段名。

## 验证层级

1. 普通 Python：schema、字段映射、APKG 内容与语法测试。
2. Anki 内置 Python：临时 collection 的真实迁移、撤销、卡片调度和 revlog 保留测试。
3. 本地真实 collection：只读 dry-run。
4. 用户在 Anki UI 确认后才执行真实迁移。

不通过 UI 自动化代替第 4 步。

## 本机文件边界

- `.codegraph/` 和 `task_plan.md` / `findings.md` / `progress.md` 是本机工具或会话状态，不属于项目文档。
- `live_backup_*.json`、迁移审计快照和 `*.bak-*` 可能包含真实数据或临时源码副本，不得提交。
- 只有 A/B 契约、构建产物、插件源文件、测试和面向维护者/用户的正式文档进入版本控制。
