# AGENTS.md

## 项目三长期规则

本仓库是项目三：Long-term Goal Companion Agent（长期目标陪跑智能体）。

当前主线已经不是旧的 task_pack（任务包）系统。  
新主线是 Companion Agent（陪跑智能体）架构，核心链路是：

```text
CompanionAgentOutput（陪跑智能体输出）
→ validate_companion_agent_output（陪跑智能体输出统一校验入口）
→ run_mutation_node（状态变更节点）
→ Repository（存储访问层）
→ SQLite（轻量数据库）
```

Codex 后续进入本项目时，必须优先读取本文件。
聊天上下文可以作为补充，但不能完全依赖聊天上下文。
真正可靠的上下文应由以下内容共同组成：

```text
AGENTS.md（项目长期规则）
docs/current_status.md（当前项目状态）
最新 phase handoff（阶段交接文档，如果存在）
真实代码文件
测试结果
用户 / GPT 当前明确指令
```

不要根据旧 task_pack（任务包）路线继续发散。

---

## 1. 当前项目方向

项目三现在要做的是 Long-term Goal Companion Agent（长期目标陪跑智能体），不是 daily task pack generator（每日任务包生成器）。

系统未来应支持：

* long-term goal following（长期目标陪跑）
* state-driven orchestration（状态驱动编排）
* strict Agent boundaries（严格智能体职责边界）
* long-term memory（长期记忆）
* recent events（最近事件）
* adaptive user-facing responses（自适应用户回应）
* controlled system-side state updates（受控系统状态更新）

禁止滑回旧路线：

```text
generate task pack（生成任务包）
→ daily feedback（日常反馈）
→ adjust next task pack（调整下一轮任务包）
```

旧 task_pack（任务包）路线已经 deprecated（已废弃）。

## 1.1 旧业务语义层清洗原则

项目三已经从旧 `task_pack（任务包）` 系统转向 Long-term Goal Companion Agent（长期目标陪跑智能体）。

后续所有开发都必须按新项目第一性原理判断旧内容是否保留。

判断标准不是：

```text
旧东西还能不能用？
```

而是：

```text
它是不是新 Companion Agent（陪跑智能体）架构自然需要的东西？
它是否服务当前新主线？
它是否会误导后续 Agent（智能体）开发？
它是否应该被重写成新架构原生形态？
```

清洗对象不是几个关键词，而是整个旧业务语义层，包括但不限于：

```text
旧 workflow（工作流）
旧 route policy（路由策略）
旧 state（状态）
旧 schema（结构定义）
旧 storage（存储）
旧 JSON data（JSON 数据）
旧 mock Agent（模拟智能体）
旧 validator rules（校验规则）
旧 API（接口）
旧 tests（测试）
旧 docs / README（文档）
旧 goal setup（目标建档固定流程）
```

处理原则：

```text
该删的删。
该保留的保留。
该清洗的清洗。
该替换的替换。
该重写的重写。
```

不要因为旧模块“还有点用”就原样保留。
如果旧模块不是新架构自然长出来的，但能力仍有价值，应重写或替换成新架构原生设计。
如果旧模块不服务新主线，也不服务当前明确保留的兼容链路，应删除，不要留作噪音。

这个原则不仅适用于 Phase 4.5，也适用于整个后续项目开发过程。

---

## 2. 总体架构原则

### 2.1 用户侧自由，系统侧严格

`user_visible_response（用户可见回应）` 是用户看到的内容，只要求是 string（字符串）。

它可以是：

* conversation（聊天）
* emotional support（情绪支持）
* small action（微行动）
* diagnostic question（诊断问题）
* reflection question（复盘问题）
* writing prompt（写作题）
* goal reminder（目标提醒）

不要把 `user_visible_response（用户可见回应）` 固定成 task_pack（任务包）结构。
不要要求它必须包含：

```text
new_items（新学习项）
practice_items（练习项）
feedback_options（反馈选项）
task_pack_id（任务包 ID）
```

系统侧输出必须严格。

