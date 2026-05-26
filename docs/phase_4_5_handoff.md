# Phase 4.5 Handoff

## 1. Phase 4.5 完成摘要

Phase 4.5 已完成。

阶段目标：

```text
Companion Contract Consolidation & Legacy Cleanup
陪跑系统契约压实 + 旧路线清洗
```

完成结果：

* 新 Companion（陪跑）合同链路已由测试覆盖。
* `/api/skeleton/run` 已改成 Companion smoke endpoint（陪跑冒烟入口）。
* 旧 `task_pack（任务包）` 路线已从业务代码清理。
* 旧 `goal setup（目标建档）` 固定流程已从业务代码清理。
* 旧 JSON 文件库已删除。
* Agent（智能体）写入权限边界已收紧。

当前核心链路：

```text
CompanionAgentOutput（陪跑智能体输出）
→ validate_companion_agent_output（陪跑智能体输出统一校验入口）
→ run_mutation_node（状态变更节点）
→ Repository（存储访问层）
→ SQLite（轻量数据库）
```

---

## 2. 最终架构边界

当前系统侧写入只允许三类：

```text
event_append（追加事件）
memory_upsert（记忆写入 / 更新）
goal_update（目标更新）
```

禁止重新引入：

```text
goal_create（目标创建）
goal_draft_update（目标草稿更新）
task_pack_status_update（任务包状态更新）
review_queue_update（复习队列更新）
pending_planner_signal（待处理规划信号）
```

Mutation Node（状态变更节点）只执行结构化写入请求，不猜字段，不做业务推理，不自动生成目标变化事件。

---

## 3. 已删除旧路线清单

旧 workflow / mock workflow：

```text
backend/graph/__init__.py
backend/graph/state.py
backend/graph/nodes.py
backend/graph/workflow.py
backend/orchestrator/route_policy.py
backend/logs/state_change_log_builder.py
backend/agents/mock_agent.py
```

旧 schema / state：

```text
backend/schemas/task_pack_schema.py
backend/schemas/feedback_schema.py
backend/schemas/state_schema.py
backend/schemas/memory_schema.py
```

旧 goal setup 固定流程：

```text
backend/api/goals_api.py
backend/agents/goal_interpreter.py
backend/schemas/goal_schema.py
backend/schemas/agent_schema.py
tests/test_goals_api.py
tests/test_goal_interpreter.py
```

旧 JSON 文件库和数据：

```text
backend/storage/json_store.py
tests/test_json_store.py
data/cold_start_policy.json
data/demo_policy.json
data/preference_memory.json
data/goal_memory.json
data/learning_state_summary.json
```

---

## 4. 当前保留的新主线模块

```text
backend/schemas/companion_schema.py
backend/validators/output_validator.py
backend/mutation/mutation_node.py
backend/storage/init_db.py
backend/storage/repositories.py
backend/api/skeleton_api.py
backend/api/health_api.py
```

关键测试：

```text
tests/test_companion_schemas.py
tests/test_companion_validator.py
tests/test_companion_mutation_node.py
tests/test_companion_contract_pipeline.py
tests/test_companion_storage.py
tests/test_core_skeleton.py
```

---

## 5. 当前 Agent 写入权限边界

Phase 5 暂定核心 Agent（智能体）：

```text
OrchestratorAgent（编排智能体）
ClarificationAgent（澄清智能体）
InterventionAgent（干预智能体）
MemoryAgent（记忆智能体）
```

不要默认新增 `GoalAgent（目标智能体）`。

权限边界：

```text
OrchestratorAgent：
不提交 update_requests（更新请求），只编排。

ClarificationAgent：
允许 event_append（追加事件）+ goal_update（目标更新）。
不能 memory_upsert（记忆写入 / 更新）。

InterventionAgent：
允许 event_append（追加事件）。
不能 memory_upsert（记忆写入 / 更新）/ goal_update（目标更新）。

MemoryAgent：
只允许 memory_upsert（记忆写入 / 更新）。
不能 event_append（追加事件）/ goal_update（目标更新）。
```

