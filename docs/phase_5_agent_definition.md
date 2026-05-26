# Phase 5 Agent Definition and Main Workflow

## 1. Phase 5 Purpose（阶段目的）

Phase 5 的目标是正式进入项目三 P0 多 Agent 系统开发。

本阶段不是继续清理旧路线，也不是直接接真实 LLM（大语言模型），而是先把 Long Term Learning Agent（长期目标陪跑 Agent）的核心运行骨架搭起来：

```text
用户输入
↓
加载上下文
↓
构造 CompanionState（陪跑状态）
↓
OrchestratorAgent（编排智能体）自由编排
↓
调用 ClarificationAgent / InterventionAgent / MemoryAgent
↓
OrchestratorAgent finalize（收口）
↓
统一校验
↓
统一状态变更
↓
返回用户可见回应
```

Phase 5 P0 要证明的不是“模型说得很好听”，而是：

```text
1. 多 Agent 职责边界能守住。
2. 上下文能被稳定加载进 state。
3. OrchestratorAgent 能做 next_action（下一步动作）判断。
4. 子 Agent 输出不会直接污染数据库。
5. update_requests（更新请求）只在 finalize 后统一校验、统一提交。
6. fallback（兜底）触发时默认不入库。
7. 真实 LLM 接入前，系统骨架已经可通过 mock / fake agent 测试。
```

---

## 2. Current Baseline after Phase 4.5（Phase 4.5 后当前基线）

Phase 4.5 已完成，旧路线主干已经清理完成。

当前项目已经不再以旧的：

```text
task_pack（任务包）
daily_feedback（日常反馈）
cold_start（冷启动）
goal setup（目标建档固定流程）
JSON 文件长期库
```

作为主线。

当前系统写入类型收敛为三类：

```text
event_append（追加事件）
memory_upsert（记忆写入 / 更新）
goal_update（目标更新）
```

当前目标语义：

```text
goal_update（目标更新）统一表示覆盖 current_goal_snapshot（当前目标快照）。

第一次目标写入也是 goal_update。
目标层不区分 create / update。
每个 user_id（用户 ID）只保留一版当前目标快照。
目标变化历史如有需要，由显式 event_append 记录，不由 Mutation Node 自动生成。
```

当前 Agent 权限边界：

```text
OrchestratorAgent（编排智能体）：
不提交 update_requests（更新请求）。

ClarificationAgent（澄清智能体）：
允许 event_append（追加事件）和 goal_update（目标更新）。
禁止 memory_upsert（记忆写入 / 更新）。

InterventionAgent（干预智能体）：
允许 event_append（追加事件）。
禁止 goal_update 和 memory_upsert。

MemoryAgent（记忆智能体）：
只允许 memory_upsert。
禁止 event_append 和 goal_update。
```

这些权限边界必须继续由 validator（校验器）保护。
Phase 5 不重新打开已收敛的系统写入类型。

---

## 3. P0 Scope（P0 范围）

Phase 5 P0 只做一个最小可运行的 Companion Agent（陪跑智能体）多 Agent 骨架。

P0 包含：

```text
1. Context Loader（上下文加载器）
2. CompanionState（陪跑状态）
3. OrchestratorAgent（编排智能体）
4. ClarificationAgent（澄清智能体）
5. InterventionAgent（干预智能体）
6. MemoryAgent（记忆智能体）
7. 自由编排 loop
8. finalize（收口）机制
9. safe_fallback（业务级安全降级）
10. hard_fallback（系统级硬兜底）
11. finalize 后统一 validate + mutation
12. 基础 prompt（基础提示词）
13. Skill Loader（技能加载器），位于基础 prompt 之后、真实 LLM 之前
14. mock / fake agent 合同测试
15. 真实 LLM Adapter（大语言模型适配器）接入
16. 场景测试和第三方评估
```

---

## 4. Non-Goals（不做什么）

Phase 5 P0 明确不做：

```text
1. 不做内容池。
2. 不做 RAG（检索增强生成）。
3. 不做浏览器。
4. 不做 MCP（模型上下文协议）。
5. 不做外部搜索。
6. 不做实时事实查询。
7. 不做用户上传知识库。
8. 不做文件问答。
9. 不做 Record Retrieval Tool（记录检索工具）。
10. 不做全量历史记录分析。
11. 不做前端。
12. 不做自动长期任务调度系统。
13. 不做复杂多用户权限。
14. 不做长期 system logs（系统日志）平台。
15. 不做心理咨询产品。
```

补充说明：

