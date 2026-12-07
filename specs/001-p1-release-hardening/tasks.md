# Tasks — P1 核心发行工程

图例：`[ ]` 未完成 / `[x]` 已完成。每个任务以「RED → GREEN → 全绿 → 提交」为完成标准。

## Task 1 — 记忆模板与本地记忆隔离

- [x] 1.1 RED：`tests/test_memory_isolation.py` 断言 `memory/templates/{PROFILE.md,ENVIRONMENT.json,EXPERIENCE.md,README.md}` 存在且为空模板
- [x] 1.2 RED：断言 `memory_store.ensure_local` 首次复制、二次不覆盖、返回 created/kept
- [x] 1.3 RED：断言 `memory_store.local_path` 拒绝 `../`、绝对路径、未知名称
- [x] 1.4 RED：断言 `.gitignore` 使 `memory/local/x` 被忽略
- [x] 1.5 GREEN：迁移模板 → `memory/templates/`，删除旧位置
- [x] 1.6 GREEN：实现 `scripts/memory_store.py`
- [x] 1.7 GREEN：`doctor.py` 改查模板路径；`.gitignore` 增 `memory/local/`
- [x] 1.8 更新 `tests/test_portable.py` 记忆断言
- [x] 1.9 全绿 → 提交

## Task 2 — Python 版本下限统一为 3.12

- [x] 2.1 RED：`tests/test_release_contract.py::test_version_floor_accepts_312_and_313`
- [x] 2.2 RED：`test_version_floor_rejects_311` 与 `test_version_floor_rejects_314`
- [x] 2.3 RED：`test_installer_declares_312`（两个安装器文本必须引用 `version_floor`）
- [x] 2.4 GREEN：实现 `scripts/version_floor.py`
- [x] 2.5 GREEN：`install.ps1`、`install.sh` 改调 `version_floor.py`
- [x] 2.6 GREEN：`doctor.py` 改用 `version_floor.check`
- [x] 2.7 GREEN：`README.md` 版本表述改为 3.12 / 3.13
- [x] 2.8 全绿 → 提交

## Task 3 — 运行时与开发依赖分离

- [x] 3.1 RED：`test_dependency_split` —— `requirements.lock` 不含 pytest；`requirements-dev.lock` 含 pytest
- [x] 3.2 RED：`test_lock_covers_imported_modules` —— 运行时代码 import 的第三方模块都在 runtime 锁里
- [x] 3.3 GREEN：拆分锁文件；安装器装两份并说明原因
- [x] 3.4 GREEN：`doctor.py` 运行时模块严格、开发模块仅提示
- [x] 3.5 全绿 → 提交

## Task 4 — 平台中立化与触发矩阵

- [x] 4.1 RED：`test_core_is_client_neutral` —— `scripts/` 与 `shared/` 中客户端专名命中数为 0
- [x] 4.2 RED：`test_skill_declares_trigger_matrix` —— 根 `SKILL.md` 含 P0/P1/P2 三层标记与七步契约
- [x] 4.3 RED：`test_single_root_skill` —— 全树仅一个 `SKILL.md`
- [x] 4.4 RED：`test_adapters_exist_for_each_client` —— 五个适配文件存在且不含教学逻辑标记
- [x] 4.5 GREEN：重写 `SKILL.md`；新增 `adapters/*`；迁移 `TODAY-INSTALL-PROMPT.md`
- [x] 4.6 GREEN：`shared/runtime-guide.md`、`routing.json`、`doctor.py` 去客户端专名
- [x] 4.7 全绿 → 提交

## Task 5 — 中断续学通用化

- [x] 5.1 RED：无配置时 `context()` 返回 `None`
- [x] 5.2 RED：合法配置返回锚点与单元
- [x] 5.3 RED：归档被篡改 → `ValueError`
- [x] 5.4 RED：锚点与归档不一致 → `ValueError`
- [x] 5.5 RED：归档路径越界 → `ValueError`
- [x] 5.6 RED：`new_attempts > 0` 时不回退历史进度
- [x] 5.7 GREEN：实现 `scripts/course_context.py`
- [x] 5.8 GREEN：`study.py` 增加 `resume` 子命令
- [x] 5.9 全绿 → 提交

## Task 6 — 课次蓝图校验

- [x] 6.1 RED：合法蓝图 `ok=True`
- [x] 6.2 RED：缺字段 / 类型错 / 越界分值 / 未知字段 → `ok=False` 且 errors 指明字段
- [x] 6.3 RED：校验不产生任何文件（只读）
- [x] 6.4 GREEN：实现 `scripts/blueprint.py`
- [x] 6.5 GREEN：`study.py` 增加 `check-lesson`
- [x] 6.6 全绿 → 提交

## Task 7 — 安装、重复安装与维护

- [x] 7.1 RED：`plan_uninstall` 保留 `data/` 与 `memory/local/`，只计划删除 `.venv` 与缓存
- [x] 7.2 RED：`apply_uninstall` 在含中文+空格的临时目录中执行后，学习数据仍在
- [x] 7.3 RED：`coach_adapter.workspace_pointer` 落在项目内
- [x] 7.4 GREEN：实现 `scripts/maintenance.py`、`workspace_pointer`
- [x] 7.5 GREEN：安装器加 `-SkipTests` / `--skip-tests` 与失败提示
- [x] 7.6 GREEN：README 增「更新 / 卸载 / 数据保留」段
- [x] 7.7 全绿 → 提交

## Task 8 — 收尾验收

- [x] 8.1 全量 `pytest -q tests`（测试数 ≥ 49）
- [x] 8.2 `pip check`
- [x] 8.3 干净环境实测：中文+空格路径建 venv、装锁定依赖、跑测试、跑 doctor
- [x] 8.4 隐私扫描 + 授权矩阵重算（文件数变化）
- [x] 8.5 源工程漂移复核（`verify_baseline.py`）
- [x] 8.6 产出 `.release-audit/P1-{PLAN,CHANGESET,FUNCTIONAL-MATRIX,COMPATIBILITY,TEST-REPORT,GATE,CLOSEOUT}`
- [x] 8.7 提交并停止（不进 P2）
