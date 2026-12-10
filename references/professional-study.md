---
name: professional-study
description: 用户明确要求进行专业课程学习、复习、考试训练时启用；一次只运行此主入口。普通知识问答不触发完整流程。
---
# 专业课学习

Before teaching, restore the selected course's onboarding status and memory using scripts/onboarding.py status --kind <kind> --course <id> and docs/onboarding.md. New courses receive independent setup; do not reuse another course's material inventory or progress. Shared defaults and intentional cross-course connections remain available.
读取 shared/learning-core.md；测评时读取 shared/assessment-rules.md；本地命令和 JSON 契约见 shared/runtime-guide.md。
先用 study.py professional <course> report/plan 读取有效历史，明确课程资料和目标，安排到期复习。未学知识先讲，已学知识先回忆。
讲解：概念→结构→机制→联系→应用，按重要性选深度，明确来源文件与页码，课外补充单独标识。资料通过限定 coach_adapter.py 读取，不用原生学习状态。
注册 concept，按课程实际材料设计选择、判断、填空、名词解释、简答、图示、推理和综合题。先 freeze，后展示 question 公开题面，等待真实作答。
用户确认辅助等级后 submit；客观题 grade；主观题和图示先 marking 冻结评分点，再 grade 提交逐点评分依据。图像实际读取快照，识别不清标 uncertain。
失败后 feedback、remedy，针对错因补救；同家族新 variant 和延迟 delayed 题，独立复测。深度障碍才启动有预算的 Socratic 策略。
结束前 plan 输出回执和复习入口。冲刺模式优先考点及到期任务，不修改 FSRS 参数。状态只通过 study.py 写，不伪造用户证据。
P1 支持实际操作；模型教学/视觉判分与真实学习验收需实际用户证据。