---

## 6. goal_update 当前语义

```text
goal_update = 覆盖当前目标快照
不区分 create / update
首次写入也是 goal_update
每个 user_id 只保留一版 current_goal_snapshot（当前目标快照）
目标变化历史只能由显式 event_append（追加事件）记录
Mutation Node 不自动生成目标变化事件
```

`goal_id（目标 ID）` 是内部行 ID / 可选安全校验字段，不是 Agent 必填字段。

---

## 7. memory_upsert 溯源原则

`memory_upsert（记忆写入 / 更新）` 必须自带溯源元数据：

```text
evidence（证据）
source / source_event_ids（来源 / 来源事件 ID）
confidence（置信度）
condition_text（适用条件文本）
created_at / updated_at（创建 / 更新时间）
```

MemoryAgent（记忆智能体）不额外 `event_append（追加事件）` 记录“我写了一条记忆”。

---

## 8. event_append 边界

`event_append（追加事件）` 记录用户业务事件，不记录系统维护日志。

适合记录：

```text
用户输入
用户可见回应 / 干预
澄清问题
目标变化事件
```

不适合记录：

```text
safe_fallback（业务级安全降级）
hard_fallback（系统级硬兜底）
LLM 报错
validator 报错
repository 报错
```

系统维护类信息后续应走 system logs（系统日志），不是用户业务库。

---

## 9. fallback 边界

```text
safe_fallback（业务级安全降级）：
由 Orchestrator（编排智能体）决定。
默认不入库。
不进 Mutation Node。
只返回安全 user_visible_response（用户可见回应）。

hard_fallback（系统级硬兜底）：
由外层 try/except 或 workflow controller（工作流控制器）触发。
默认不入库。
不进 Mutation Node。
写 system logs（系统日志），不写用户业务库。
```

本阶段未实现 fallback（兜底）和 system logs（系统日志）。

---

## 10. Context Loader 初版边界

```text
加载 active_goal / current_goal_snapshot（当前目标快照）
加载所有 active memories（生效记忆）
加载 limited recent_events（有限最近事件）
默认建议 recent_events_limit = 10，可后续调整
当前不做 RAG（检索增强生成）/ embedding（向量嵌入）/ 向量检索
内容池 RAG 后续属于 InterventionAgent tool，不属于当前 Context Loader
```

---

## 11. 测试结果

Phase 4.5.5 收口测试：

```text
93 passed
```

数据库污染检查：

```text
data/app.db 不存在
未发现其他 .db / .sqlite / .sqlite3 文件
```

---

## 12. 旧关键词扫描结果

旧关键词仍可能出现在：

```text
docs（文档）历史说明
tests（测试）负向断言
```

这是可接受残留。

当前不应出现在：

```text
backend（后端）有效业务逻辑
data（数据目录）旧 JSON 文件
README 当前主线说明
```

Phase 4.5.5 扫描未发现后端业务代码中仍有旧路线有效逻辑残留。

---

## 13. Phase 5 准备事项

建议下一步：

```text
Phase 5A：Orchestrator Shell（编排外壳）
```

建议顺序：

```text
Phase 5A：Orchestrator Shell（编排外壳）
Phase 5B：Deterministic Mock Agents（确定性模拟智能体）
Phase 5C：Context Loader（上下文加载器）
Phase 5D：Finalize / Safe Fallback（收口 / 安全兜底机制）
Phase 5E：Real LLM Agent Boundary Test（真实大模型智能体边界测试）
Phase 5F：State-driven Scenario Tests（状态驱动场景测试）
```

Phase 5 开始前仍需遵守：

* 不新增 request_type（请求类型），除非用户和 GPT 明确拍板。
* 不新增 storage 表（存储表），除非用户和 GPT 明确拍板。
* 不让 Agent（智能体）绕过 Validator（校验器）、Mutation Node（状态变更节点）、Repository（存储访问层）。
