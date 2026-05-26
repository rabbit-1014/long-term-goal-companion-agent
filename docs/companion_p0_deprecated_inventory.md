# Companion Deprecated Inventory Cleanup Result

## 1. 当前定位

本文件已从“待清理清单”更新为“清理结果清单”。

项目三当前主线是 Long-term Goal Companion Agent（长期目标陪跑智能体）。旧 `task_pack（任务包）` 路线和旧 `goal setup（目标建档）` 固定流程已经从业务代码中清理。

---

## 2. 已删除的旧 workflow / mock workflow

已删除：

```text
backend/graph/__init__.py
backend/graph/state.py
backend/graph/nodes.py
backend/graph/workflow.py
backend/orchestrator/route_policy.py
backend/logs/state_change_log_builder.py
backend/agents/mock_agent.py
```

这些文件属于旧 `generate_daily_task（生成每日任务）/ daily_feedback（日常反馈）/ mock workflow（模拟工作流）` 路线。

---

## 3. 已删除的旧 schema / state

已删除：

```text
backend/schemas/task_pack_schema.py
backend/schemas/feedback_schema.py
backend/schemas/state_schema.py
backend/schemas/memory_schema.py
```

旧 `LearningTaskPack（学习任务包）`、旧 feedback（反馈）、旧 state（状态）、旧 memory candidate（候选记忆）结构不再作为新主线依据。

---

## 4. 已清理的旧 storage / JSON data

当前核心存储只保留：

```text
goals（目标表）
event_records（事件记录表）
memories（记忆表）
idempotency_records（幂等记录表）
```

已从业务 schema / repository 中清理旧表和旧函数语义，包括：

```text
task_pack_history（任务包历史）
learning_session_records（学习记录）
feedback_records（反馈记录）
review_queue（复习队列）
pending_planner_signal（待处理规划信号）
content_bank（内容池）
```

已删除旧 JSON 数据：

```text
data/cold_start_policy.json
data/demo_policy.json
data/preference_memory.json
data/goal_memory.json
data/learning_state_summary.json
```

已删除旧 JSON 文件库：

```text
backend/storage/json_store.py
```

注意：删除旧 JSON 文件库不等于禁止 JSON 格式。SQL 表中的 JSON text（JSON 文本）字段仍用于结构化载荷存储。

---

## 5. 已清理的旧 validator / request_type

旧 `validate_agent_output（旧输出校验入口）` 已删除。

新主线唯一校验入口是：

```text
validate_companion_agent_output（陪跑智能体输出统一校验入口）
```

旧 request_type（请求类型）不再有效：

```text
goal_create（目标创建）
goal_draft_update（目标草稿更新）
task_pack_status_update（任务包状态更新）
review_queue_update（复习队列更新）
pending_planner_signal（待处理规划信号）
```

当前有效系统写入只有：

```text
event_append（追加事件）
memory_upsert（记忆写入 / 更新）
goal_update（目标更新）
```

---

## 6. 已删除的旧 goal setup 固定流程

已删除：

```text
backend/api/goals_api.py
backend/agents/goal_interpreter.py
backend/schemas/goal_schema.py
backend/schemas/agent_schema.py
tests/test_goals_api.py
tests/test_goal_interpreter.py
```

已解除挂载：

```text
/api/goals
/api/goals/clarify
```

旧 `GoalInterpreter（目标解释模块）`、`goal_draft（目标草稿）`、`goal_create（目标创建）`、`goal_draft_update（目标草稿更新）` 不再作为业务代码路径存在。

---

## 7. 允许残留的位置

旧关键词只允许出现在：

```text
docs（文档）历史说明
tests（测试）负向断言
```

例如测试中可以保留 `goal_create（目标创建）` 或 `task_pack_status_update（任务包状态更新）` 作为负向用例，证明旧 request_type（请求类型）已被拒绝。

旧关键词不允许作为 backend（后端）有效业务逻辑继续存在。

---

## 8. 当前新主线地基

必须保留：

```text
backend/schemas/companion_schema.py
backend/validators/output_validator.py
backend/mutation/mutation_node.py
backend/storage/repositories.py
backend/storage/init_db.py
backend/api/skeleton_api.py
tests/test_companion_contract_pipeline.py
tests/test_companion_validator.py
tests/test_companion_mutation_node.py
tests/test_core_skeleton.py
```

这些文件保护当前 Companion（陪跑）合同链路。