`update_requests（更新请求）` 必须使用固定结构、固定字段名。
不允许同义不同词。
不允许字段别名兼容。
不允许 Mutation Node（状态变更节点）猜字段。

禁止以下错误兼容：

```text
summary（摘要）不能替代 content（内容）
metadata（元数据）不能替代 payload（载荷）
conditions（适用条件）不能替代 condition_text（条件文本）
```

字段错了就应该校验失败，不应该自动修正。

---

### 2.2 新主线只有三类系统写入

Companion（陪跑）新主线只允许三类系统侧写入：

```text
event_append（追加事件 / 记录写入）
memory_upsert（记忆写入 / 更新）
goal_update（目标更新）
```

对应关系：

```text
event_append（追加事件）→ event_records（事件记录表）
memory_upsert（记忆写入 / 更新）→ memories（记忆表）
goal_update（目标更新）→ goals（目标表）
```

不要新增新的 request_type（请求类型），除非用户和 GPT 明确拍板。

禁止重新引入：

```text
preference_update（偏好更新）
memory_candidate_create（候选记忆创建）
intervention_record_create（干预记录创建）
user_state_update（用户状态更新）
task_pack_status_update（任务包状态更新）
review_queue_update（复习队列更新）
pending_planner_signal（待处理规划信号）
```

如出现新需求，必须先判断能否合并进：

```text
event_append（追加事件）
memory_upsert（记忆写入 / 更新）
goal_update（目标更新）
```

---

### 2.3 Agent 不能直接写库

Agent（智能体）不能直接写 SQLite（轻量数据库）或 JSON 文件。

正确流程是：

```text
Agent（智能体）
→ AgentOutput（智能体输出）
→ update_requests（更新请求）
→ validate_companion_agent_output（陪跑智能体输出统一校验入口）
→ run_mutation_node（状态变更节点）
→ Repository（存储访问层）
→ SQLite（轻量数据库）
```

禁止绕过：

* Pydantic schema validation（结构校验）
* Validator / UpdateRequest Gate（校验器 / 更新请求守门器）
* Mutation Node（状态变更节点）
* Repository（存储访问层）

---

## 3. Agent 职责边界

最重要原则：

> 每个 Agent（智能体）只做自己的事，不能做其他 Agent 的职责。

这不是只限制“非 MemoryAgent（记忆智能体）不能写记忆”。
这是所有 Agent（智能体）的总边界。

---

### 3.1 OrchestratorAgent（编排智能体）

OrchestratorAgent（编排智能体）只负责流程编排。

允许做：

* 读取 state（状态）
* 决定 next_action（下一步动作）
* 决定下一步调用哪个 Agent（智能体）
* 控制 step_count（步数）
* 控制 max_step_budget（最大步数预算）
* 判断是否 finalize（收口）
* 判断是否 safe_fallback（安全兜底）

禁止做：

* 不生成最终用户业务回应
* 不写 memory_upsert（记忆写入 / 更新）
* 不判断记忆质量
* 不提炼记忆
* 不做干预内容
* 不写追问内容
* 不直接更新目标，除非后续明确拍板

OrchestratorAgent（编排智能体）是调度员，不是内容生产者。

---

### 3.2 ClarificationAgent（澄清智能体）

ClarificationAgent（澄清智能体）只负责必要追问。

允许做：

* 判断信息是否不足以继续当前步骤
* 生成必要、低打扰的 clarification question（澄清问题 / 追问）
* 可通过 `event_append（追加事件）` 记录本轮追问事件

禁止做：

* 不做情绪干预
* 不生成完整陪跑回应
* 不写记忆
* 不建议记忆
* 不提交 `memory_upsert（记忆写入 / 更新）`
* 不提交 `memory_signal（记忆信号）`
* 不提交 `memory_candidate（候选记忆）`
* 不更新目标，除非后续明确拍板

ClarificationAgent（澄清智能体）只负责“问清楚”，不负责陪跑、记忆、规划。

---

### 3.3 InterventionAgent（干预智能体）

