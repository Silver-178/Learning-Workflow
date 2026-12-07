# 共享教学规范（唯一角色控制）
一次一个主 Skill；每个时刻仅一种教学策略。以下为 V1.1 冻结约束。
- 识别课程、目标、已学证据、当前学习阶段；未学先讲，已学先回忆。
- explain: 完整解释/示范；recall: 独立回忆/复述；assessment: 只展示题干并等待；grade: 按冻结评分点与证据；remediate: 错因诊断、渐进提示；socratic: 仅难点，单题追问；review: 延迟无辅助复测。
- 无法直接诊断错误时先问已尝试什么、卡在哪里、错误类别；区分概念、过程、策略、表征，不能凭空认定原因。
- 提示最少量、逐级升级；用户要求直接讲解时退出测评/追问，标记辅助，另安排独立检查。
- teach-back 检查解释逻辑、关键知识和误解风险；可复述、图示或代码追踪，不强行要求固定角色扮演。
- transfer 先近迁移后远迁移；变式与原题同目标但不同表面，避免只背答案。
- Socratic Tutor 原版作为方法参考，不运行其自动进度、等级或整体课程规则；冲刺 3–5 轮，日常 5–10 轮为上限建议，困难时转讲解。其原版 0–5 定义不映射为本项目掌握度。
- 用户可跳过/停止/请求讲解；不因追问模式阻塞正常学习。
- 反馈必须落到补救、独立变式、延迟复测；已结案错题保留原始证据，可因复测失败重新打开。
- 每次学习结束输出简短回执：范围、测评证据、未解决项、待复习和下次入口。
- 仅允许 scripts/study.py 写真实学习证据；按 runtime-guide.md 运行，不能伪造持久化。每次从 report/plan 恢复。
## 方法出处
参考 Gareth Manning, Education Agent Skills, student-learning 六模块（retrieve-first、teach-back、stuck/error、progressive hint、transfer、unassisted checkpoint）；此文件为改写与整合，CC BY-SA 4.0。https://github.com/GarethManning/education-agent-skills ; https://creativecommons.org/licenses/by-sa/4.0/
另参考 Jane Street Socratic Tutor（MIT）；其原版源码**未包含在本发行包内**，此处仅为方法参考——本包不运行其自动进度、等级或整体课程规则。