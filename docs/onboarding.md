# First-use setup / 首次使用引导 (v0.2.1)

Use the learner's language. One shared learning workflow, with independent
course onboarding and course memory. No separate agent, database service, or
security sandbox is required. Ordinary questions do not trigger an interview.

## 1. Choose the scope and restore

- Explicit installation setup: run the project interpreter with
  `scripts/onboarding.py status`. Ask only about reusable default preferences.
  This interview is optional; a learner can start a specific course immediately.
- Every new or resumed structured course: identify the workflow kind
  (professional/programming) and the learner's stable course ID, using the
  same ID as study.py. Reuse an existing ID for the same course; ask only if
  identity is ambiguous. Never create a fresh ID for each chapter/session.
  Run `scripts/onboarding.py status --kind professional --course biology`
  (substitute actual kind and ID). This checks only that course and global
  defaults, including its review schedule. On first course setup, ask the
  learner to choose **Day** or **Lesson**; Lesson is the default for a new
  course. Persist the choice with scripts/onboarding.py schedule --kind
  professional --course biology --mode lesson --confirm. Existing v1 databases
  without a saved choice default to Day so their FSRS calendar behaviour is
  preserved. If a v2 database already contains Lesson session history but its
  schedule file is missing, infer Lesson so an interrupted session stays
  resumable. Then restore the same course's study.py report/plan.
- A new or incomplete course needs its own short interview, even months after
  another course was configured. Its missing fields are based on its own
  confirmed answers, not the global defaults. Offer existing reusable defaults
  as suggestions for quick confirmation, not as already-confirmed facts.
- Configured courses resume without another interview; deferred courses do not
  prompt again unless explicitly requested. Deferral of one course or global
  setup never suppresses a different course's setup. If no persistence is
  available, disclose the failure and offer session-only settings.
- Do not load other courses' records by default. Deliberate cross-course
  comparisons or shared sources are allowed when relevant and the learner
  requests or approves them. Keep writes in the selected course.

## 2. Ask naturally, in a short interview

Suggested Chinese wording (adapt to scope and prior answers):

1. 这门课采用哪种学习节奏？
   - **Lesson（默认）**：一次主动开始并完成的学习会话算一课；不要求每天学习，复习按已完成课次数推进。
   - **Day**：按日历天数规划，使用 FSRS 计算复习间隔，适合规律、长期学习。
   新课程默认 Lesson；已有 v1 数据库若没有保存过选择，则默认 Day 以保留原有 FSRS 行为。若 v2 数据库已有 Lesson 会话历史但配置文件缺失，则推断为 Lesson，确保中断课次可恢复。用户可以明确切换。
2. 这门课需要试题或练习吗？每次学习后都出题、仅在你要求时出题，还是只讲解？
   如果需要，题型、数量、难度、考试风格、评分方式、考试范围及答案展示时机有什么要求？
3. 这门课有哪些教材、讲义、PDF、PPT/PPTX、Word、真题或参考答案？
   属于**有资料**（课程材料为主）、**部分资料**（材料 + 外部补齐缺口），还是**无资料**（由工作流主动检索权威文献/公开课/官方文档并交叉验证后建体系）？
4. 这门课的讲义和试题分别希望用什么目标平台与格式？例如 **Obsidian**、**Word**（DOCX）、标准 **Markdown** 或**纯文本**（或聊天文字、PDF/PPT/Notebook）；是否需要双语、图示、独立答案、分值？
   已有通用格式可直接确认沿用，也可单独修改。

For installation-wide setup, ask the same categories as reusable preferences,
not the actual inventory of any particular course. For a new course always
confirm its own materials/source policy; never inherit another course's actual
files, syllabus or exam facts. A global materials preference is informational,
not an automatically inherited course material list.

Reuse explicit answers already in the conversation. Do not repeat answered
questions. If practice is none, omit question style and exam output unless
requested. Allow no preference, partial answers, deferral and immediate study.
Only ask follow-ups necessary to resolve missing or conflicting requirements.
Do not promise unsupported PDF/PPT input/output or other file tools.

## 3. Confirm and save

Summarize exactly what will be saved and in which scope. Ask for explicit
confirmation for persistent defaults. Temporary requests stay temporary. Do
not edit SKILL.md, templates, Git, or other courses to save preferences.
Use the project interpreter: Windows .venv/Scripts/python.exe;
Linux/macOS .venv/bin/python.

Commands (run from the project root; pass UTF-8 JSON on stdin for save/remember):

- `scripts/onboarding.py status` reads global defaults without writing.
- `scripts/onboarding.py save --confirm` saves confirmed global defaults.
- `scripts/onboarding.py defer --confirm` defers only the global interview.
- `scripts/onboarding.py status --kind professional --course biology` reads that course and its Day/Lesson schedule.
- `scripts/onboarding.py schedule --kind professional --course biology --mode lesson --confirm`
  saves the explicitly selected schedule mode (`day` or `lesson`). A mode change is
  refused while a Lesson session is active; resume or complete it first.
- `scripts/onboarding.py save --kind professional --course biology --confirm`
  merges confirmed course fields. Omitted fields stay unchanged, JSON null
  explicitly clears a field. To adopt a suggested default, save that value
  after confirmation; it becomes a course preference, not a live dependency.
- `scripts/onboarding.py defer --kind professional --course biology --confirm`
  defers that course only. An explicit later setup and confirmed save resumes it.
- `scripts/onboarding.py remember --kind professional --course biology --confirm`
  accepts a JSON string: the complete curated course-memory summary. Restore
  the previous summary, preserve relevant verified observations, remove stale
  claims, and update it when useful. Empty string clears the summary. Confirm
  the update or obtain the learner's explicit ongoing permission to record
  evidence-backed course observations. Never invent preferences or outcomes.

The confirmation flag is a cooperative-agent contract, not a human signature.
After changes, run status again and verify readback. On failure, report it.

Example save stdin (illustrative, not automatically saved):

```json
{
  "practice": "on_request",
  "question_style": "5 short-answer questions; answers after submission",
  "materials": "PDF and PPTX; course materials first; label external additions",
  "lecture_output": "Markdown, Chinese, mechanism diagrams when useful",
  "assessment_output": "PDF if supported; separate question and answer files"
}
```

practice: none / on_request / regular. Other fields are bounded free text.
Use "no preference" or "not applicable" only if explicitly stated.
Unknown fields remain null. Course memory may contain confirmed requirements,
verified learning observations and validated improvements, not raw chat logs,
credentials, source dumps, sensitive identifiers or fabricated scores. The
actual study.py database remains the authority for assessment evidence.

## 4. Apply and keep moderate isolation

Precedence: current explicit request overrides course defaults, which override
the course master plan (`course_plan.json`) & existing authoritative materials,
which override reusable global defaults, which override ordinary workflow defaults. Safety,
frozen assessment contracts and evidence rules always apply. Before the
interview is complete, reusable global defaults may be used for the current
session, but do not mark the course as configured. No automatic cross-course
material inheritance. If practice none, do not manufacture attempts; if
on_request, assess only when requested; if regular, offer suitable practice.
Apply distinct lecture and assessment output requirements. Disclose missing
renderers or unreadable sources rather than claim success.

Global: memory/local/LEARNING_PREFERENCES.json plus the existing PROFILE.md,
ENVIRONMENT.json and EXPERIENCE.md. Course: memory/local/courses/<kind>/<course>.json
holds its own onboarding status, confirmed preferences and curated memory.
Assessment records, mistakes and review state remain in
`data/<kind>/<course>/study.sqlite3`. V0.2.1 migrates schema v1 to v2
transactionally, adding Lesson sessions, Lesson review state and scheduler-mode
events without rewriting existing concepts, questions, attempts or Day/FSRS
history. The selected mode is stored in `data/<kind>/<course>/schedule.json`.
All runtime memory and course data (including schedule.json) are ignored by Git and excluded from release archives.
Existing installations without a course configuration receive the interview
on first use of that course; global preferences and course histories are kept.
No global hooks, background monitoring, automatic model calls or account edits.
Host-native skill activation and real teaching behavior remain host-dependent.
