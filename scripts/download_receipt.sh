#!/usr/bin/env bash
# Download a receipt PDF for a run_id. Saves raw PDF (no base64 decode needed).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN_ID="${1:-}"
OUT="${2:-$ROOT/infra/example/receipt.pdf}"

if [[ -z "$RUN_ID" ]]; then
  echo "Usage: $0 <run_id> [output.pdf]" >&2
  exit 1
fi

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

API_KEY="${DRASHTA_API_KEY:-${TF_VAR_drashta_api_key:-}}"
if [[ -z "$API_KEY" ]]; then
  echo "Set DRASHTA_API_KEY or TF_VAR_drashta_api_key in .env" >&2
  exit 1
fi

if [[ -z "${DRASHTA_RECEIPT_URL:-}" ]]; then
  DRASHTA_RECEIPT_URL="$(terraform -chdir="$ROOT/infra/example" output -raw receipt_endpoint 2>/dev/null || true)"
fi
if [[ -z "$DRASHTA_RECEIPT_URL" ]]; then
  echo "Could not resolve receipt_endpoint. Run terraform apply in infra/example." >&2
  exit 1
fi

URL="${DRASHTA_RECEIPT_URL%/}/${RUN_ID}/receipt.pdf"
TMP="$(mktemp)"

HTTP="$(curl -sS -w "%{http_code}" -H "X-Drashta-Key: $API_KEY" "$URL" -o "$TMP")"
if [[ "$HTTP" != "200" ]]; then
  echo "Download failed (HTTP $HTTP):" >&2
  head -c 500 "$TMP" >&2
  echo >&2
  rm -f "$TMP"
  exit 1
fi

MAGIC="$(head -c 5 "$TMP" || true)"
if [[ "$MAGIC" != "%PDF-" ]]; then
  if head -c 8 "$TMP" | grep -q '^JVBERi'; then
    DECODED="$(mktemp)"
    base64 -d -i "$TMP" -o "$DECODED" 2>/dev/null || base64 -D -i "$TMP" -o "$DECODED" 2>/dev/null
    mv "$DECODED" "$TMP"
    MAGIC="$(head -c 5 "$TMP" || true)"
  fi
fi
if [[ "$MAGIC" != "%PDF-" ]]; then
  echo "Response is not a PDF (starts with: $(head -c 40 "$TMP"))" >&2
  rm -f "$TMP"
  exit 1
fi

mkdir -p "$(dirname "$OUT")"
mv "$TMP" "$OUT"
echo "Saved $OUT ($(wc -c < "$OUT" | tr -d ' ') bytes)"