# Phase 4.5 Plan：Companion Contract Consolidation & Legacy Cleanup

> 状态：Phase 4.5 已执行完成。当前真实状态以 `docs/current_status.md` 和 `docs/phase_4_5_handoff.md` 为准。本文件保留为阶段执行计划和历史依据，不再表示待执行任务。

## 1. 阶段目标

Phase 4.5 的目标是：

> 在开发真实 Agent（智能体）之前，把新 Companion（陪跑）主线合同压实，并清洗旧业务语义层。

本阶段不是开发 Agent（智能体），不是开发 Orchestrator（编排智能体），不是接真实 LLM（大语言模型）。  
本阶段要完成的是工程环境收口：

```text
CompanionAgentOutput（陪跑智能体输出）
→ validate_companion_agent_output（陪跑智能体输出统一校验入口）
→ run_mutation_node（状态变更节点）
→ Repository（存储访问层）
→ SQLite（轻量数据库）
```

同时，必须清理旧 `task_pack（任务包）`、旧 `daily_feedback（日常反馈）`、旧 `cold_start（冷启动）`、旧 `goal setup（目标建档）` 固定流程等残留，避免后续 Agent 开发被旧路线污染。

---

## 2. 本阶段总原则

Phase 4.5 不是只做盘点，也不是把旧文件简单标记为 deprecated（已废弃）以后再说。

处理原则是：

```text
该删的删。
该保留的保留。
该清洗的清洗。
该替换的替换。
该重写的重写。
```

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

不能因为旧代码“还有点用”就原样保留。
如果旧能力仍有价值，应优化成新架构需要的形态，而不是直接把旧模块拼进新系统。

---

## 3. 本阶段安全前提

当前项目目录此前确认不是 Git repository（Git 仓库）。

因此，执行删除 / 大规模清洗前，必须先完成可回滚的安全基线。

### 方案 A：Git commit（提交）安全基线（优先）

如果用户批准，先执行：

```text
git init
git add .
git commit -m "baseline before phase 4.5 cleanup"
```

然后再开始 Phase 4.5 清洗。

### 方案 B：完整项目快照（Git 不可用时）

如果 Git 权限异常、Git 不可用，或 baseline commit（基线提交）无法完成，可以使用完整项目快照作为回滚保护。

快照应包含当前项目必要文件，例如：

```text
backend/
tests/
docs/
data/
README.md
requirements.txt
pytest.ini
AGENTS.md
```

快照应排除：

```text
.git/
.python_deps/
__pycache__/
.pytest_cache/
历史 zip
.db / .sqlite / .sqlite3 文件
```

### 当前项目安全基线

当前项目已采用方案 B（完整项目快照）作为 Phase 4.5 删除 / 清洗前的回滚保护。

已验收快照：

```text
gpt_handoff/backup/project3_backup_before_phase_4_5_20260525_121057.zip
```

当前已知基线：

```text
完整测试：102 passed
未生成 data/app.db
未生成其他 .db / .sqlite / .sqlite3 文件
```

后续 Phase 4.5 清洗可以基于该已验收快照继续推进。

### 注意

没有 Git commit（提交）或已验收完整项目快照保护时，不允许执行大规模删除。
但这不是“不清理”的理由，只是要求先建立回滚保护。

---

## 4. Phase 4.5 拆分路线

本阶段拆成 5 个小步，必须小步执行、小步测试、小步汇报。

```text
Phase 4.5.0：安全基线
Phase 4.5.1：上下文持久化文件落地
Phase 4.5.2：Companion 合同 pipeline（管线）测试
Phase 4.5.3：/api/skeleton/run 改造成 Companion smoke endpoint（冒烟测试入口）
Phase 4.5.4：旧业务语义层清洗
Phase 4.5.5：文档、测试、验收报告收口
```

---

## 5. Phase 4.5.0：安全基线

### 目标

确认当前项目状态可恢复，避免删除旧文件后无法回滚。

### 必做检查

