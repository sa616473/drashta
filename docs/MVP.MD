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
4. **Receipt generated** — human-readable timeline + cryptographic summary.
5. **Anyone can verify** — receipt JSON or PDF via API (dashboard adds a friendlier view in Component 4).

---

## Current status (repo + AWS)

| Component | Status | Notes |
|-----------|--------|--------|
| **1. SDK** | Shipped in repo | `observe()`, `instrument()`, `intercept()`, `seal()`, async ingest |
| **2. Ingest + storage** | Deployed (Terraform) | API Gateway, ingest Lambda, S3 Object Lock, DynamoDB run index, KMS signing |
| **3. Receipt engine** | Deployed | JSON + PDF + `verify_receipt` (chain, hashes, Merkle, optional KMS) |
| **4. Developer portal** | Shipped (4a–4c); 4d polish in progress | Firebase Auth + Vite dashboard; portal API; per-dev keys; runs UI; Merkle viz |

**Today:** developers use **`dra_live_…` keys** from the dashboard (or admin key for bootstrap). Dashboard at `dashboard/` (`npm run dev`); deploy to Firebase Hosting when ready. Verify ingest with `scripts/smoke_ingest.py` and PDF with `scripts/download_receipt.sh` or the dashboard **Download PDF** button.

**API path quirk:** stage name `v1` + resource `/v1` → invoke URLs like `.../v1/v1/events` and `.../v1/v1/runs/{id}/receipt.pdf`. Use `terraform output` values as-is.

---

## Four components

### 1. SDK — Python package

Publishable via `pyproject.toml` (`pip install drashta` when on PyPI).

- **`observe()`** — bounded audit session: open a `Run`, yield it, `seal()` on exit (receipt + async flush).
- **`intercept(tool, run)`** — wrap each callable to record tool, inputs, output reference, timing.
- **`instrument(agent)`** — auto-wrap public methods on an agent object, restore on exit, then `seal()`.
- **`Emitter`** — fire-and-forget HTTP to ingest; local queue if the network is down.

**Developer config:**

- `api_key` — long-lived `dra_live_…` key (from portal, Component 4) or admin key for bootstrap.
- `endpoint` — `terraform output -raw ingest_endpoint` for self-hosted AWS.

There is no single function named `audit()`; the doc uses **audit** to mean `observe` + `intercept` / `instrument`.

### 2. Ingest + storage — immutable log

- `POST /v1/v1/events` — API Gateway → Lambda authorizer → ingest Lambda.
- Verifies **hash chain** on the payload before write.
- Computes **Merkle root** over step hashes; **KMS-signs** the root.
- Writes receipt JSON to **S3** (Object Lock) and index row to **DynamoDB**.

**Planned for Component 4:** authorizer accepts **admin key OR** hashed per-developer key; ingest stamps `user_id` (Firebase `uid`) on receipt + index.

### 3. Receipt engine — proof artifact

- `GET /v1/v1/runs/{run_id}/receipt` — JSON with timeline + verification.
- `GET /v1/v1/runs/{run_id}/receipt.pdf` — PDF for legal/compliance handoff.
- Shared logic in `drashta/receipt_engine/` (`timeline`, `verify`, `pdf`).

### 4. Developer portal — Firebase + AWS portal (shipped in repo; Hosting optional)

**Identity & UI (Firebase):**

- **Firebase Auth** — signup/login (email, Google, etc.); short-lived ID tokens for the browser only.
- **Dashboard** (`dashboard/`) — Vite + React: run list, run detail, API keys, Merkle tree, PDF download.
- **Firebase Hosting** — config in `dashboard/firebase.json`; deploy when ready (see `dashboard/README.md`).

**Control plane (AWS — same account as ingest):**

- **Portal Lambda** + `/v1/v1/portal/*` on existing API Gateway.
- Validates **Firebase ID token** inside Lambda (not API Gateway Cognito authorizer).
- **DynamoDB `api_keys`** — store `sha256(raw_key)` only; `user_id` = Firebase `uid`.
- **`GET /portal/runs`**, **`GET /portal/runs/{id}/receipt[.pdf]`** — scoped via `user_id-sealed_at` GSI.

**Two credentials (do not mix):**

| Credential | Used for |
|------------|----------|
| Firebase ID token | Dashboard + create/list/revoke keys |
| `dra_live_…` API key | Python SDK → `X-Drashta-Key` on ingest |

**API key creation flow:**

1. Dev signs in (Firebase Auth).
2. `POST /portal/api-keys` with `Authorization: Bearer <firebase_id_token>`.
3. Portal verifies token → `uid`, generates `dra_live_<random>`, stores hash, returns raw key **once**.
4. Dev copies key into SDK env; ingest authorizer resolves hash → `uid`.

**Run detail UI (Component 4):**

- Timeline narrative (existing receipt engine).
- **Hash chain** — each step’s `hash` / `prev_hash` with per-step pass/fail badges.
- **Merkle tree** — visual tree from step hashes; root match + KMS signature status.

