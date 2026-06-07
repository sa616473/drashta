#!/usr/bin/env bash
# Package portal Lambda with PyJWT + cryptography + receipt_engine modules.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$DIR/../../../.." && pwd)"
BUILD="$DIR/portal_build"
rm -rf "$BUILD"
mkdir -p "$BUILD"
cp "$DIR/portal_handler.py" "$BUILD/handler.py"
cp "$ROOT/drashta/hasher.py" "$BUILD/hasher.py"
cp "$ROOT/drashta/receipt_engine/timeline.py" "$BUILD/timeline.py"
cp "$ROOT/drashta/receipt_engine/verify.py" "$BUILD/verify.py"
cp "$ROOT/drashta/receipt_engine/pdf.py" "$BUILD/pdf.py"
# Lambda runs Linux x86_64 — do not use Mac-native wheels (invalid ELF header).
python3 -m pip install pyjwt cryptography \
  -t "$BUILD" \
  --upgrade \
  --platform manylinux2014_x86_64 \
  --implementation cp \
  --python-version 3.12 \
  --only-binary=:all:
