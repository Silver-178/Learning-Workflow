# Autonomous Study & Master Plan Governance (v0.2.1)

本规范定义三种资料场景的运行规则、无资料自主构建知识体系的方法，以及「单一权威总规划 + 既有资料与状态对齐」强约束。

## 1. 三种学习资料场景

| 场景 | `material_mode` | 核心依据与规则 |
|---|---|---|
| **有资料** | `with_materials` | 以用户提供的教材、PPT、PDF、讲义、真题及参考答案为主要依据；`materials` 至少声明 1 份资料；外部检索仅作补充说明，不得覆盖课程权威资料。 |
| **部分资料** | `partial_materials` | 以已有课程资料为基础，主动检索外部权威资料填补知识缺口（`gaps`）并标明出处；不得擅自改写既有资料给出的核心定义、范围或评分口径。 |
| **无资料** | `no_materials` | 主动检索互联网、可靠知识库与公开文献建立课程知识体系，完成交叉验证与来源登记后，再制定总规划并展开教学、练习、测评、错题诊断与 FSRS 复习。 |

三种场景共享同一套教学契约、测评冻结规则、错题闭环和 `scripts/study.py` 唯一学习状态库。Day 模式使用 FSRS 日历复习；Lesson 模式使用完成课次数驱动的独立复习队列。

## 2. Day / Lesson 双节奏与复习规则

每门课程独立保存 `schedule.json`，不跨课程继承。新课程默认 `lesson`，首次引导时允许用户改选 `day`；已有 v1 学习数据库且没有模式文件时默认 `day`，以保留既有 FSRS 日历语义；若 v2 数据库已有 Lesson 会话历史但配置文件缺失，则推断为 `lesson`，避免中断课次无法恢复。模式切换必须在没有活动 Lesson 会话时进行。

- **Day**：保留 FSRS（目标保持率 0.90、关闭 fuzzing 的现有配置），复习到期由真实时间计算。
- **Lesson**：一次主动开始并完成的会话算一课；开始后中断会保留同一活动会话，重新进入时恢复，不重复计数。只有显式完成才推进课次。
- 新回忆锚点在创建时排入下一课；若在活动 Lesson 内首次建立，则排入其后的下一课。成功复习后间隔依次扩展为 2、4、8 课（上限 8）；失败重置为下一课（间隔 1）。未到期项目不标记为已复习。
- 只有有效、独立（solo）的回忆作答会改变 Lesson 间隔；hinted/assisted、uncertain 或编程代码作答不推进该调度。一个 Lesson 内同一项目多次作答，以该课次最后一次有效独立评分作为本次结果。
- Lesson 模式只用已完成课次数，不把日历天数换算成 Lesson；Day 模式只用 FSRS，不读取 Lesson 间隔。

## 3. 无资料自主检索与证据分级

无资料模式下禁止凭模型记忆直接下断言或堆砌原始搜索结果：

1. **优先检索权威来源**：经典教材、高校公开课（如课程大纲与讲义）、同行评审学术论文、官方文档、权威标准或专业参考库（`source_type`: `textbook` / `university-course` / `paper` / `official-docs` / `reference`）。
2. **筛选、整理与交叉验证**：重要概念、公式、参数、机制和考点至少与独立权威来源交叉核对（`cross_checked: true`），保留标题、来源类型、URL 或定位器（`url` / `locator`）、检索日期与精炼摘要，禁止直接粘贴未筛选的搜索摘录。
3. **三类认知状态严格区分**：
   - `verified`：已有可靠来源或交叉验证支撑，必须在 `knowledge_claims` 中绑定至少 1 个有效 `source_refs`（程序拒绝无来源的 `verified` 断言）。
   - `inferred`：基于已验证事实做出的合理教学推演或衔接说明，必须明确标注为推断。
   - `disputed`：不同权威教材或学派存在符号、定义或结论分歧时，必须如实并列说明，不得擅自隐藏或偏袒其一。
4. **出题来源冻结**：基于外部资料出题时，`study.py freeze` 使用 `source.kind = "external"`，且 `verification` 必须为 `"verified"` 或 `"cross-checked"`，同时附带 `url`、`locator` 或 `page`。`inferred` 与 `disputed` 不得直接作为唯一客观标准答案。

## 4. 单一权威总规划（`course_plan.json`）

每门课程仅允许存在一份总规划：`data/<kind>/<course>/course_plan.json`（由 `scripts/course_plan.py` / `scripts/study.py master-plan` 校验并原子写入）：

- **唯一性**：禁止在对话、讲义或临时笔记中另起第二套总规划、平行进度表或冲突的考纲清单。
- **核心组成**：`material_mode`、`goals`（总目标、基础水平、时间预算、考试范围 `exam_scope`、考核要求、目标日期）、`materials`、`external_sources`、`knowledge_map`（有序教学单元、`order`、单元先修依赖 DAG、知识点 `concepts`、`priority`、`in_exam_scope`、`source_refs`）、`knowledge_claims`、`conflicts`、`gaps` 与 `output_target`。
- **与 `study.py` 协同**：`study.py plan` 读取 `course_plan.json` 的 `knowledge_map` 顺序排布未掌握知识点，并在 `exam` 模式下默认优先 `in_exam_scope` 的核心概念；FSRS 到期复习、待评分记录与未结案错题始终优先，不改变 FSRS 评分和到期时间。
- **范围变更保护**：修改既定 `material_mode`、`goals.objective`、`goals.exam_scope` 或 `goals.target_date` 必须显式确认并传入 `--allow-scope-change`，禁止擅自缩减或改写考试范围与学习目标。

## 5. 任务前五项对齐（`study.py align`）

执行任何讲解、出题、规划或讲义生成任务前，先运行只读对齐检查：

```bash
scripts/study.py <kind> <course> align
```

对齐检查强制核对五项要素：
1. 学科总规划与学习目标（`course_plan.json`）。
2. 课程知识地图、知识点覆盖与先修顺序 DAG。
3. 已有教材、课件、讲义、真题与参考答案（磁盘 `materials/` 与规划声明一致性）。
4. 当前学习状态、历史成绩、待评分项、未结案错题与 FSRS 到期复习（`study.sqlite3`）。
5. 学科专属配置与全局偏好（`onboarding.py`）。

## 6. 优先级与冲突处理原则

配置与约束冲突时严格按以下五层优先级解析：

> **本次明确要求 → 学科专属配置 → 学科总规划与已有权威资料 → 全局偏好 → 工作流默认规则**

- 新增知识点必须先对齐现有 `knowledge_map` 与先修关系，再注册到 `study.py concept`。
- 发现资料冲突（`material_conflict`）、规划矛盾（`plan_contradiction`）、范围漂移（`scope_drift`）或来源争议（`source_dispute`）时，必须在 `conflicts` 中登记并显式处理；存在未解决阻断项时不得静默忽略。
- 安全边界、作答冻结、禁止代答与真实证据规则不受偏好覆盖。
