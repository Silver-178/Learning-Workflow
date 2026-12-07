# Implementation Plan — P2 安全与数据可靠性

**Spec**: `specs/002-p2-security-hardening/spec.md`

## 架构

一个新增模块 `scripts/safe_paths.py` 承担全部路径判定，其余模块只调用它，不再各自写 `is_relative_to`。这样「作用域」只有一处可审计的实现，测试也只针对一处。

其余整改都是「在既有模块里加校验 + 加负面测试」，不改变对外命令语义（除 P2.4 的授权参数）。

## 文件变更

| 文件 | 变更 |
|---|---|
| `scripts/safe_paths.py` | **新增**：`scope_root()` / `bounded()` / `is_link()` / `walk_guarded()` |
| `scripts/coach_adapter.py` | `bounded` 改为从 `safe_paths` 导入并保持导出名 |
| `scripts/memory_store.py` | 目标限定 `memory/local/`；三步预检；`O_EXCL` 并发安全 |
| `scripts/maintenance.py` | 计划先全量校验；保护集；失败上报；缓存扫描排除受保护目录 |
| `scripts/study.py` | schema 版本门禁、损坏库拒绝、原子提交与回滚加固、授权参数 |
| `scripts/course_context.py` | 归档内 `bounded(archive, ...)`；完整绑定；读失败不降级 |
| `scripts/blueprint.py` | ID 唯一、规模上限、更严结构 |
| `scripts/grade.py` | 授权令牌与提交哈希绑定；失败不提交成绩 |
| `scripts/verify_release.py` | **新增**：无 Git 的发行制品扫描 |
| `tests/test_safe_paths.py` | **新增** |
| `tests/test_fs_safety.py` | **新增** |
| `tests/test_sqlite_integrity.py` | **新增** |
| `tests/test_evidence_binding.py` | **新增** |
| `tests/test_execution_boundary.py` | **新增** |
| `tests/test_supply_chain.py` | **新增** |
| `tests/test_release_scan.py` | **新增** |

## 关键接口

```python
# scripts/safe_paths.py
class ScopeError(ValueError): ...
def is_link(path: Path) -> bool
def scope_root(raw, *, marker: tuple[str, ...] = ()) -> Path
def bounded(root: Path, path: Path, *, must_exist: bool = False) -> Path
def walk_guarded(root: Path, *, skip: frozenset[str] = ...) -> Iterator[tuple[str, Path]]
def assert_no_link_chain(root: Path, path: Path) -> None

# scripts/memory_store.py
def local_path(root, name) -> Path          # 必须落在 memory/local/ 下
def ensure_local(root) -> dict              # {"created": [...], "kept": [...]}

# scripts/maintenance.py
def plan_uninstall(root) -> dict            # {"remove": [...], "keep": [...], "refused": [...]}
def apply_uninstall(root) -> dict           # {"removed": [...], "failed": [...], "skipped": [...]}

# scripts/grade.py
def consent_token(submission_sha256: str) -> str
def run_public(root, course, test_ref, answer, *, consent: str | None = None) -> dict
```

## 任务

| # | 任务 | 门 |
|---|---|---|
| 1 | safe_paths + INC-001 回归测试 | P2.0，先行，其余任务依赖它 |
| 2 | memory_store 与 maintenance | P2.1 |
| 3 | SQLite 与状态可靠性 | P2.2 |
| 4 | 历史证据绑定与 blueprint | P2.3 |
| 5 | 执行边界与授权 | P2.4 |
| 6 | 供应链与实际调用验证 | P2.5 |
| 7 | 发行制品扫描与 S01–S10 矩阵 | P2.6 |

## Review Focus

1. 传入 `Path('\.')`、盘根、主目录、不存在的目录——门禁必须拒绝且**不发生任何遍历**。
2. 学习者把 `memory/local/` 换成指向项目外的 junction——写入必须拒绝而不是跟随。
3. 目录里存在指向 `data/` 的链接——卸载的缓存扫描不得穿过它删除。
4. 数据库被外部进程改坏或换成未知 schema——`study.py` 必须明确报错，不得静默重建。
5. 归档 manifest 里写了 `../other/state.json`——必须拒绝，而不是「在项目内所以放行」。
