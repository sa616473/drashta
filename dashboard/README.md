# Drashta dashboard (Firebase Auth + Hosting)

Vite + React SPA. Firebase Auth for login; **AWS portal API** for API keys.

## Setup

1. Deploy portal infra (from repo root):

```bash
cd infra/example && source ../../.env && terraform apply
terraform output -raw portal_api_base_url
```

2. Configure dashboard:

```bash
cd dashboard
cp .env.local.example .env.local
# Set VITE_FIREBASE_* from Firebase Console
# Set VITE_PORTAL_API_BASE from terraform output above
npm install
npm run dev
```

Open http://localhost:3000 → **home page** → **Get started** or **Sign in** → create `dra_live_…` key → copy into your SDK.

**Auth:** Email/password and Google sign-in (enable **Google** under Firebase Console → Authentication → Sign-in method).

**Routes:** `/` home · `/signin` · `/signup` · `/app` dashboard (runs + API keys)

Run detail shows **timeline**, **hash chain** (per-step badges), **Merkle tree**, and **Download PDF**.

Run detail shows **timeline**, **verification badges**, **Merkle tree** (step hashes paired to root), **hash chain** with per-step pass/fail, and **Download PDF**.

## Use the key in Python

```bash
export DRASHTA_API_KEY=dra_live_...
export DRASHTA_INGEST_URL=$(cd infra/example && terraform output -raw ingest_endpoint)
python scripts/smoke_ingest.py
```

## Deploy to Firebase Hosting

Add your Hosting URL to `portal_cors_origins` in `infra/example/main.tf`, `terraform apply`, then:

```bash
npm run build
firebase deploy --only hosting
```

Add the Hosting domain under **Firebase Authentication → Authorized domains**.
