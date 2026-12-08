"""Orchestrator: plans which phase agents act on a message, hands off, and
stops a chain early when a step fails (e.g. nothing verified to add to cart)."""
from __future__ import annotations

from ..connectors import ConnectorDisabled
from ..llm.client import LLMError
from ..llm.offline import is_explicit_command, plan_turn
from ..trust.policy import inr
from ..trust.privacy import redact
from . import prompts
from .base import AGENT_META, AgentResult, BaseAgent, Turn

ALLOWED = {"search", "cart", "checkout", "post_purchase"}

CANNED = {
    "greeting": ("Hi {name}! I'm CartPilot. Tell me what you need in one sentence - e.g. *\"wireless earphones "
                 "under ₹5,000 by Friday\"* - and I'll find verified options, negotiate, and prepare checkout for your "
                 "approval. I can also track orders, handle returns and manage refills."),
    "out_of_scope": "I'm a shopping agent, so I can only help with products, orders, returns and subscriptions.",
    "approval_reminder": ("For your security I can't approve payments from chat. Please review the approval card and "
                          "press **Approve** (with the passcode if asked) - that's the only way a payment can happen."),
    "clarify": "Could you tell me a bit more - what product are you looking for, or which order is this about?",
}


class Orchestrator(BaseAgent):
    name = "orchestrator"

    def plan(self, turn: Turn) -> tuple[list[dict], str | None]:
        recs = turn.session.get("last_recommendations") or []
        if is_explicit_command(turn.user_message, turn.session):
            steps = self._rule_plan(turn)
            if steps and steps[0]["agent"] in ALLOWED:
                for st in steps:
                    st["fast"] = True
                turn.tracer.event("plan", "orchestrator", "Fast path: explicit command",
                                  "Routed by rules (IDs or a clear action) - no LLM planning needed")
                return steps, None
        if turn.use_llm and self.p.llm.available:
            cart = self.p.commerce.cart_view(turn.customer_id)
            focus = self.p.catalog.get(turn.session.get("focus_sku") or "")
            ctx = (f"ACTIVE AGENT: {turn.agent['name']} (skills: {', '.join(turn.agent['skills'])})\n" if turn.agent else "") + (
                   f"RECOMMENDATIONS: " + ("; ".join(f"{i + 1}) {r['sku']} {r['name']} {inr(r['price'])}" for i, r in enumerate(recs)) or "none")
                   + f"\nPRODUCT IN FOCUS: {focus['sku'] + ' ' + focus['name'] if focus else 'none'}"
                   + f"\nCART: {cart['item_count']} item(s), total {inr(cart['total'])}"
                   + f"\nPENDING APPROVAL: {'yes' if turn.session.get('pending_approval') else 'no'}"
                   + f"\nSHOPPER: {turn.customer['name']}")
            try:
                data, r = self.p.llm.json(
                    [{"role": "system", "content": prompts.ORCHESTRATOR}] + self.history(turn, 8)
                    + [{"role": "user", "content": f"{ctx}\n{self.state_text(turn)}\n\nSHOPPER MESSAGE: {turn.llm_message}"}],
                    prompts.ORCHESTRATOR_SCHEMA, "plan", session_id=turn.session_id)
                turn.llm_steps += 1
                turn.tokens += r.prompt_tokens + r.completion_tokens
                turn.tracer.event("llm", "orchestrator", "Planning", tokens=r.prompt_tokens + r.completion_tokens, ms=r.latency_ms)
                steps = []
                for s in (data.get("steps") or [])[:4]:
                    if s.get("agent") not in ALLOWED:
                        continue
                    sku = s.get("sku")
                    if sku and sku != "$top" and not self.p.catalog.get(sku):
                        turn.tracer.event("guardrail", "guardian", "Planner referenced unknown SKU - ignored", sku)
                        sku = None
                    steps.append({"agent": s["agent"], "task": s.get("task", ""), "sku": sku})
                if steps or data.get("reply"):
                    return steps, data.get("reply")
            except LLMError as exc:
                turn.tracer.event("fallback", "orchestrator", "Planner LLM unavailable - rule-based plan", str(exc)[:160])
                turn.fallbacks.append({"agent": "orchestrator", "reason": str(exc)[:160]})
        return self._rule_plan(turn), None

    @staticmethod
    def _rule_plan(turn: Turn) -> list[dict]:
        """Rule-based plan. Step tasks are redacted because specialist agents may forward them to the LLM."""
        steps = plan_turn(turn.user_message, turn.session)
        for st in steps:
            st["task"] = redact(st.get("task") or "")
        return steps

    def run(self, turn: Turn, agents: dict) -> AgentResult:
        steps, reply = self.plan(turn)
        canned = [s for s in steps if s["agent"] == "orchestrator"]
        if canned or not steps:
            key = canned[0]["task"] if canned else "clarify"
            turn.tracer.event("plan", "orchestrator", "No specialist needed", key)
            first = turn.customer["name"].split()[0]
            if turn.agent and key == "greeting" and not reply:
                return AgentResult(f"Hi {first}! I'm **{turn.agent['name']}** - {turn.agent.get('tagline') or ''}. "
                                   "Tell me what you need in one sentence.")
            text = reply or CANNED.get(key, CANNED["clarify"]).format(name=first)
            return AgentResult(text)
        if turn.agent:
            allowed = [s for s in steps if s["agent"] in turn.agent["skills"]]
            dropped = [s for s in steps if s["agent"] not in turn.agent["skills"]]
            if dropped:
                labels = ", ".join(dict.fromkeys(AGENT_META[s["agent"]]["label"] for s in dropped))
                turn.tracer.event("guardrail", "guardian", f"Agent scope: {turn.agent['name']}",
                                  f"Skipped {labels} - not one of this agent's skills.")
            if not allowed:
                what = {"search": "finding products", "cart": "changing the cart", "checkout": "checking out",
                        "post_purchase": "orders, returns and refills"}
                need = ", ".join(dict.fromkeys(what[s["agent"]] for s in dropped))
                return AgentResult(f"I'm **{turn.agent['name']}**, so I can't help with {need}. Switch to "
                                   f"**CartPilot** (agent picker at the top of this chat) and ask again.", ok=False)
            steps = allowed
        turn.tracer.event("plan", "orchestrator", "Plan", " → ".join(AGENT_META[s["agent"]]["label"] for s in steps))
        texts = []
        for i, step in enumerate(steps):
            agent = agents[step["agent"]]
            turn.tracer.event("handoff", "orchestrator", f"Hand-off to {AGENT_META[step['agent']]['label']}", step.get("task"))
            log_len = len(turn.tool_log)
            try:
                result = agent.handle(turn, step)
            except ConnectorDisabled as off:
                done = [self.registry.specs[t["tool"]].title for t in self._writes(turn.tool_log[log_len:])]
                texts.append((f"Done so far: {', '.join(done)}. " if done else "")
                             + f"I couldn't finish this because the **{off.connector['name']}** connector is switched off. "
                             f"Turn it on under **Connectors** and ask me again.")
                turn.tracer.event("plan", "orchestrator", "Chain stopped", f"{off.connector['name']} connector is off.")
                break
            if result.text:
                texts.append(result.text)
            if not result.ok and i < len(steps) - 1:
                turn.tracer.event("plan", "orchestrator", "Chain stopped",
                                  f"{AGENT_META[step['agent']]['label']} did not complete; skipping remaining steps.")
                break
        return AgentResult("\n\n".join(texts))