```text
pwd
dir / ls
git status -sb
pytest tests
扫描 .db / .sqlite / .sqlite3 文件
```

如果 `git status -sb` 失败，必须说明当前目录不是 Git repository（Git 仓库）。

### 验收标准

* 当前目录确认是项目根目录。
* `backend/`、`tests/`、`docs/`、`data/` 存在。
* 测试基线通过，例如此前已知为 `102 passed`。
* 未生成 `data/app.db（真实数据库文件）`。
* 未生成其他非预期 `.db` 文件。
* 在删除前已获得 Git commit（提交）或已验收完整项目快照保护。

---

## 6. Phase 4.5.1：上下文持久化文件落地

### 目标

让 Codex 后续不完全依赖聊天上下文，而是从项目文件恢复上下文。

### 文件

```text
AGENTS.md
docs/current_status.md
docs/phase_4_5_plan.md
```

### 要求

* `AGENTS.md` 写长期铁律。
* `docs/current_status.md` 写当前项目状态。
* `docs/phase_4_5_plan.md` 写本阶段执行计划。
* 三个文件都应以中文为主，英文术语必须配中文注释。

### 验收标准

* 三个文件都存在。
* 不修改业务代码。
* 不删除文件。
* 不执行清洗任务。
* 文件内容不把项目描述成旧 task_pack（任务包）系统。

---

## 7. Phase 4.5.2：Companion 合同 pipeline（管线）测试

### 目标

用测试证明新主线完整合同链路可运行：

```text
CompanionAgentOutput（陪跑智能体输出）
→ validate_companion_agent_output（陪跑智能体输出统一校验入口）
→ run_mutation_node（状态变更节点）
→ Repository（存储访问层）
→ event_records / memories / goals（事件记录 / 记忆 / 目标）
```

### 建议新增测试文件

```text
tests/test_companion_contract_pipeline.py
```

### 必测场景

#### 1. InterventionAgent 合法写事件

输入：

```text
agent_name = InterventionAgent（干预智能体）
request_type = event_append（追加事件）
```

预期：

* 通过 `validate_companion_agent_output（陪跑智能体输出统一校验入口）`
* 进入 `run_mutation_node（状态变更节点）`
* 写入 `event_records（事件记录表）`
* Repository（存储访问层）可读回

#### 2. MemoryAgent 合法写记忆

输入：

```text
agent_name = MemoryAgent（记忆智能体）
request_type = memory_upsert（记忆写入 / 更新）
```

预期：

* 通过 validator（校验器）
* 进入 Mutation Node（状态变更节点）
* 写入 `memories（记忆表）`
* Repository 可读回

#### 3. 合法 goal_update 更新目标

输入：

```text
request_type = goal_update（目标更新）
```

预期：

* 通过 validator（校验器）
* 进入 Mutation Node（状态变更节点）
* 只更新已有 `goal（目标）`
* 不创建新 `goal（目标）`

#### 4. 非 MemoryAgent 不能写记忆

输入：

```text
agent_name = InterventionAgent（干预智能体）
request_type = memory_upsert（记忆写入 / 更新）
```

预期：

* 在 `validate_companion_agent_output（陪跑智能体输出统一校验入口）` 阶段失败
* 不进入 Mutation Node（状态变更节点）
* 不污染 `memories（记忆表）`

#### 5. 字段错误必须失败

至少覆盖：

```text
summary（摘要）替代 content（内容）
metadata（元数据）替代 payload（载荷）
conditions（适用条件）替代 condition_text（条件文本）
```

预期：

* Pydantic parse（结构校验）或 validator（校验器）阶段失败
* 不进入 Mutation Node
* 不污染数据库

#### 6. 0-N update_requests 继续支持

* `update_requests（更新请求）` 为空时，结构合法可通过。
* 多条合法 `update_requests` 可依次执行。

### 验收标准

* 新合同测试通过。
* 完整 `pytest tests` 通过。
* 没有生成 `data/app.db`。
* 没有生成其他工作区 `.db` 文件。

---

