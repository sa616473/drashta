# MVP — Drashta

## Ruthless scope

The MVP has exactly one job: **an agent runs, something happens, you can prove what it did.**

Everything else — multi-cloud, policy engine, risk signals, multi-agent orchestration — comes later. Nail the core loop first. **Six weeks. One engineer.**

---

## The core loop — what the MVP must do

**Flow:** Agent runs → Drashta captures every step → stores it immutably → user pulls a **receipt** that proves what happened.

**Bar for success:** A non-technical person can read a receipt and understand exactly what the AI did.

1. **Agent runs** — any agent, any task.
2. **SDK captures** — every tool call.
3. **Stored + hashed** — S3 Object Lock (immutable).
4. **Receipt generated** — human-readable narrative + hash.
5. **Anyone can verify** — dashboard or PDF.

---

## Four components to build

### 1. SDK — Python package (~1 week)

- Single **`audit()`**-style wrapper that instruments the agent’s tool calls (name, inputs, output **reference**, timestamp, duration).
- Events send **asynchronously** to ingest so the agent is not blocked.
- **Python first**; same pattern for FastAPI agents, LangChain, raw OpenAI, etc.

### 2. Ingest + storage — immutable log (~1.5 weeks)

- HTTPS ingest (e.g. API Gateway + Lambda) → **S3** with **Object Lock**.
- **Hash chain:** each event’s hash includes the previous event’s hash (tamper-evident).
- **DynamoDB** (or equivalent) for fast run lookups.
- **Terraform** module deployable into the customer’s AWS account.

### 3. Receipt engine — proof artifact (~1 week)

- Lambda (or service) by run ID: load steps, render **human-readable timeline**, compute **Merkle root**, emit **signed JSON receipt** + **PDF**.

### 4. Dashboard — human interface (~1.5 weeks)

- Read-only **Next.js / React** UI: list runs, timeline, drill into steps, **Generate receipt**.
- **API key** auth for MVP.

---

## Cut from MVP (build later)

- Multi-cloud (AWS-only for now).
- Multi-agent graph tracing (single agent only for MVP).
- SSO / full RBAC.
- Policy engine and alerting.
- Risk scoring / anomaly detection.
- **JavaScript / TypeScript SDK** (Python only).

---

## Implementation timeline

| Phase | Weeks | Focus |
|--------|--------|--------|
| **Agent emits events** | 1–2 | `audit()` wrapper; capture tool calls + outputs; **async fire-and-forget** queue to ingest; validate on **one real agent**. |
| **Events stored immutably** | 3–4 | S3 + Object Lock; Lambda ingest; hash-chain builder; DynamoDB run index; Terraform module. |
| **Receipt + dashboard live** | 5–6 | Receipt engine + PDF; dashboard UI, timeline, receipt button. |

---

## Week 1–2 is the hardest

The SDK wins or loses the product: **invisible** latency, **no crashes** if ingest is down, **no change** to agent return values. Async queue: fire-and-forget; if ingest is down, **buffer locally and retry**; the agent keeps running.

## Week 3–4 is mostly wiring

Ingest Lambda, S3 Object Lock, and hash chain are known building blocks. The non-negotiable is **correct chaining** — each step’s hash includes the prior hash — so the receipt is **defensible**, not only clever.

## Week 5–6 is the deal-closing demo

The **receipt PDF** is what legal/compliance holds: a **narrative** (step 1 read this record, step 2 matched codes, step 3 approved), hashes, timestamps, and a path to verify against durable storage. **That document is the product.**

---

## The right first customer

Not a bank or hospital in week six. Target a team that **already shipped an agent in a regulated context** and **cannot answer legal’s question** about what it did. Instrument for free, generate the **first receipt**, watch the reaction — **that reaction is the pitch deck.**