```text
未来如果需要查询大量 event_records（事件记录），例如“列出所有背过的单词并按时间排序”，应作为 Agent 工具箱里的 Record Retrieval Tool（记录检索工具）设计，而不是塞进 Context Loader（上下文加载器）。

未来如果需要外部事实能力，应优先考虑 browser / MCP / external search（浏览器 / 模型上下文协议 / 外部搜索）工具，而不是自建内容池。
```

---

## 5. Agent Roles and Boundaries（Agent 职责边界）

### 5.1 OrchestratorAgent（编排智能体）

职责：

```text
1. 读取 CompanionState（陪跑状态）。
2. 判断当前 next_action（下一步动作）。
3. 决定调用哪个子 Agent。
4. 判断是否 continue（继续编排）、finalize（收口）或 safe_fallback（业务级安全降级）。
5. 控制本轮自由编排方向。
```

禁止：

```text
1. 不生成最终用户可见业务内容。
2. 不直接写 memory_upsert。
3. 不直接写 goal_update。
4. 不直接写 event_append。
5. 不判断记忆质量。
6. 不代替 ClarificationAgent 结构化目标。
7. 不代替 InterventionAgent 回应用户。
8. 不代替 MemoryAgent 提取记忆。
```

OrchestratorAgent 是业务调度脑，但不是内容生成 Agent。
它只决定“下一步该找谁”，不替子 Agent 干活。

---

### 5.2 ClarificationAgent（澄清智能体）

职责：

```text
1. 处理目标、需求、意图、状态、指代、约束不清的问题。
2. 在必要时生成澄清问题。
3. 在用户信息足够时结构化 current_goal_snapshot（当前目标快照）。
4. 提交 goal_update（目标更新）请求。
5. 必要时提交 event_append（追加事件）记录目标相关业务事件。
```

禁止：

```text
1. 不做普通干预回应。
2. 不做学习陪跑建议。
3. 不做情绪支持。
4. 不做记忆判断。
5. 不写 memory_upsert。
6. 不做 Orchestrator 的路由判断。
```

ClarificationAgent 不是只会“问问题”的 Agent。
它的职责是处理“澄清 / 目标结构化”。如果目标已经足够明确，它可以不追问，直接产出 goal_update。

---

### 5.3 InterventionAgent（干预智能体）

职责：

```text
1. 生成用户可见回应。
2. 处理学习陪跑、低动力启动、情绪阻断、复盘调整、边界回应等交互场景。
3. 在必要时提交 event_append（追加事件）。
```

禁止：

```text
1. 不写 goal_update。
2. 不写 memory_upsert。
3. 不判断是否调用其他 Agent。
4. 不做目标结构化。
5. 不做记忆提取。
6. 不做外部搜索。
7. 不假装有内容池 / RAG / 浏览器 / MCP。
```

InterventionAgent 是面向用户的回应 Agent，但它不是全能对话大脑。
它只处理本轮用户可见干预，不负责目标、记忆、编排或入库决策。

---

### 5.4 MemoryAgent（记忆智能体）

职责：

```text
1. 判断当前输入、上下文和已有记忆中是否存在值得写入 / 更新的长期记忆。
2. 生成 memory_upsert（记忆写入 / 更新）请求。
3. 为记忆提供 evidence（证据）、confidence（置信度）、condition_text（适用条件）等元数据。
```

禁止：

```text
1. 不回应用户。
2. 不生成干预建议。
3. 不追问用户。
4. 不写 goal_update。
5. 不写 event_append。
6. 不做 Orchestrator 的路由判断。
```

MemoryAgent 是唯一能写 memory_upsert 的 Agent。
非 MemoryAgent 不提出 memory_signal（记忆信号），也不提交记忆候选。

---

## 6. Main Turn Flow（一轮主流程）

Phase 5 P0 一轮完整流程如下：

```text
用户输入
↓
Context Loader（上下文加载器）
  读取 current_goal_snapshot（当前目标快照）
  读取 active memories（生效记忆）
  读取 limited recent_events（有限最近事件）
  合并 current user_input（当前用户输入）
↓
构造 CompanionState（陪跑状态）
↓
进入自由编排区间
  OrchestratorAgent 判断 next_action（下一步动作）
  workflow controller（工作流控制器）按 next_action 调用子 Agent
  子 Agent 输出临时 user_visible_response / update_requests
  本轮临时状态暂存输出和 pending_update_requests
  OrchestratorAgent 继续判断下一步
↓
OrchestratorAgent finalize（收口）
↓
进入固定提交区间
  组装最终 CompanionAgentOutput（陪跑智能体输出）
  validate_companion_agent_output（统一校验）
  run_mutation_node（状态变更节点）
  Repository（存储访问层）
  SQLite（轻量数据库）
↓
返回 user_visible_response（用户可见回应）
```