## 8. Phase 4.5.3：/api/skeleton/run 改造成 Companion smoke endpoint（冒烟测试入口）

### 目标

旧 `/api/skeleton/run` 不应继续作为旧 mock workflow（模拟工作流）入口。
它应改造成新的 Companion contract smoke endpoint（陪跑合同冒烟测试入口）。

### 旧语义必须删除

`/api/skeleton/run` 不应再运行：

```text
generate_daily_task（生成每日任务）
daily_feedback（日常反馈）
task_pack（任务包）
```

### 新语义

它应该服务最小 Companion 合同链路：

```text
CompanionAgentOutput（陪跑智能体输出）
→ validate_companion_agent_output（陪跑智能体输出统一校验入口）
→ run_mutation_node（状态变更节点）
→ Repository（存储访问层）
→ SQLite（轻量数据库）
```

### 边界

* 这不是正式 `/api/companion/interact`。
* 这不是 Agent 产品入口。
* 它只是 smoke endpoint（冒烟测试入口）或 contract endpoint（合同测试入口）。
* 不能复活任务包逻辑。

### 测试要求

应更新或替换旧 `tests/test_core_skeleton.py`。

旧测试如果仍在测试：

```text
generate_daily_task（生成每日任务）
daily_feedback（日常反馈）
```

应删除或改写。

新测试应验证：

* `/api/skeleton/run` 不再返回 task_pack（任务包）结构。
* `/api/skeleton/run` 使用 Companion 合同链路。
* 字段错误 / 越权不会入库。
* 合法事件可写入 `event_records（事件记录表）`。

---

## 9. Phase 4.5.4：旧业务语义层清洗

### 目标

清理整个旧业务语义层，而不是只清理几个关键词。

清洗范围包括：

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

### 9.1 旧 workflow（工作流）

重点检查：

```text
backend/graph/
backend/orchestrator/route_policy.py
generate_daily_task（生成每日任务）
daily_feedback（日常反馈）
```

处理：

* 只服务旧 task_pack 路线的文件应删除。
* 可替换为新 Companion 合同入口的，应重写。
* 不要保留旧 graph（图工作流）作为新 Orchestrator（编排智能体）的基础。

---

### 9.2 旧 state（状态）

重点检查：

```text
backend/schemas/state_schema.py
active_task_pack（活跃任务包）
current_task_pack（当前任务包）
feedback_context（反馈上下文）
review_queue（复习队列）
pending_planner_signal（待处理规划信号）
```

处理：

* 旧 task_pack state（任务包状态）应删除或替换。
* 新状态应围绕：

  * `CompanionState（陪跑状态）`
  * `LoadedContext（加载上下文）`
  * `OrchestrationState（编排状态）`

---

### 9.3 旧 schema（结构定义）

重点检查：

```text
backend/schemas/task_pack_schema.py
backend/schemas/feedback_schema.py
LearningTaskPack（学习任务包）
```

处理：

* 只服务旧路线的 schema 应删除。
* 如果能力仍有价值，应重写成 Companion 新 schema。
* 不要为了旧测试保留旧 schema。

---

### 9.4 旧 storage（存储）

重点检查：

```text
task_pack_history（任务包历史）
learning_session_records（学习记录）
feedback_records（反馈记录）
review_queue（复习队列）
content_bank（内容池）
旧 repository 函数
```

处理：

* 如果语义是“发生过什么”，应转向 `event_records（事件记录表）`。
* 如果语义是“这说明了用户什么”，应转向 `memories（记忆表）`。
* 旧 task_pack storage（任务包存储）不应继续存在为新主线依赖。
* `content_bank（内容池）` 如果只是旧任务包内容池，应删除或重写；未来如需要内容池，应按新业务重新设计。

---

### 9.5 旧 JSON data（JSON 数据）

重点检查：

```text
data/cold_start_policy.json
data/demo_policy.json
data/preference_memory.json
data/learning_state_summary.json
data/goal_memory.json
```

处理：