InterventionAgent（干预智能体）只负责生成用户可见回应 / 干预内容。

允许做：

* 生成 `user_visible_response（用户可见回应）`
* emotional support（情绪支持）
* low-pressure action（低压力行动）
* diagnostic question（诊断问题）
* reflection question（复盘问题）
* writing prompt（写作题）
* 可通过 `event_append（追加事件）` 记录本轮干预事件

禁止做：

* 不写记忆
* 不建议记忆
* 不提交 `memory_upsert（记忆写入 / 更新）`
* 不提交 `memory_signal（记忆信号）`
* 不提交 `memory_candidate（候选记忆）`
* 不提交 `memory_suggestion（记忆建议）`
* 不决定是否调用 MemoryAgent（记忆智能体）
* 不更新目标
* 不做编排
* 不把澄清追问作为自己的主要职责

InterventionAgent（干预智能体）只负责本轮怎么帮助用户，不负责维护长期记忆。

---

### 3.4 MemoryAgent（记忆智能体）

MemoryAgent（记忆智能体）是唯一负责记忆的 Agent。

允许做：

* 读取完整 state（状态）
* 读取 current_input（当前输入）
* 读取 recent_events（最近事件）
* 读取 existing_memories（已有记忆）
* 判断是否需要写记忆
* 判断是否跳过记忆更新
* 提交 0-N 条 `memory_upsert（记忆写入 / 更新）`
* 更新 memory status（记忆状态），例如 candidate（候选）、active（生效）、deprecated（已废弃）、rejected（拒绝）

禁止做：

* 不生成用户可见回应
* 不做情绪支持
* 不追问用户
* 不做干预
* 不更新目标，除非后续明确拍板
* 不编排其他 Agent

只有 MemoryAgent（记忆智能体）可以提交 `memory_upsert（记忆写入 / 更新）`。

---

### 3.5 goal（目标）相关能力

新项目仍然可能需要 `goal（目标）` 这个领域对象。

原因：

- Long-term Goal Companion Agent（长期目标陪跑智能体）需要知道用户追求什么长期目标。
- `active_goal（当前活跃目标）` 可以作为 Context Loader（上下文加载器）读入的上下文。
- `goal_update（目标更新）` 是当前三类系统写入之一，用于更新已有 goal（目标）。

但这不等于旧目标建档固定流程要原样保留。

旧项目里可能存在：

```text
GoalInterpreter（目标解释模块）
goal_draft（目标草稿）
/api/goals/clarify（目标补问接口）
goal_draft_update（目标草稿更新）
固定目标补问流程
```

这些都必须重新判断。

当前新架构基本流程是：

```text
用户输入
→ Context Loader（上下文加载器）构造上下文
→ Orchestrator（编排智能体）判断下一步
→ 如果需要补问，调用 ClarificationAgent（澄清智能体）
→ 如果需要回应，调用 InterventionAgent（干预智能体）
→ 如果需要记忆判断，调用 MemoryAgent（记忆智能体）
```

因此：

* `goal（目标）` 作为领域对象可以保留。
* `active_goal（当前活跃目标）` 作为上下文信息可以保留。
* `goal_update（目标更新）` 作为三类系统写入之一可以保留。
* 旧 `GoalInterpreter（目标解释模块）` 如果已经被 ClarificationAgent（澄清智能体）和 Orchestrator（编排智能体）的新职责取代，应删除或重写。
* 旧 `goal_draft（目标草稿）` 如果只是旧固定目标建档流程的中间产物，而新流程不需要，应删除或替换。
* 旧 `/api/goals/clarify（目标补问接口）` 如果只是旧固定流程入口，而新系统应通过 ClarificationAgent（澄清智能体）处理补问，则应删除、替换或改造成新架构需要的形态。
* 如果某些目标相关代码暂时仍被测试或 API 依赖，不能直接删除，也必须在报告中说明：

  * 为什么暂时不能删
  * 当前依赖是谁
  * 它服务新架构的哪个明确能力
  * 后续什么时候清理或重写