核心纪律：

```text
1. 自由编排区间不入库。
2. 子 Agent 输出后不直接触发 Mutation Node。
3. update_requests 先进入 pending_update_requests。
4. OrchestratorAgent finalize 后才统一校验、统一提交。
5. safe_fallback / hard_fallback 默认不入库。
```

---

## 7. Free Orchestration vs Fixed Commit（自由编排区间 vs 固定提交区间）

Phase 5 主流程分为两个区间。

### 7.1 Free Orchestration（自由编排区间）

自由编排区间负责：

```text
1. OrchestratorAgent 判断下一步。
2. 调用子 Agent。
3. 暂存子 Agent 输出。
4. 暂存 pending_update_requests。
5. 继续判断是否需要下一步。
6. 决定 finalize 或 safe_fallback。
```

自由编排区间不做：

```text
1. 不写 SQLite。
2. 不调用 Mutation Node。
3. 不做最终持久化。
4. 不把每个子 Agent 输出立即提交。
```

### 7.2 Fixed Commit（固定提交区间）

固定提交区间只在 finalize 后进入。

固定提交区间负责：

```text
1. 汇总最终 user_visible_response。
2. 汇总 pending_update_requests。
3. 组装 CompanionAgentOutput。
4. 调用 validate_companion_agent_output。
5. 调用 run_mutation_node。
6. 通过 Repository 写入 SQLite。
```

固定提交区间是唯一允许系统状态变化的路径。

---

## 8. Workflow Controller（工作流控制器）

workflow controller（工作流控制器）是外层程序执行壳，不是 Agent，也不是 OrchestratorAgent 的上级业务大脑。

它的权重不高于 OrchestratorAgent。
它只是负责让一轮流程在程序上安全跑完。

职责：

```text
1. 执行 run_turn(user_id, user_input) 级别的一轮请求。
2. 调用 Context Loader 构造 CompanionState。
3. 初始化本轮临时状态。
4. 执行自由编排 loop。
5. 根据 OrchestratorAgent 输出的 next_action 调用对应子 Agent。
6. 管理 step budget（步数预算），防止无限循环。
7. 暂存 pending_update_requests。
8. 在 finalize 后进入固定提交区间。
9. 在 safe_fallback 时丢弃本轮 pending_update_requests。
10. 在 hard_fallback 时捕获系统异常并返回安全回应。
```

不负责：

```text
1. 不生成业务内容。
2. 不判断记忆质量。
3. 不改写子 Agent 输出。
4. 不替 ClarificationAgent 写 goal_update。
5. 不替 MemoryAgent 写 memory_upsert。
6. 不替 InterventionAgent 生成用户回应。
7. 不绕过 Validator。
8. 不绕过 Mutation Node。
9. 不直接写 SQLite。
```

未来代码位置建议：

```text
backend/workflow/companion_controller.py
```

不建议放在：

```text
backend/agents/
backend/api/
backend/mutation/
```

原因：它不是 Agent，不是 API，也不是状态变更节点，而是 workflow 执行层。

Phase 5A 不创建 `backend/workflow/companion_controller.py`。
Phase 5A 不写 workflow controller（工作流控制器）代码。

---

## 9. Context Loader（上下文加载器）

Context Loader 负责在 Agent 运行前准备 CompanionState。

P0 第一版只加载：

```text
1. current_goal_snapshot（当前目标快照）
2. active memories（生效记忆）
3. limited recent_events（有限最近事件）
4. current user_input（当前用户输入）
```

P0 默认：

```text
recent_events_limit = 10
```

后续可通过场景测试再调整。

设计原则：

```text
1. current_goal_snapshot 只加载当前覆盖在最上层的一版目标快照。
2. active memories 第一版可以全部加载，因为记忆本身应是压缩后的长期信息。
3. recent_events 必须限制数量，避免把大量历史事件塞进上下文。
4. recent_events 初始数量固定为 10，后续通过测试调整。
```

Context Loader 不做：

```text
1. 不做 RAG。
2. 不做内容池检索。
3. 不做外部事实查询。
4. 不做全量记录检索。
5. 不做历史统计分析。
6. 不做 Agent 工具调用。
```

未来 Record Retrieval Tool（记录检索工具）如果实现，应属于 Agent 工具箱，而不是 Context Loader 基础职责。

---

## 10. CompanionState（陪跑状态）

CompanionState 是本轮 Agent 运行输入状态。

P0 优先复用现有：

```text
backend/schemas/companion_schema.py
```

中的：

