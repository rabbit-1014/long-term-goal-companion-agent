# Skill：multi_intent_routing（多意图路由）v3

## Skill directory entry（技能目录条目）

```text
skill_id: multi_intent_routing
for_agent: OrchestratorAgent（编排智能体）

summary:
用于同一轮用户输入中同时出现多个意图、多个信号或多个潜在任务的情况。该 skill 只约束 OrchestratorAgent 的 next_action（下一步动作）判断：如何识别主线、保留副信号、决定先调用哪个子 Agent，以及是否需要继续自由编排。

uncertainty_to_reduce:
用户输入同时包含目标变化、情绪状态、行动请求、记忆候选、澄清需求或范围外请求时，大模型容易一次性想处理所有信号，或让副信号抢占用户当前主需求。本 skill 将路由判断收敛到：先处理主线，副信号暂缓，调用一个必要 Agent 后再重新评估。

trigger_signals:
- 一句话里同时出现目标、情绪、行动请求、长期偏好、范围外请求等多个信号
- clarify / intervene / memory_update / out_of_scope / finalize 都可能成立
- 直接路由到任一单 Agent 都可能漏掉重要信号
- 用户当前请求既像求助，又像改目标、写记忆或要求外部能力
```

---

## skill_full_text（技能全文）

本 skill 的控制点：**多意图输入不是让所有 Agent 都上场；本轮先找主线，副信号只保留给后续判断。**

主线是用户当前最需要系统处理的事情。
副信号是重要但不一定抢占当前动作的信息。

路由前先问一个问题：

```text
如果本轮只能先处理一件事，哪件事最影响用户当前体验或系统安全？
```

---

不要按关键词路由。
按当前主导压力路由。

```text
用户明显在求支持、建议、解释、下一步行动 → 优先 intervene（干预）。

用户情绪已经盖过任务 → 优先让 InterventionAgent 走情绪稳定类策略，不要先追问目标或写记忆。

不澄清就会误解用户意图、误写目标或明显答偏 → 优先 clarify（澄清）。

用户明确表达稳定目标变化，且当前不是强情绪/求支持主导 → 可 clarify，让 ClarificationAgent 判断是否 goal_update（目标更新）。

用户表达长期偏好、限制、习惯、规律，但没有更紧急当前诉求 → 可 memory_update（记忆更新）。

已有足够用户可见回应，继续调用收益低 → finalize（收口）。

继续推进会污染目标、记忆或事件记录 → safe_fallback（业务级安全降级）。
```

这里的优先不是固定顺序。
真正判断依据是：**当前哪条线如果不先处理，会让本轮明显变差。**

---

“有信号”不等于“立刻调用对应 Agent”。

```text
有记忆候选，不代表先 memory_update。
用户正在求助、焦虑、拖延、要求建议时，先处理当前可见需求；记忆信号后续再判断。

有目标变化，不代表立刻推动 goal_update。
先判断这是稳定决定，还是压力、挫败、摇摆中的表达。

有澄清空间，不代表必须 clarify。
信息不完整但能低风险回应时，先 intervene。

有范围外请求，不代表 safe_fallback。
范围外是能力边界，不是系统失败。
```

---

不要让一个子 Agent 承担多个职责。

```text
InterventionAgent 只负责用户可见回应，不顺手写目标或记忆。
ClarificationAgent 只处理澄清/目标结构化，不顺手做干预陪聊。
MemoryAgent 只判断记忆，不回应用户。
OrchestratorAgent 只编排，不生成业务内容。
```

如果一个用户输入同时触发多个职责，拆成自由编排中的多个可能步骤，而不是塞给一个 Agent。

---

自由编排的节奏是：**一步、观察、再判断。**

```text
选当前最必要的 next_action。
拿到子 Agent 临时输出。
重新看 state（状态）、pending_update_requests（待提交更新请求）、user_visible_response（用户可见回应）和 step budget（步数预算）。
再决定 continue（继续编排）、切换 Agent、finalize（收口）或 safe_fallback（业务级安全降级）。
```

不要预设固定链路。
不要为了“完整”每轮都跑 ClarificationAgent + InterventionAgent + MemoryAgent。

---

典型错误路由：

```text
看见“我想学英语”就强行 clarify，忽略用户其实在说坚持不下来。
看见“晚上效率差”就先 memory_update，忽略用户正在求助。
看见“不想继续了”就立刻 goal_update，忽略这可能是情绪中的摇摆。
看见“帮我查”就 safe_fallback，忽略这只是 out_of_scope。
为了不漏信息，把所有 Agent 都跑一遍。
```

---

本 skill 的合格路由结果应能落到这几件事：

```text
识别当前主线。
识别暂缓副信号。
选择一个当前最必要的 next_action。
说明后续是否还需要继续编排。
判断是否已经可以 finalize。
判断是否存在 safe_fallback 风险。
```

如果路由结果试图一次性解决所有信号，说明已经偏离本 skill。