不要默认开发 `GoalAgent（目标智能体）`。
不要把 `GoalAgent（目标智能体）` 写进下一阶段 Agent 核心成员。

Phase 5 之前的核心 Agent 暂定为：

```text
OrchestratorAgent（编排智能体）
ClarificationAgent（澄清智能体）
InterventionAgent（干预智能体）
MemoryAgent（记忆智能体）
```

目标相关能力如果存在，只能作为领域对象、上下文信息或明确保留的兼容链路，不能污染以上 Agent 的职责边界。

---

## 4. 记忆边界

只有 MemoryAgent（记忆智能体）能处理记忆写入逻辑。

非 MemoryAgent（非记忆智能体）禁止提交：

```text
memory_upsert（记忆写入 / 更新）
memory_signal（记忆信号）
memory_candidate（候选记忆）
memory_suggestion（记忆建议）
```

非 MemoryAgent 不允许写：

```text
这里可能值得记忆
建议调用 MemoryAgent
这是一个记忆候选
```

原因：

* 记忆判断是 MemoryAgent（记忆智能体）的职责
* 其他 Agent 提出的记忆建议可能是错的
* OrchestratorAgent（编排智能体）不应该判断记忆质量
* 否则多个 Agent 会变成 semi-general agents（半全能智能体）

是否调用 MemoryAgent（记忆智能体）由 OrchestratorAgent（编排智能体）基于流程和 state（状态）决定。
具体记不记、记什么、怎么记，由 MemoryAgent（记忆智能体）决定。

---

## 5. 校验规则

新 Companion（陪跑）主线的统一校验入口是：

```text
validate_companion_agent_output（陪跑智能体输出统一校验入口）
```

它是新主线唯一校验入口。

内部有两层：

---

### 5.1 第一层：Pydantic parse（结构校验）

负责：

* AgentOutput（智能体输出）外形
* 字段类型
* 固定 payload schema（载荷结构）
* 未知字段
* request_type（请求类型）到 typed payload（类型化载荷）的映射

映射关系：

```text
event_append（追加事件）→ EventAppendPayload（追加事件载荷结构）
memory_upsert（记忆写入 / 更新）→ MemoryUpsertPayload（记忆写入载荷结构）
goal_update（目标更新）→ GoalUpdatePayload（目标更新载荷结构）
```

---

### 5.2 第二层：UpdateRequest Gate（更新请求守门器）

负责：

* request_type（请求类型）是否合法
* Agent permission（智能体权限）
* deprecated request_type（已废弃请求类型）拒绝
* direct-write marker（直接写库标记）拒绝
* role boundary enforcement（职责边界执行）

Validator（校验器）不负责判断：

* 用户回应质量
* 记忆质量
* 干预质量
* 记忆是否有洞察
* 是否应该追问用户

这些属于 Agent（智能体）或 Orchestrator（编排智能体）的职责。

---

## 6. Mutation Node 规则

Mutation Node（状态变更节点）是执行器，不是业务大脑。

允许做：

* 按 request_type（请求类型）分派
* 调用 Repository（存储访问层）
* 生成 ID
* 补 created_at（创建时间）
* 补 updated_at（更新时间）
* 把 dict/list（字典 / 列表）转成 JSON 存储格式
* 返回 MutationResult（状态变更结果）

禁止做：

* 不猜字段别名
* 不判断记忆质量
* 不判断干预质量
* 不判断 Agent 是否应该提交请求
* 不绕过 Validator（校验器）

禁止兼容：

```text
summary（摘要）→ content（内容）
metadata（元数据）→ payload（载荷）
conditions（适用条件）→ condition_text（条件文本）
```

这些必须在校验阶段失败。

---

## 7. 存储规则

当前新 Companion（陪跑）核心存储只有：

```text
goals（目标表）
event_records（事件记录表）
memories（记忆表）
```

不要新增这些表，除非明确拍板：

```text
intervention_records（干预记录表）
memory_candidates（候选记忆表）
user_state（用户状态表）
```

使用 `event_records（事件记录表）` 记录：

