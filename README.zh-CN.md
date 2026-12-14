# Learning Workflow（中文说明）

<p align="center">
  <img src="assets/logo.png" alt="Learning Workflow logo" width="160">
</p>


**不止于问答，而是系统学习。**

Learning Workflow 是一个开源、本地优先的 AI Agent 结构化学习工作流。
它帮助学习者规划课程、系统学习、独立考核和长期复习，将零散的 AI 问答组织成可持续的学习过程。每门课程可选择按日历推进的 Day/FSRS，或按完成课次推进的 Lesson 自主节奏（新课程默认 Lesson）。
它是一个 **Skill 包**：一组教学规则加若干小型确定性脚本，不是云服务，也不是聊天机器人。

## 适合谁？

| 目标人群 | 工作流如何帮助你 |
|---|---|
| 高中生与大学生 | 结合教材、课堂资料与课程目标，系统学习高中学科和大学专业课程。 |
| 跨专业自学者 | 将 AI Agent 用作课程设计师、学习导师与考核者，从基础知识出发规划跨学科学习路线。 |
| 社会性考试与职业考核备考者 | 在拥有可靠考试大纲、教材、题库和参考答案的前提下，组织备考、训练、错因补救与复习。 |
| 零基础编程学习者 | 从零开始规划学习路线，逐步讲解、编程实践与独立测评；随包练习以 Python 为主。 |

目标是帮助你独立理解和运用知识，而不是让 Agent 代替你学习。
工作流负责组织教学流程与记录学习证据，不保证 AI 回答正确、考试成绩或学习效果。

**它做了四件单靠提示词做不到的事：**

1. **双通道，同一套契约，兼顾有资料与无资料自主学习。** `professional-study`
   面向课程与考试，`programming-study` 面向代码练习。两者共享同一套教学顺序，
   支持**有资料**、**部分资料**与**无资料**（主动检索权威来源并交叉验证、区分已验证/推断/争议）三种模式。
2. **可以相信的状态与单一权威总规划。** 每门课一个 SQLite 库加一份唯一
   `course_plan.json`，任务前五项 `align` 对齐、考试范围变更受保护、FSRS 间隔复习、出题先冻结、跨进程恢复。
3. **双节奏复习。** Day 按日历和 FSRS 规划长期复习；Lesson 按完成的学习会话推进，复习间隔 1→2→4→8 课，答错回到下一课复习。
4. **多平台输出质检与客户端中立。** 内置 `check-output` 按 Obsidian、Word（`.docx`）、Markdown 与纯文本适配并做真实文件读回验收；各客户端的接入说明在 [`adapters/`](adapters/README.md)，且**均未声称可以自动安装**。

## 快速开始

要求：**Python 3.12 或 3.13**。不需要管理员权限，不装全局包，不常驻后台服务。

```bash
# Windows
powershell -ExecutionPolicy Bypass -File .\install.ps1

# macOS / Linux
bash ./install.sh
```

安装器会建立项目内 `.venv`、安装锁定依赖、跑一遍测试、再执行环境体检。
含空格或中文的路径可用。

然后在你的客户端里加载根目录的 [`SKILL.md`](SKILL.md)，并明确只要一条通道：

> 「用专业课模式帮我学这一章。」

不想装依赖也可以先看两个可运行示例（不联网、不调用模型）：

```bash
python examples/professional-course/run.py
python examples/programming-course/run.py
```

两个示例只在临时目录里写文件，跑完打印摘要。它们证明状态机跑得通，
**不是**学习效果的证据。

## 一次学习的流程

1. 先用 `align`、`report` / `plan` 对齐单一总规划、知识地图、现有资料、状态与偏好；Lesson 模式在开始学习前启动或恢复课次，结束时显式完成，Day 模式无需会话命令。
2. 根据你的既有证据，决定讲解、回忆还是测评（基于本地资料或交叉验证的外部来源）。
3. 出题前冻结题目与评分标准。
4. 你作答之后才评分，评分对冻结标准。
5. 错题变成：错因诊断 → 更小的提示 → 新变式 → 延迟复测。
6. 产出讲义或文档经 `check-output` 真实读回验收后，给出回执与下一个具体动作。

纯讲解也是有效的一次学习，不会硬造测评记录。

## 首次使用设置

安装后可先设置通用偏好，也可直接开始学科。每门新学科独立选择 Day 或 Lesson（默认 Lesson），再引导试题需求及风格、PDF/PPT/教材及资料范围、讲义与试题格式。已有通用偏好可确认沿用，不重复提问；学科独立保存配置、学习经验和引导状态，返回该学科时自动恢复。通用配置在 memory/local/LEARNING_PREFERENCES.json，学科记忆在 memory/local/courses/，原有学习记录不变。允许按学科暂缓、修改或有意共享知识，不混合成绩与资料。详见 [首次使用引导](docs/onboarding.md)。

