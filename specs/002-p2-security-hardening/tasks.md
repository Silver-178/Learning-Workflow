# Tasks — P2 安全整改

`[ ]` 未完成 / `[x]` 完成。每项以 RED → GREEN → 全绿 → 提交为准。

## Task 1 — P2.0 路径作用域门禁（必须先完成）

- [x] 1.1 RED：`scope_root` 拒绝 `Path('\.')`、盘根、UNC、主目录、相对/空路径、不存在目录
- [x] 1.2 RED：拒绝 `Path('\.')` 时不得发生任何遍历（用探针目录证明）
- [x] 1.3 RED：`bounded` 拒绝穿越、链接、重解析点、跨盘
- [x] 1.4 RED：`bounded` 不再依赖进程 CWD
- [x] 1.5 GREEN：实现 `scripts/safe_paths.py`；`coach_adapter` 复用之
- [x] 1.6 GREEN：审计脚本改用 `scope_root` + `walk_guarded`
- [x] 1.7 全绿 → 提交

## Task 2 — P2.1 记忆与卸载安全

- [x] 2.1 RED：`memory_store.local_path` 拒绝落在 `memory/local/` 之外
- [x] 2.2 RED：并发初始化只产生一份，且不覆盖已有内容
- [x] 2.3 RED：`maintenance` 计划含受保护路径时整体拒绝执行
- [x] 2.4 RED：删除失败要上报，不静默
- [x] 2.5 RED：缓存扫描不得穿过链接删除受保护目录内容
- [x] 2.6 GREEN：实现
- [x] 2.7 全绿 → 提交

## Task 3 — P2.2 SQLite 与状态可靠性

- [x] 3.1 RED：未知 schema 版本必须拒绝，不自动重建
- [x] 3.2 RED：损坏库（非 SQLite 文件）必须明确报错
- [x] 3.3 RED：缺表必须明确报错
- [x] 3.4 RED：重复 submit / 重复评分保持幂等
- [x] 3.5 RED：并发写入不产生重复 attempt
- [x] 3.6 GREEN：实现
- [x] 3.7 全绿 → 提交

## Task 4 — P2.3 历史证据与蓝图

- [x] 4.1 RED：manifest 条目逃逸归档目录必须拒绝
- [x] 4.2 RED：state 与课程身份/配置/课表不完全绑定必须拒绝
- [x] 4.3 RED：SQLite 读失败不得返回 0 作答
- [x] 4.4 RED：历史锚点不覆盖新证据
- [x] 4.5 RED：blueprint 拒绝重复 ID、超规模输入、非法结构
- [x] 4.6 GREEN：实现
- [x] 4.7 全绿 → 提交

## Task 5 — P2.4 执行边界

- [x] 5.1 RED：无授权令牌不得执行代码
- [x] 5.2 RED：令牌与提交哈希不一致必须拒绝
- [x] 5.3 RED：冻结测试被篡改必须拒绝
- [x] 5.4 RED：模块名/课程归属不符必须拒绝
- [x] 5.5 RED：超时/异常退出不得提交成绩
- [x] 5.6 RED：正式测评仍然 fail-closed
- [x] 5.7 GREEN：实现
- [x] 5.8 全绿 → 提交

## Task 6 — P2.5 供应链与隐私

- [x] 6.1 RED：锁定版本与安装元数据必须一致
- [x] 6.2 RED：`coach_adapter` 实际调用不写用户主目录（设 HOME 探针）
- [x] 6.3 RED：发行树内无私人路径/库/记忆（复用扫描）
- [x] 6.4 GREEN：实现与运行
- [x] 6.5 全绿 → 提交

## Task 7 — P2.6 制品扫描与验收

- [x] 7.1 RED：制品扫描在无 `.git` 目录上可用
- [x] 7.2 RED：拒绝链接与穿越条目
- [x] 7.3 RED：白名单、单一 Skill 入口、许可证完整性、无硬编码个人路径
- [x] 7.4 GREEN：实现 `scripts/verify_release.py`
- [x] 7.5 全量回归 + S01–S10 矩阵
- [x] 7.6 产出 `.release-audit/P2-*` 八件套
- [x] 7.7 提交并停止
