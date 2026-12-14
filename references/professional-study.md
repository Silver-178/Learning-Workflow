---
name: professional-study
description: 用户明确要求进行专业课程学习、复习、考试训练时启用；一次只运行此主入口。普通知识问答不触发完整流程。
---
# 专业课学习

Before teaching, restore the selected course's onboarding status and memory using scripts/onboarding.py status --kind <kind> --course <id> and docs/onboarding.md. New courses receive independent setup; do not reuse another course's material inventory or progress. Shared defaults and intentional cross-course connections remain available.
读取 `shared/learning-core.md`、`shared/autonomous-study.md` 与 `shared/output-standards.md`；测评时读取 `shared/assessment-rules.md`；本地命令和 JSON 契约见 `shared/runtime-guide.md`。
先用 `study.py professional <course> align` 对齐学科总规划、知识地图、现有资料、历史学习状态与偏好，再用 `report`/`plan` 读取有效历史，安排到期复习。Lesson 模式先 `lesson-start`（已有活动课次则恢复），结束后 `lesson-complete`；中断时用 `lesson-status` 恢复同一课次，不得把未完成会话计为一课。Day 模式按日历 FSRS，不调用 Lesson 会话命令。未学知识先讲，已学知识先回忆。
支持有资料（`with_materials`）、部分资料（`partial_materials`）与无资料（`no_materials`）三种场景：无资料时须先检索权威教材/高校课程/学术论文/官方文档并交叉验证、筛选整理后通过 `master-plan` 建立唯一总规划与知识地图，严格区分已验证事实（附出处）、合理推断与争议信息，不得把模型记忆直接当可靠资料；存在既有课程资料时不得被网络检索随意覆盖，发现冲突须明确标记处理。
讲解：概念→结构→机制→联系→应用，按重要性选深度，明确来源文件与页码或外部出处链接，课外补充单独标识。资料通过限定 coach_adapter.py 读取，不用原生学习状态。
注册 concept（须与知识地图及先修关系对齐），按课程实际材料或已验证外部来源设计选择、判断、填空、名词解释、简答、图示、推理和综合题。先 freeze（外部来源用 `kind="external"` 且须为 verified/cross-checked），后展示 question 公开题面，等待真实作答。
用户确认辅助等级后 submit；客观题 grade；主观题和图示先 marking 冻结评分点，再 grade 提交逐点评分依据。图像实际读取快照，识别不清标 uncertain。
失败后 feedback、remedy，针对错因补救；同家族新 variant 和延迟 delayed 题，独立复测。深度障碍才启动有预算的 Socratic 策略。
结束前按目标平台（Obsidian/Word/Markdown/纯文本）生成并经 `study.py professional <course> check-output` 完成实际文件读回验收，再由 `plan` 输出回执和复习入口。冲刺模式优先考纲内核心考点及到期任务，不擅自更改考试范围，不修改 FSRS 参数。状态只通过 study.py 写，不伪造用户证据。
P1 支持实际操作；模型教学/视觉判分与真实学习验收需实际用户证据。