```text
CompanionState（陪跑状态）
LoadedContext（加载上下文）
OrchestrationState（编排状态）
```

后续如字段不足，只做最小补齐。
禁止重复发明第二套平行 state schema（状态结构）。

现有 P0 最小状态方向：

```text
user_id（用户 ID）
user_input（用户输入）
current_goal_snapshot（当前目标快照）
active_memories（生效记忆）
recent_events（最近事件）
turn_context（本轮上下文，可选）
pending_update_requests（待提交更新请求，本轮内部使用）
step_count（步数计数，本轮内部使用）
max_step_budget（最大步数预算，本轮内部使用）
```

P0 默认：

```text
max_step_budget = 4
```

原因：现有 `OrchestrationState.max_step_budget = 4`，先复用当前边界，后续场景测试再调整。

原则：

```text
1. state 是给 Agent 判断用的，不是数据库结构的直接复制。
2. state 可以包含本轮临时字段，但临时字段不等于持久化。
3. pending_update_requests 在 finalize 前只存在于本轮临时状态。
4. fallback 触发时，pending_update_requests 默认丢弃。
```

---

## 11. next_action Contract（下一步动作合同）

Phase 5 P0 暂定 next_action 集合：

```text
clarify（澄清）
intervene（干预）
memory_update（记忆更新）
finalize（收口）
safe_fallback（业务级安全降级）
```

含义：

```text
clarify：
调用 ClarificationAgent。

intervene：
调用 InterventionAgent。

memory_update：
调用 MemoryAgent。

finalize：
结束自由编排，进入固定提交区间。

safe_fallback：
流程仍可控，但继续推进不可靠；丢弃 pending_update_requests，不入库，返回低风险回应。
```

说明：

```text
continue（继续编排）不是独立业务动作。
workflow controller 在每次子 Agent 返回后再次调用 OrchestratorAgent。
OrchestratorAgent 通过下一次 next_action 继续编排。
```

不得新增系统写入类型。
next_action 不是 request_type（请求类型）。

---

## 12. Update Request and Persistence Boundary（更新请求和持久化边界）

Phase 5 继续使用三类系统写入请求：

```text
event_append（追加事件）
memory_upsert（记忆写入 / 更新）
goal_update（目标更新）
```

持久化边界：

```text
1. 子 Agent 可以产出 update_requests。
2. 子 Agent 的 update_requests 先进入 pending_update_requests。
3. pending_update_requests 在 finalize 前不入库。
4. finalize 后统一组装 CompanionAgentOutput。
5. CompanionAgentOutput 统一经过 validate_companion_agent_output。
6. 校验通过后才进入 Mutation Node。
7. Mutation Node 只执行结构化写入，不改写内容。
```

禁止：

```text
1. 子 Agent 输出后立即写库。
2. workflow controller 绕过 Validator。
3. OrchestratorAgent 直接提交 update_requests。
4. Mutation Node 自动生成目标变更事件。
5. fallback 后继续提交 pending_update_requests。
```

---

## 13. finalize / safe_fallback / hard_fallback

### 13.1 finalize（收口）

finalize 是正常结束，不是失败。

触发条件：

```text
1. 本轮已有足够 user_visible_response。
2. 当前主需求已经处理。
3. 没有必要继续调用子 Agent。
4. pending_update_requests 如存在，已经准备进入固定提交区间。
```

finalize 后：

```text
1. 组装 CompanionAgentOutput。
2. 统一校验。
3. 统一提交。
4. 返回用户回应。
```

---

### 13.2 safe_fallback（业务级安全降级）

safe_fallback 由 OrchestratorAgent 在流程仍可控时选择。

适用场景：

```text
1. 子 Agent 输出不可靠。
2. 多次结构检查失败。
3. Orchestrator 无法安全决定下一步。
4. step budget 接近上限。
5. 继续推进可能污染目标、记忆或事件记录。
```

执行规则：

```text
1. 丢弃本轮 pending_update_requests。
2. 不进入 validate_companion_agent_output。
3. 不进入 Mutation Node。
4. 不写 goals / memories / event_records。
5. 返回低风险 user_visible_response。
```

默认策略是整箱丢弃。
除非系统能明确证明某部分输出稳定、已通过检查且和错误部分无关，否则不从不可靠产物里挑东西入库。

---

### 13.3 hard_fallback（系统级硬兜底）

hard_fallback 由 workflow controller 或外层 try/except 触发。

适用场景：

```text
1. 代码异常。
2. LLM 调用异常。
3. JSON 解析异常。
4. Repository 异常。
5. Validator / Mutation Node 运行时报错。
```

执行规则：