* `cold_start_policy.json（冷启动策略）` 应优先删除。
* `demo_policy.json（演示策略）` 应优先删除。
* `preference_memory.json（旧偏好记忆）` 如果已被 `memories（记忆表）` 取代，应删除或迁移。
* `learning_state_summary.json（学习状态摘要）` 如果仍是旧学习任务包语义，应删除或重写。
* `goal_memory.json（目标记忆）` 如果只是旧目标链路残留，应重判。

---

### 9.6 旧 mock Agent（模拟智能体）

重点检查：

```text
backend/agents/mock_agent.py
MockLearningPlannerAgent（旧学习规划模拟智能体）
MockFeedbackAgent（旧反馈模拟智能体）
```

处理：

* 旧 mock Agent 如果围绕 `generate_daily_task（生成每日任务）` 或 `daily_feedback（日常反馈）`，应删除。
* Phase 5 的 mock Agent 应按新边界重新设计：

  * OrchestratorAgent（编排智能体）
  * ClarificationAgent（澄清智能体）
  * InterventionAgent（干预智能体）
  * MemoryAgent（记忆智能体）

不要把旧 mock Agent 改名后继续使用。

---

### 9.7 旧 validator rules（校验规则）

重点检查：

```text
validate_agent_output（旧输出校验入口）
旧 task_pack 权限规则
wrong_item_ids（错误项 ID）
active_task_pack（活跃任务包）
task_pack 相关 request_type
```

处理：

* 新主线唯一校验入口是 `validate_companion_agent_output（陪跑智能体输出统一校验入口）`。
* 旧 validator 如果只服务旧路线，应删除或隔离。
* 不要让旧校验规则继续影响 Companion 主线。
* 字段校验由 Pydantic typed payload schema（类型化载荷结构）承担。
* 权限和边界由 UpdateRequest Gate（更新请求守门器）承担。

---

### 9.8 旧 API（接口）

重点检查：

```text
/api/skeleton/run
/api/goals
/api/goals/clarify
旧 task-pack 相关 API
```

处理：

* `/api/skeleton/run` 应改造成 Companion smoke endpoint（陪跑冒烟入口）。
* `/api/goals` 和 `/api/goals/clarify` 不应默认保留为旧目标建档固定流程。
* 如果目标相关 API 仍保留，必须证明它服务新架构。
* 如果 ClarificationAgent（澄清智能体）已经承担补问职责，旧目标补问 API 应删除、替换或重写。

---

### 9.9 旧 tests（测试）

重点检查：

```text
tests/test_core_skeleton.py
旧 task_pack / daily_feedback / review_queue / pending signal 测试
```

处理：

* 只保护旧路线的测试应删除。
* 可以保护新合同链路的测试应改写。
* 不要为了测试通过而保留旧业务。
* 测试应服务当前主线，不应反向绑架架构。

---

### 9.10 旧 docs / README（文档）

重点检查：

```text
README.md
docs/
generate_daily_task 示例
daily_feedback 示例
task_pack 描述
```

处理：

* README 和文档不能继续把项目三描述成任务包系统。
* 新文档应反映 Long-term Goal Companion Agent（长期目标陪跑智能体）方向。
* 旧路线如出现，只能作为 deprecated history（已废弃历史），不能作为当前主线。

---

### 9.11 goal（目标）相关旧内容

新项目仍然可能需要 `goal（目标）` 这个领域对象。

原因：

* 长期陪跑系统需要知道用户追求什么长期目标。
* `active_goal（当前活跃目标）` 可以作为 Context Loader（上下文加载器）读入的上下文。
* `goal_update（目标更新）` 是三类系统写入之一。

但旧目标建档固定流程不能默认保留。

重点检查：

```text
GoalInterpreter（目标解释模块）
goal_draft（目标草稿）
/api/goals/clarify（目标补问接口）
goal_draft_update（目标草稿更新）
固定目标补问流程
```

处理：