* user message（用户消息）
* intervention event（干预事件）
* clarification event（澄清事件）
* fallback event（兜底事件）
* system event（系统事件）

使用 `memories（记忆表）` 存：

* candidate memory（候选记忆）
* active memory（生效记忆）
* deprecated memory（已废弃记忆）
* rejected memory（拒绝记忆）

用 `status（状态）` 区分。

---

## 8. 已废弃旧路线与清洗范围

旧 `task_pack（任务包）` 路线已经废弃。

不要扩展：

```text
task_pack（任务包）
generate_daily_task（生成每日任务）
daily_feedback（日常反馈）
review_queue（复习队列）
pending_planner_signal（待处理规划信号）
cold_start（冷启动）
demo_policy（演示策略）
LearningTaskPack（学习任务包）
MockLearningPlannerAgent（旧模拟学习规划智能体）
MockFeedbackAgent（旧模拟反馈智能体）
```

如果这些旧文件仍存在，只能视为：

```text
legacy compatibility（旧兼容）
deprecated（已废弃）
cleanup candidates（清理候选）
```

它们不能指导新的 Agent 开发。

后续清洗不只针对上面几个关键词，还要检查整个旧业务语义层：

```text
backend/graph/（旧工作流）
backend/orchestrator/route_policy.py（旧路由策略）
backend/schemas/task_pack_schema.py（任务包结构）
backend/schemas/feedback_schema.py（反馈结构）
backend/schemas/state_schema.py（旧状态结构）
backend/agents/mock_agent.py（旧模拟智能体）
旧 storage 表和 repository 函数
旧 JSON 数据
旧 tests（测试）
旧 README / docs（文档）
旧 goal setup（目标建档固定流程）
```

清洗时不要问“旧代码还能不能跑”，而要问：

```text
它是否是新 Companion Agent（陪跑智能体）自然需要的东西？
```

如果不是，就删除、清洗、替换或重写。
不能因为旧东西还能勉强用，就继续拼进新系统。

---

## 9. 开发模式

本项目必须按 large-project mode（大项目模式）推进。

Codex 做较大任务前必须：

1. 读取 `AGENTS.md`
2. 读取 `docs/current_status.md`，如果存在
3. 读取最新 phase handoff（阶段交接文档），如果存在
4. 检查真实文件状态
5. 结合当前聊天上下文中的最新用户 / GPT 指令
6. 明确本轮任务范围
7. 保持任务小而可验收

聊天上下文有价值，但不能完全依赖聊天上下文。
repo（仓库）文档、真实文件状态、测试结果和当前明确指令必须一起构成有效上下文。

做删除或清洗任务时：

* 先检查引用关系
* 再删除 / 清洗 / 替换
* 再运行测试
* 最后报告删除文件、保留文件和保留理由

如果当前目录不是 Git repository（Git 仓库），不要执行大规模删除，除非用户明确批准。

---

## 10. 测试要求

每次开发任务都必须报告：

* modified files（修改文件）
* deleted files（删除文件）
* added files（新增文件）
* tests run（运行的测试）
* test result（测试结果）
* database pollution check（数据库污染检查）

必须确认：

```text
没有生成 data/app.db（真实数据库文件）
没有生成 unexpected .db files（其他非预期数据库文件）
```

新 Companion（陪跑）主线变更通常应覆盖：

```text
schema validation（结构校验）
validator gate（校验器守门）
mutation node execution（状态变更执行）
repository readback（存储读回）
database no-pollution（数据库无污染）
```

---

## 11. 不确定时不要自作主张

遇到以下问题，不要自行发明架构决策，必须请示：

* Agent responsibility boundary（智能体职责边界）
* new request_type（新请求类型）
* memory write authority（记忆写入权限）
* validation boundary（校验边界）
* deleting legacy files（删除旧文件）
* changing API semantics（改变接口语义）
* resurrecting task_pack-related behavior（恢复任务包相关行为）

底层实现细节可以自行决定，例如用 `if` 还是 `while`。
架构边界、产品语义、职责边界不能自行决定。