## 数据放在哪里

| 路径 | 内容 | 是否入库 |
|---|---|---|
| `data/` | 课程数据库、Day/Lesson 选择、缓存、提交、判题产物 | 永不 |
| `memory/local/` | 你的画像与已验证经验 | 永不 |
| `memory/templates/` | 只读空白模板 | 是 |
| `dist/` | 本地发行构建 | 永不 |

`data/` 与 `memory/local/` 首次使用时创建，并写在 `.gitignore` 里，
所以这个项目被复制时不会带走任何人的学习历史。

## 平台状态

| 平台 | 已完成的验证 | 状态 |
|---|---|---|
| Windows 11 + Python 3.13 | v0.2.1：419 项通过、7 项跳过；依赖、体检、示例、隐私扫描、CLI 冒烟和预览制品验证均通过。此前 v0.2.0 安装生命周期也已通过。 | **v0.2.1 本机已验证** |
| Windows + Python 3.12 | v0.2.0 测试套件 | **仅有此前 CI 基线** |
| Ubuntu + Python 3.12 / 3.13 | v0.2.0 测试、依赖检查和安装生命周期 | **仅有此前 CI 基线** |
| macOS + Python 3.12 / 3.13 | v0.2.0 测试、依赖检查和安装生命周期 | **仅有此前 CI 基线** |

[GitHub Actions 运行 48261083940](https://github.com/Silver-178/Learning-Workflow/actions/runs/48261083940)
已完成，**12/12 个 job 全部通过**，但该次运行验证的是 v0.2.0 基线。
v0.2.1 的新调度功能目前已在 Windows 11 / Python 3.13 本机验证；
**v0.2.1 尚未运行跨平台 CI**。接收方客户端的原生 Skill 加载与真实学习者效果也仍未验证。
详见 [docs/platform-compatibility.md](docs/platform-compatibility.md)。

## 更新与卸载

- **更新**：用新版本覆盖项目文件，再跑一次安装器。`data/` 与 `memory/local/` 不受影响。
- **卸载**：先 `python scripts/maintenance.py plan` 预览，再 `apply`。
  只删除本地环境与缓存，学习数据与本地记忆保持原样。
  请用**系统 Python** 执行卸载；用项目自己的解释器时，工具会拒绝而不是留下半删的环境。

## 安全边界

- **公共 pytest 判题不是沙箱。** 只有在明确授权后才会执行可信练习测试；
  它限制环境变量并设置超时，但不隔离文件系统、网络或子进程。
- **执行代码需要对这一次提交的明确同意。** 需要 `--trusted-code` 加上为该提交
  打印的 `--consent` 令牌。令牌把同意绑定到具体字节，**不是**人类签名，
  也挡不住愿意自己计算令牌的调用方。
- **这些检查约束的是本代码库，不是你的 shell。** 路径守卫限制这些脚本的读写删，
  不约束你在它之外执行的任意命令。
- **正式隐藏代码测评保持关闭**，在独立操作系统级隔离边界存在之前一律 fail-closed。
- 主观题的模型评分仍需要真实证据与人工判断。

## 文档

- [快速上手](docs/quickstart.md)
- [架构说明](docs/architecture.md)
- [平台兼容性](docs/platform-compatibility.md)
- [故障排查](docs/troubleshooting.md)
- [English README](README.md)

## 许可证

本仓库中原创代码与文档采用 **MIT**，© 2026 CyberSilver —— 见根目录 [`LICENSE`](LICENSE)。

本仓库是**混合许可**：

| 内容 | 许可证 |
|---|---|
| 原创脚本、文档、测试、示例、安装器 | MIT |
| Exam Cram Coach 运行时（`upstream/exam-cram-coach/**`） | MIT，© 2026 ZeKaiNie |
| Exercism 练习（`resources/exercism/**`） | MIT，© 2021 Exercism |
| `shared/learning-core.md`（改编教学内容） | **CC BY-SA 4.0** |
| 运行时依赖 | 各自许可；安装获取，不随包分发 |

`shared/learning-core.md` **不会**被重新授权为 MIT：它改编自 CC BY-SA 4.0 内容，
保留该许可与署名。逐文件说明见 [`LICENSES/THIRD_PARTY_NOTICES.md`](LICENSES/THIRD_PARTY_NOTICES.md)。
