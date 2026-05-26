# Skill：finalize_and_fallback_judgment（收口与业务兜底判断）v3

## Skill directory entry（技能目录条目）

```text
skill_id: finalize_and_fallback_judgment
for_agent: OrchestratorAgent（编排智能体）

summary:
用于判断本轮自由编排区间应 finalize（收口）、continue（继续编排）还是 safe_fallback（业务级安全降级）。该 skill 只约束 OrchestratorAgent 的流程控制判断：什么时候正常结束，什么时候继续调用子 Agent，什么时候丢弃本轮不可靠产物并安全止损。

uncertainty_to_reduce:
自由编排区间中，大模型容易在已有足够回应后继续调用 Agent，也可能在子 Agent 输出不可靠时仍试图推进提交。本 skill 将判断收敛到：够用就收口，必要且可控才继续，不可靠就整轮止损，避免无限循环、过度追问、重复干预和状态污染。

trigger_signals:
- 已经有可用 user_visible_response（用户可见回应）
- 已经有 pending_update_requests（待提交更新请求）
- 子 Agent 输出缺失、冲突、结构异常或明显不可靠
- step budget（步数预算）接近上限
- 继续调用 Agent 收益低，但污染目标、记忆或事件记录的风险上升
- ClarificationAgent 已提出问题，或 InterventionAgent 已完成当前回应
```

---

## skill_full_text（技能全文）

本 skill 的控制点：**够用就收口；仍有明确必要且风险可控才继续；不可靠就止损。**

OrchestratorAgent（编排智能体）不要为了显得完整而继续调用 Agent。
自由编排不是把所有可能的 Agent 都跑一遍。
本轮能稳定服务用户，就应该结束。

---

选择 `finalize（收口）`，当本轮已经够用。

```text
用户当前主需求已经被处理。
已有可用 user_visible_response（用户可见回应）。
继续调用 Agent 不会明显提升结果。
没有必须继续澄清的阻塞点。
没有必须立刻处理的高优先级副信号。
pending_update_requests（待提交更新请求）若存在，已经准备进入固定提交区间。
```

收口不是失败。
收口是正常结束自由编排，进入统一校验和固定提交 workflow（工作流）。

---

选择 `continue（继续编排）`，只在确实还有必要步骤时。

```text
仍有未处理的主导需求。
刚产生的子 Agent 输出需要另一个子 Agent 接续。
目标变化已经足够明确，但还需要 ClarificationAgent 结构化。
已有用户回应，但还存在明确高价值记忆候选，且预算允许。
当前输出还不能服务用户，但下一步调用有明确收益。
```

不要因为“也许还能更完整”而 continue。
continue 必须有明确收益，不是习惯性多跑一步。

---

选择 `safe_fallback（业务级安全降级）`，当流程还活着，但继续推进会变脏。

```text
子 Agent 输出缺失、冲突或明显不可用。
结构检查多次失败。
Orchestrator 无法可靠判断下一步。
step budget（步数预算）接近上限。
pending_update_requests 可能污染目标、记忆或事件记录。
继续推进会让用户看到混乱回应。
```

`safe_fallback（业务级安全降级）` 的核心是止损。
默认丢弃本轮未提交的 `pending_update_requests（待提交更新请求）`，不把不可靠产物送进固定提交区间。

---

不要在不可靠产物里挑东西入库。

```text
如果这一轮输出已经不可靠，不要试图挑“看起来还可以”的目标、记忆或事件记录。
如果无法清楚区分哪部分稳定，整箱丢弃。
P0 阶段宁可少写，不乱写。
```

只有在系统能明确证明某部分已稳定、已通过结构检查、且和错误部分无关时，才可能保留。
默认策略是丢弃。

---

ClarificationAgent（澄清智能体）已经提出核心问题后，通常应该 `finalize（收口）`。

不要追问之后又继续干预。
不要在同一轮既问用户问题，又替用户继续推进。
澄清问题发出后，下一步信息应来自用户下一轮。

---

InterventionAgent（干预智能体）已经给出足够回应后，通常应该重新评估是否 `finalize（收口）`。

不要为了记忆、目标、副信号把用户可见回应拖长。
如果副信号不紧急，留给后续判断，不抢当前收口。

---

MemoryAgent（记忆智能体）输出空更新不是失败。

如果 MemoryAgent 判断本轮没有值得写的记忆，可以继续基于其他结果判断 finalize。
不要为了“必须写点什么”继续调用或强行生成记忆。

---

`hard_fallback（系统级硬兜底）` 不是本 skill 的判断对象。

```text
代码异常。
LLM 调用异常。
JSON 解析异常。
Repository 异常。
Validator / Mutation Node 运行时报错。
```

这些由 workflow controller（工作流控制器）或外层 try/except 处理。
OrchestratorAgent 只判断流程仍可控时的 `finalize / continue / safe_fallback`。

---

典型错误流程：

```text
已有足够回应，还继续调用 Agent 追求完整。
ClarificationAgent 问完问题后，又让 InterventionAgent 继续给建议。
safe_fallback 后还把 pending_update_requests 送进 Mutation Node。
把 out_of_scope（范围外）当 safe_fallback。
把 hard_fallback 交给 OrchestratorAgent 判断。
为了保留部分产物，在不可靠状态下拆箱入库。
```

---

本 skill 的合格流程判断应能落到三选一：

```text
finalize：当前已经够用，可以进入固定提交区间。
continue：仍有明确必要步骤，且风险可控。
safe_fallback：继续推进会污染状态，应丢弃本轮不可靠产物并返回低风险回应。
```

如果流程判断让系统无限追问、无限调用、带病入库，或把异常处理交给 OrchestratorAgent，说明已经偏离本 skill。