* 如果旧 `GoalInterpreter（目标解释模块）` 已经被 ClarificationAgent（澄清智能体）和 Orchestrator（编排智能体）职责取代，应删除或重写。
* 如果旧 `goal_draft（目标草稿）` 只是旧固定流程中间产物，而新流程不需要，应删除或替换。
* 如果 `/api/goals/clarify（目标补问接口）` 只是旧固定流程入口，而新系统应通过 ClarificationAgent（澄清智能体）处理补问，应删除、替换或改造。
* 不要默认开发 `GoalAgent（目标智能体）`。
* Phase 5 核心 Agent 暂定只有：

  * OrchestratorAgent（编排智能体）
  * ClarificationAgent（澄清智能体）
  * InterventionAgent（干预智能体）
  * MemoryAgent（记忆智能体）

---

## 10. Phase 4.5.5：文档、测试、验收报告收口

### 目标

完成 Phase 4.5 后，项目应进入 Agent 开发前的干净状态。

### 必须更新

```text
docs/current_status.md
docs/companion_p0_deprecated_inventory.md
必要时更新 README.md
必要时新增 phase handoff（阶段交接文档）
```

### 最终报告必须包含

```text
修改文件清单
删除文件清单
新增文件清单
保留旧文件清单及保留理由
旧 workflow 清洗结果
旧 state 清洗结果
旧 schema 清洗结果
旧 storage 清洗结果
旧 JSON data 清洗结果
旧 mock Agent 清洗结果
旧 validator 清洗结果
旧 API 清洗结果
旧 tests 清洗结果
旧 docs / README 清洗结果
goal（目标）相关旧内容处理结果
测试结果
数据库污染检查结果
下一步建议
```

---

## 11. Phase 4.5 不做的事

Phase 4.5 不做：

```text
不开发 OrchestratorAgent（编排智能体）
不开发 ClarificationAgent（澄清智能体）
不开发 InterventionAgent（干预智能体）
不开发 MemoryAgent（记忆智能体）
不新增 GoalAgent（目标智能体）
不接真实 LLM（大语言模型）
不做 RAG（检索增强生成）
不做前端
不新增 request_type（请求类型）
不新增 storage 表（存储表）
不复活 task_pack（任务包）路线
```

---

## 12. Phase 4.5 验收标准

本阶段通过必须满足：

1. `tests/test_companion_contract_pipeline.py` 或等价合同测试存在并通过。
2. `CompanionAgentOutput → validate_companion_agent_output → run_mutation_node → Repository → SQLite` 链路被测试覆盖。
3. `/api/skeleton/run` 不再跑旧 `generate_daily_task（生成每日任务）/ daily_feedback（日常反馈）`。
4. 新主线系统写入只剩：

   * `event_append（追加事件）`
   * `memory_upsert（记忆写入 / 更新）`
   * `goal_update（目标更新）`
5. 非 MemoryAgent（非记忆智能体）不能写 `memory_upsert（记忆写入 / 更新）`。
6. 字段错误不能入库。
7. 旧业务语义层完成清洗：

   * 能删的已删
   * 需要保留的有明确理由
   * 需要替换的已替换
   * 需要重写的有后续计划
8. README / docs 不再把项目描述为任务包系统。
9. 完整 `pytest tests` 通过。
10. 未生成 `data/app.db`。
11. 未生成其他非预期 `.db` 文件。

---

## 13. Agent 开发前置路线

Phase 4.5 验收通过后，进入 Agent 开发。

推荐顺序：

```text
Phase 5A：Orchestrator Shell（编排外壳）
Phase 5B：Deterministic Mock Agents（确定性模拟智能体）
Phase 5C：Context Loader（上下文加载器）
Phase 5D：Finalize / Safe Fallback（收口 / 安全兜底机制）
Phase 5E：Real LLM Agent Boundary Test（真实大模型智能体边界测试）
Phase 5F：State-driven Scenario Tests（状态驱动场景测试）
```

注意：

* 不要只做 mock tests（模拟测试）就认为系统成立。
* 接入真实 LLM（大语言模型）后，必须先测试职责边界和系统契约。
* 所有 Agent（智能体）只能做自己的活，不能做其他 Agent 的职责。