**Explicitly not using:** Amazon Cognito for portal login (removed after poor DX); dashboard secrets in Firestore.

---

## Integrity model (hash chain + Merkle)

### Per-step hash chain

Each step is canonical JSON (`sort_keys=True`) of: `id`, `tool`, `inputs`, `output`, `error`, `started_at`, `duration_ms`, `prev_hash` → **SHA-256 hex**.

- First step: `prev_hash` must be null.
- Step *i* links to step *i−1*: `steps[i].prev_hash == steps[i-1].hash`.
- Tampering any field or link breaks the chain downstream.

Implemented in `drashta/hasher.py` (`hash_step`, `hash_step_dict`); verified in ingest and `receipt_engine/verify.py`.

### Merkle root

Leaves = ordered list of step `hash` values. Tree built by pairing adjacent hashes, concatenating hex strings, SHA-256 parent; **odd count duplicates last leaf** (Bitcoin-style). Single root stored as `merkle_root` on the receipt.

- **KMS** signs the root string (UTF-8), not individual steps.
- SDK `build_receipt()` and ingest Lambda use the same algorithm.
- Receipt API recomputes and sets `merkle_ok` in verification summary.

### What the dashboard shows

| Layer | Proves | UI |
|-------|--------|-----|
| Hash chain | Order + per-step integrity | Linear step list with per-step pass/fail badges |
| Merkle root | One digest for entire run | Tree diagram + root match + KMS badge |
| KMS signature | AWS-backed attestation of root | Signature valid / invalid badge |

---

## Cut from MVP (build later)

- Multi-cloud (AWS-only for now).
- Multi-agent graph tracing (single agent only).
- Enterprise SSO / SAML (Firebase Auth is enough for MVP portal).
- Full RBAC beyond “my runs vs admin”.
- Policy engine and alerting (policy_checker Lambda exists; not productized).
- Risk scoring / anomaly detection.
- **JavaScript / TypeScript SDK** (Python only).
- Merkle inclusion proofs (root + verify only for MVP).

---

## Implementation timeline

| Phase | Weeks | Focus | Status |
|--------|--------|--------|--------|
| **Agent emits events** | 1–2 | `observe` / `intercept` / `instrument`; async ingest; one real agent | In repo |
| **Events stored immutably** | 3–4 | S3 Object Lock, ingest Lambda, hash chain, DynamoDB, Terraform | Deployed |
| **Receipt live** | 5–6 | Timeline, Merkle, KMS, PDF, verify API | Deployed |
| **Developer portal** | 7–8 | Firebase Auth + Hosting; `api_keys` + portal API; scoped runs; chain/Merkle UI | **4a–4c shipped**; 4d polish ongoing |

### Portal sub-phases (recommended order)

1. **4a — API keys + tenancy** — ✅ DynamoDB `api_keys`, authorizer lookup, `user_id` on ingest.
2. **4b — Portal API** — ✅ Firebase JWT; keys CRUD + scoped run list + receipt.
3. **4c — Hosting UI** — ✅ login, keys, run list, run detail, verification panel, PDF download (local dev; Firebase Hosting deploy optional).
4. **4d — Polish** — ✅ Merkle tree visualization, per-step chain badges, PDF download; PyPI publish prep (`docs/PUBLISHING.md`).

---

## Week 1–2 is the hardest

The SDK wins or loses the product: **invisible** latency, **no crashes** if ingest is down, **no change** to agent return values. Async queue: fire-and-forget; if ingest is down, **buffer locally and retry**; the agent keeps running.

## Week 3–4 is mostly wiring

Ingest Lambda, S3 Object Lock, and hash chain are known building blocks. The non-negotiable is **correct chaining** — each step’s hash includes the prior hash — so the receipt is **defensible**, not only clever.

## Week 5–6 is the deal-closing demo

The **receipt PDF** is what legal/compliance holds: a narrative, hashes, timestamps, Merkle root, and a path to verify against durable storage. **That document is the product.**

## Week 7–8 is developer adoption

Self-serve **API keys** and a **dashboard** so teams can run the SDK without sharing one admin secret. Firebase keeps auth/hosting simple; AWS keeps data next to ingest.

---

## The right first customer

Not a bank or hospital in week six. Target a team that **already shipped an agent in a regulated context** and **cannot answer legal’s question** about what it did. Instrument for free, generate the **first receipt**, watch the reaction — **that reaction is the pitch deck.**

---

## References in this repo

| Path | Role |
|------|------|
| `drashta/` | Python SDK |
| `drashta/hasher.py` | Step hashes + Merkle root |
| `drashta/receipt_engine/` | Timeline, verify, PDF |
| `infra/modules/aws/` | Terraform module |
| `infra/example/` | Example deploy + outputs |
| `dashboard/` | Developer portal (Firebase Auth + AWS portal API) |
| `scripts/smoke_ingest.py` | End-to-end ingest test |
| `scripts/download_receipt.sh` | Fetch receipt PDF |
| `docs/PUBLISHING.md` | PyPI release checklist |
| `README.md` | Quickstart for deploy + PDF |