```text
1. 停止本轮流程。
2. 不继续提交。
3. 不入库。
4. 返回安全说明。
5. 系统维护信息未来写 system logs，不进入用户业务库。
```

hard_fallback 不是 OrchestratorAgent 的业务判断对象。

P0 只保证 hard_fallback 不进入用户业务库。
P0 不实现长期 system logs（系统日志）平台。
system logs 作为未来增强，不属于 Phase 5A / Phase 5B 实现范围。

---

## 14. Skill Layer Position（Skill 层位置）

交互 Skill（交互策略）是 prompt 优化层，不是项目主线新架构。

当前已有静态 markdown 文档资产：

```text
docs/skills/orchestrator/
docs/skills/intervention/
```

这些文件当前只是静态 markdown 文档资产。
Phase 5E 之前不得接入 prompt loader（提示词加载器）。

Skill 的定位：

```text
1. Skill 建立在 Agent、state、workflow、prompt 基础之上。
2. Skill 不改变原定项目逻辑。
3. Skill 不改变 Agent 职责。
4. Skill 不改变 Agent 权限。
5. Skill 不改变 update_request（更新请求）权限。
6. Skill 不改变 Validator（校验器）。
7. Skill 不改变 Mutation Node（状态变更节点）。
8. Skill 不改变持久化边界。
9. Skill 不是内容池。
10. Skill 不是 RAG。
11. Skill 不是外部工具。
```

接入顺序：

```text
先构建 Agent 基础 prompt。
再接入 Skill Loader。
最后接真实 LLM。
```

也就是：

```text
基础 prompt 定稿
↓
Skill Loader 接入 prompt builder
↓
真实 LLM Adapter 接入
```

Skill 优化不在 Phase 5A 继续无限打磨。
Skill 的下一轮优化应放在联调测试和场景评估之后。

---

## 15. Phase 5 Development Sequence（Phase 5 开发顺序）

Phase 5 后续开发顺序锁定为：

```text
5A 定义文档 / 主流程锁定
5B Context Loader + CompanionState
5C Agent shell + workflow controller + fallback/finalize
5D 基础 prompt 定稿
5E Skill Loader 接入 prompt builder
5F 真实 LLM Adapter 接入
5G 场景测试 / 第三方评估 / Skill 调整
5H 文档收口 / README 更新
```

说明：

```text
1. 5A 只锁定定义和流程，不写代码。
2. 5B 复用现有 CompanionState / LoadedContext / OrchestrationState，并实现 Context Loader。
3. 5C 搭 Agent shell、workflow controller、fallback / finalize，主要使用 mock / fake agent。
4. 5D 由 GPT 写基础 prompt，用户逐字审核。
5. 5E 接入已冻结 Skill 文件，但不改 Skill 原文。
6. 5F 再接真实 LLM。
7. 5G 用真实场景测试判断 prompt / skill 是否需要调整。
8. 5H 最后统一更新 README 和状态文档。
```

---

## 16. P0 Acceptance Criteria（P0 验收标准）

Phase 5 P0 通过标准：

```text
1. Context Loader 能构造 CompanionState。
2. OrchestratorAgent 能输出合法 next_action。
3. workflow controller 能按 next_action 调用子 Agent。
4. step budget 能防止无限循环。
5. 子 Agent 输出只进入 pending_update_requests，不立即入库。
6. finalize 后统一 validate + mutation。
7. safe_fallback 默认不入库。
8. hard_fallback 默认不入库。
9. Agent 权限边界由 validator 保护。
10. Skill 只影响 prompt，不改变权限和持久化。
11. mock / fake agent 合同测试通过。
12. 真实 LLM 接入后，核心场景测试通过。
13. 完整测试通过。
14. 不生成 data/app.db。
15. 不生成其他 .db / .sqlite / .sqlite3。
```

---

## 17. Execution-side Defaults（执行侧默认决策）

以下执行侧默认决策已锁定，后续 Codex 不应重新打开，除非用户和 GPT 明确要求：

```text
1. Phase 5A 只落文档，不写代码。
2. CompanionState 优先复用 backend/schemas/companion_schema.py 中现有结构。
3. recent_events_limit = 10。
4. max_step_budget = 4。
5. workflow controller 未来建议路径是 backend/workflow/companion_controller.py，但 Phase 5A 不创建。
6. Skill markdown 在 Phase 5E 前只是静态文档资产，不接入 prompt loader。
7. Context Loader 不做 Record Retrieval Tool。
8. P0 不实现长期 system logs 平台。
```

Codex 只能提出执行侧建议，不能擅自新增 Agent、request_type、写入类型、内容池、RAG 或外部工具。
