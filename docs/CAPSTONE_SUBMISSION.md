# Capstone submission guide · IDEA 01 Agentic Ecommerce Platform

## Mapping to the six required artifacts

| # | Artifact | Where it comes from in this repo | What to add yourself |
|---|---|---|---|
| 1 | Requirement Understanding & Business Outcome | README (success-criteria table), this file §3, RESPONSIBLE_AI (constraints) | 1-2 pages in your words: users (shoppers, ops reviewers), problem, assumptions (synthetic data, INR, mock payments), constraints ($30, allowed SKUs) |
| 2 | Solution Architecture & Workflow | docs/ARCHITECTURE.md (component table, 3 Mermaid diagrams, trust model, Azure topology) | Export the diagrams as images for the deck |
| 3 | Working Solution | Deployed App Service URL, `infra/deploy.sh`, demo personas, docs/DEMO_SCRIPT.md | URL, sign-in steps, one representative scenario |
| 4 | Source Code & README | This repository (no secrets; `.env.example` only) | Push to the approved repo; confirm `.env` is not committed |
| 5 | Testing, Responsible AI & Limitations | `reports/EVAL_REPORT.md` (expected vs actual, pass/fail), docs/TESTING.md, docs/RESPONSIBLE_AI.md | Re-run `make eval` in LLM mode and paste the table |
| 6 | Demo Presentation | DEMO_SCRIPT storyline + these docs | Slides: problem → requirements → architecture → demo → results → RAI → limitations → reuse → next steps |

## Rubric coverage

| Criterion (weight) | How CartPilot addresses it |
|---|---|
| Scoping, business value & impact (10%) | Measured effort reduction per purchase (live meter + eval), tracking/replenishment accuracy, reusable agent-ready commerce IP |
| Design & architecture (15%) | Orchestrator + phase agents, MCP tool layer, Trusted Surface, Guardian, mandate chain, Azure topology with managed identity and Key Vault |
| Implementation with GenAI/agentic (45%) | LLM planning (structured output), tool-calling loops, constraint extraction, A2A negotiation, autonomous replenishment, proactive alerts, verifier + grounding |
| Quality & completeness (10%) | 19 automated tests, 51 evaluation cases, failure handling, structured logs, IaC, docs |
| Responsible AI, security & governance (10%) | 17 red-team tests, PII redaction, least privilege, signed mandates, HITL queue, hash-chained audit, strict CSP |
| Demo & storytelling (10%) | 10-minute script, live agent trace, effort meter, ops console with time-warp |

## Suggested plan to 21 December

| Dates | Goal |
|---|---|
| 8-9 Dec | Run locally (offline), read the code, then set up Azure AI Services + gpt-5.4-mini and run `make eval` in LLM mode |
| 10-12 Dec | Tune prompts on failing cases; personalise (add your own scenario or persona); write artifact 1 |
| 13-15 Dec | `infra/deploy.sh` on **F1**; verify `/healthz`, managed identity and Key Vault references; capture screenshots |
| 16-18 Dec | Scale to **B1** for rehearsals; record a backup demo video; build the deck (artifact 6) |
| 19-20 Dec | Final LLM-mode evaluation; freeze; submit the package |
| After demo | `./infra/teardown.sh` to stop all spend |

## Budget check ($30 cloud + $5 API)

| Item | Estimate |
|---|---|
| App Service F1 (dev) | $0 |
| App Service B1 for ~5 days of rehearsal/demo | ≈ $2-3 |
| gpt-5.4-mini: development + 3 full eval runs + demos (~1-2M tokens) | ≈ $2-5 |
| Key Vault, Log Analytics (1 GB/day cap), App Insights | < $1 |
| **Total** | **≈ $5-10**, leaving headroom |

Check cost daily in the lab portal (Cost Management). The app's top bar and `/admin` show LLM tokens and $ live.

## Pre-submission checklist

- [ ] `make test` green; `make eval` (LLM mode) report saved in `reports/`
- [ ] Deployed URL works; `/healthz` shows `Azure OpenAI · gpt-5.4-mini`
- [ ] No secrets in the repository or screenshots (the lab password is not in any file)
- [ ] Screenshots: trace with tool calls, approval card, negotiation, injection neutralised, ops console ledger ✓
- [ ] Limitations stated honestly (see RESPONSIBLE_AI.md)
- [ ] Resources torn down after evaluation
