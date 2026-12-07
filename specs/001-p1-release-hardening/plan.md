# Implementation Plan — P1 核心发行工程

**Spec**: `specs/001-p1-release-hardening/spec.md`
**Constitution**: `.specify/memory/constitution.md`
**Baseline**: `b3f3f69`

## 技术路线

保持「单文件脚本 + 标准库优先」的既有风格，不引入框架。新增能力全部做成**纯函数模块**（可单测、无副作用），再由 CLI 薄封装。运行时依赖不变，仅新增一个 dev 锁文件。所有新能力都叠加在现有 `study.py` 命令表上，不改动既有命令语义。

## 文件结构

### 新增

| 文件 | 职责 |
|---|---|
| `scripts/version_floor.py` | 单一版本下限真源：`MIN=(3,12)`、`MAX_EXCLUSIVE=(3,14)`、`check(vi) -> None`、CLI 入口 |
| `scripts/memory_store.py` | 模板/本地记忆路径与初始化：`templates_dir`、`local_dir`、`ensure_local`、`local_path`（拒绝越界） |
| `scripts/course_context.py` | 通用中断续学：`load_config`、`validate_context`、`context` |
| `scripts/blueprint.py` | 课次蓝图只读校验：`validate(obj) -> {ok, errors}` |
| `scripts/maintenance.py` | 卸载/清理计划：`plan_uninstall(root)`、`apply_uninstall(root)`（只删 .venv 与缓存） |
| `adapters/README.md` + `adapters/{today,codex,opencode,antigravity,qoder}.md` | 每客户端最小接入说明，不含教学逻辑 |
| `memory/templates/*` | 由 `memory/*` 迁入的只读空白模板 |
| `requirements-dev.lock` | 开发/测试依赖锁定 |
| `tests/test_release_contract.py` | 版本、依赖、安装路径、维护、平台中立 |
| `tests/test_memory_isolation.py` | 模板/本地隔离与初始化语义 |
| `tests/test_course_context.py` | 续学：合法、篡改、锚点不一致、缺配置、新作答不回退 |
| `tests/test_blueprint.py` | 蓝图：合法、缺字段、类型错、越界、只读 |

### 修改

| 文件 | 变更 |
|---|---|
| `install.ps1` / `install.sh` | 版本门禁改调 `version_floor.py`；装 runtime + dev；`-SkipTests`；失败提示 |
| `scripts/doctor.py` | 改用 `version_floor`；runtime/dev 依赖分级；内存模板路径 |
| `scripts/study.py` | 新增 `check-lesson`、`resume` 子命令（复用新模块） |
| `scripts/coach_adapter.py` | 抽出 `workspace_pointer()` 纯函数，供测试断言不越界 |
| `SKILL.md` | 重写为 P0/P1/P2 触发矩阵 + 七步契约，客户端中立 |
| `shared/routing.json` | 去客户端化，`scope` 改为 `portable-installation` 之上的一般表述 |
| `shared/runtime-guide.md` | 补 `check-lesson` / `resume` 契约；去客户端专名 |
| `README.md` | 安装、平台中立、维护说明；保留授权待确认状态 |
| `VERIFICATION.md` | 改为本仓库验证记录，保留「授权待确认」 |
| `TODAY-INSTALL-PROMPT.md` | 移入 `adapters/today.md`（内容重写，不再引用旧 ZIP 名） |
| `.gitignore` | 增加 `memory/local/`、`.specify` 机器本地状态、构建产物 |
| `tests/test_portable.py` | 记忆断言改为 `memory/templates/`；新增「新用户不产生跟踪变更」 |
| `requirements.lock` | 只留运行时依赖 |

### 删除

`memory/PROFILE.md`、`memory/ENVIRONMENT.json`、`memory/EXPERIENCE.md`、`memory/README.md`（迁入 `memory/templates/`）、`TODAY-INSTALL-PROMPT.md`（迁入 `adapters/today.md`）。

## 关键接口

```python
# scripts/version_floor.py
MIN: tuple[int, int] = (3, 12)
MAX_EXCLUSIVE: tuple[int, int] = (3, 14)
def check(version_info: tuple[int, ...] | None = None) -> str   # 返回 "3.12.1"；不满足抛 ValueError

# scripts/memory_store.py
def templates_dir(root: Path) -> Path
def local_dir(root: Path) -> Path
def ensure_local(root: Path) -> dict[str, str]                  # {"created":[names], "kept":[names]}
def local_path(root: Path, name: str) -> Path                   # 越界/未知模板 -> ValueError

# scripts/course_context.py
def load_config(root: Path, kind: str, course: str) -> dict | None
def validate_context(root: Path, config: dict, *, new_attempts: int = 0) -> dict
def context(root: Path, kind: str, course: str, as_of: str, *, new_attempts: int = 0) -> dict | None

# scripts/blueprint.py
def validate(obj: object) -> dict                               # {"ok": bool, "errors": [str]}

# scripts/maintenance.py
def plan_uninstall(root: Path) -> dict                          # {"remove": [...], "keep": [...]}
def apply_uninstall(root: Path) -> dict
```

## 任务分解

| # | 任务 | 交付 | 测试 |
|---|---|---|---|
| 1 | 记忆模板迁移 | `memory/templates/*`、`memory_store.py`、安装/doctor/文档改路径、`.gitignore` | `test_memory_isolation.py` |
| 2 | 版本下限统一 | `version_floor.py`、两个安装器、doctor、README | `test_release_contract.py::test_*version*` |
| 3 | 依赖分离 | `requirements-dev.lock`、安装器、doctor 分级 | `test_release_contract.py::test_dependency_split` |
| 4 | 平台中立化 | `adapters/*`、`SKILL.md` 重写、`shared/runtime-guide.md` 去客户端名 | `test_release_contract.py::test_core_is_client_neutral` |
| 5 | 中断续学 | `course_context.py`、`study.py resume` | `test_course_context.py` |
| 6 | 蓝图校验 | `blueprint.py`、`study.py check-lesson` | `test_blueprint.py` |
| 7 | 安装与维护 | 安装器强化、`maintenance.py`、README 维护段 | `test_release_contract.py::test_install_*` |
| 8 | 收尾验收 | 七件套审计件、全量测试、漂移复核 | 全部 |

## 契约迁移说明（旧测试调整）

| 旧断言 | 新断言 | 等价保护 |
|---|---|---|
| `memory/PROFILE.md` 含 "intentionally empty" | `memory/templates/PROFILE.md` 同样为空 | 模板仍随包发行且为空 |
| `memory/ENVIRONMENT.json` `initialized is False` | 同上路径 + `ensure_local` 产物 `initialized is False` | 首次初始化不预填 |
| `not (ROOT/"data").exists()` | 不变 | 运行期数据不入库 |

## Review Focus

1. 用户在**含中文与空格的目录**里运行安装器——路径拼接、`cd`、venv 定位必须仍然成立。
2. 用户在**已有本地记忆**时重跑安装器——`ensure_local` 必须一个字节都不覆盖。
3. 用户把 `memory/local/` 里的文件手工改坏或指向外部路径——`local_path` 必须拒绝而不是跟随。
4. 用户用 3.11 执行任意入口——必须得到「需要 3.12」的可读错误，而不是 pip 解析失败。
5. 用户从项目外的路径（例如 `某课程 资料/`）运行 `study.py`——路径含空格与中文时不得崩溃。
