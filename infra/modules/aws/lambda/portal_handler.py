"""Portal API — Firebase-authenticated developer keys and scoped runs."""

import base64
import hashlib
import json
import os
import secrets
import time
import uuid
from decimal import Decimal

import boto3
import jwt
from botocore.exceptions import ClientError
from jwt import PyJWKClient

try:
    from pdf import render_receipt_pdf
    from timeline import build_timeline
    from verify import verify_receipt
except ImportError:
    from drashta.receipt_engine.pdf import render_receipt_pdf
    from drashta.receipt_engine.timeline import build_timeline
    from drashta.receipt_engine.verify import verify_receipt

dynamodb = boto3.resource("dynamodb")
s3 = boto3.client("s3")
kms = boto3.client("kms")

KEYS_TABLE = os.environ["API_KEYS_TABLE"]
RUN_INDEX_TABLE = os.environ.get("RUN_INDEX_TABLE", "")
RECEIPT_BUCKET = os.environ.get("RECEIPT_BUCKET", "")
FIREBASE_PROJECT_ID = os.environ["FIREBASE_PROJECT_ID"]
CORS_ORIGINS = [
    o.strip()
    for o in os.environ.get("PORTAL_CORS_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]

DEFAULT_RUN_LIMIT = 50
MAX_RUN_LIMIT = 100

JWKS_URL = "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com"
_jwk_client = None
_keys_table = dynamodb.Table(KEYS_TABLE)
_runs_table = dynamodb.Table(RUN_INDEX_TABLE) if RUN_INDEX_TABLE else None


def handler(event, context):
    method = event.get("httpMethod", "GET")
    origin = _request_origin(event)
    path = event.get("path") or ""

    if method == "OPTIONS":
        return _json(204, {}, origin)

    if path.endswith("/api-keys") and method == "GET":
        return _list_keys(event, origin)
    if path.endswith("/api-keys") and method == "POST":
        return _create_key(event, origin)
    if "/api-keys/" in path and method == "DELETE":
        return _delete_key(event, origin)

    if path.endswith("/runs") and method == "GET":
        return _list_runs(event, origin)

    run_id = (event.get("pathParameters") or {}).get("run_id")
    if run_id and method == "GET":
        if path.endswith(".pdf") or path.endswith("/receipt.pdf"):
            return _get_receipt(event, origin, run_id, wants_pdf=True)
        if path.endswith("/receipt"):
            return _get_receipt(event, origin, run_id, wants_pdf=False)

    return _json(404, {"error": "not found"}, origin)


def _list_keys(event, origin):
    user_id, err = _auth_user(event)
    if err:
        return err

    resp = _keys_table.query(
        IndexName="user_id-created_at-index",
        KeyConditionExpression="user_id = :u",
        ExpressionAttributeValues={":u": user_id},
        ScanIndexForward=False,
    )
    keys = []
    for item in resp.get("Items", []):
        keys.append({
            "key_id": item["key_id"],
            "label": item.get("label", ""),
            "created_at": item.get("created_at"),
            "revoked": bool(item.get("revoked")),
            "prefix": item.get("prefix", "dra_live_"),
        })
    return _json(200, {"keys": keys}, origin)


def _create_key(event, origin):
    user_id, err = _auth_user(event)
    if err:
        return err

    try:
        body = _parse_json_body(event)
    except json.JSONDecodeError:
        return _json(400, {"error": "invalid JSON"}, origin)

    label = (body.get("label") or "default").strip()[:64] or "default"
    raw = "dra_live_" + secrets.token_urlsafe(32)
    key_hash = hashlib.sha256(raw.encode()).hexdigest()
    key_id = str(uuid.uuid4())[:12]
    created = str(time.time())

    _keys_table.put_item(Item={
        "key_id": key_id,
        "key_hash": key_hash,
        "user_id": user_id,
        "label": label,
        "created_at": created,
        "revoked": False,
        "prefix": raw[:16] + "…",
    })

    return _json(201, {
        "key_id": key_id,
        "label": label,
        "key": raw,
        "created_at": created,
        "message": "Copy this key now — it will not be shown again.",
    }, origin)


def _delete_key(event, origin):
    user_id, err = _auth_user(event)
    if err:
        return err

    key_id = (event.get("pathParameters") or {}).get("key_id")
    if not key_id:
        return _json(400, {"error": "missing key_id"}, origin)

    resp = _keys_table.get_item(Key={"key_id": key_id})
    item = resp.get("Item")
    if not item or item.get("user_id") != user_id:
        return _json(404, {"error": "key not found"}, origin)

    _keys_table.update_item(
        Key={"key_id": key_id},
        UpdateExpression="SET revoked = :r",
        ExpressionAttributeValues={":r": True},
    )
    return _json(200, {"key_id": key_id, "revoked": True}, origin)


def _list_runs(event, origin):
    user_id, err = _auth_user(event)
    if err:
        return err
    if not _runs_table:
        return _json(500, {"error": "run index not configured"}, origin)

    params = event.get("queryStringParameters") or {}
    try:
        limit = min(int(params.get("limit", DEFAULT_RUN_LIMIT)), MAX_RUN_LIMIT)
    except (TypeError, ValueError):
        return _json(400, {"error": "invalid limit"}, origin)

    query_kwargs = {
        "IndexName": "user_id-sealed_at-index",
        "KeyConditionExpression": "user_id = :u",
        "ExpressionAttributeValues": {":u": user_id},
        "ScanIndexForward": False,
        "Limit": limit,
    }

    cursor = params.get("cursor")
    if cursor:
        try:
            query_kwargs["ExclusiveStartKey"] = json.loads(
                base64.urlsafe_b64decode(cursor + "==").decode("utf-8")
            )
        except Exception:
            return _json(400, {"error": "invalid cursor"}, origin)

    resp = _runs_table.query(**query_kwargs)
    runs = []
    for item in resp.get("Items", []):
        runs.append({
            "run_id": item.get("run_id"),
            "agent": item.get("agent"),
            "sealed_at": item.get("sealed_at"),
            "step_count": item.get("step_count"),
            "merkle_root": item.get("merkle_root"),
            "verified": bool(item.get("verified")),
            "ingested_at": item.get("ingested_at"),
        })

    body = {"runs": runs}
    last_key = resp.get("LastEvaluatedKey")
    if last_key:
        encoded = base64.urlsafe_b64encode(
            json.dumps(last_key, default=str).encode("utf-8")
        ).decode("ascii").rstrip("=")
        body["next_cursor"] = encoded

    return _json(200, body, origin)


def _get_receipt(event, origin, run_id, *, wants_pdf):
    user_id, err = _auth_user(event)
    if err:
        return err
    if not _runs_table or not RECEIPT_BUCKET:
        return _json(500, {"error": "receipt storage not configured"}, origin)

    try:
        meta = _runs_table.get_item(Key={"run_id": run_id}).get("Item")
    except Exception as exc:
        return _json(500, {"error": f"dynamodb lookup failed: {exc}"}, origin)

    if not meta:
        return _json(404, {"error": f"run not found: {run_id}"}, origin)

    owner = meta.get("user_id")
    if not owner or owner != user_id:
        return _json(403, {"error": "forbidden"}, origin)

    s3_key = meta.get("s3_key")
    if not s3_key:
        return _json(404, {"error": "receipt location missing for run"}, origin)

    try:
        obj = s3.get_object(Bucket=RECEIPT_BUCKET, Key=s3_key)
        receipt = json.loads(obj["Body"].read())
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "NoSuchKey":
            return _json(404, {"error": "receipt object not found in storage"}, origin)
        return _json(500, {"error": f"s3 read failed: {exc}"}, origin)
    except Exception as exc:
        return _json(500, {"error": f"s3 read failed: {exc}"}, origin)

    verification = verify_receipt(receipt, kms_client=kms)
    if not verification.get("overall"):
        return _json(422, {
            "error": "receipt verification failed",
            "verification": verification,
        }, origin)

    timeline = build_timeline(receipt.get("steps") or [])

    if wants_pdf:
        pdf_bytes = render_receipt_pdf(
            title=f"Drashta receipt — run {run_id}",
            sections=[
                ("Summary", [
                    f"Agent: {receipt.get('agent', 'unknown')}",
                    f"Steps: {len(receipt.get('steps') or [])}",
                    f"Merkle root: {receipt.get('merkle_root', 'n/a')}",
                ]),
                ("What happened", timeline),
                ("Verification", [
                    f"Chain OK: {verification['chain_ok']}",
                    f"Hashes OK: {verification['hashes_ok']}",
                    f"Merkle OK: {verification['merkle_ok']}",
                    f"Signature OK: {verification.get('signature_ok')}",
                ]),
            ],
        )
        return {
            "statusCode": 200,
            "headers": {
                **_cors_headers(origin),
                "Content-Type": "application/pdf",
                "Content-Disposition": f'attachment; filename="{run_id}.pdf"',
            },
            "body": base64.b64encode(pdf_bytes).decode("ascii"),
            "isBase64Encoded": True,
        }

    return _json(200, {
        **receipt,
        "timeline": timeline,
        "verification": verification,
        "s3_key": s3_key,
    }, origin)


def _auth_user(event):
    headers = event.get("headers") or {}
    auth = headers.get("Authorization") or headers.get("authorization") or ""
    if not auth.startswith("Bearer "):
        return None, _json(401, {"error": "unauthorized"}, _request_origin(event))

    token = auth[7:].strip()
    try:
        uid = _verify_firebase_token(token)
        return uid, None
    except Exception as exc:
        print(f"firebase verify failed: {exc}")
        return None, _json(401, {"error": "unauthorized"}, _request_origin(event))


def _verify_firebase_token(token: str) -> str:
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = PyJWKClient(JWKS_URL)
    signing_key = _jwk_client.get_signing_key_from_jwt(token)
    payload = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        audience=FIREBASE_PROJECT_ID,
        issuer=f"https://securetoken.google.com/{FIREBASE_PROJECT_ID}",
    )
    sub = payload.get("sub")
    if not sub:
        raise ValueError("missing sub")
    return sub


def _parse_json_body(event):
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    return json.loads(raw)


def _request_origin(event):
    headers = event.get("headers") or {}
    return headers.get("Origin") or headers.get("origin") or ""


def _cors_headers(origin):
    allow = origin if origin in CORS_ORIGINS else (CORS_ORIGINS[0] if CORS_ORIGINS else "*")
    return {
        "Access-Control-Allow-Origin": allow,
        "Access-Control-Allow-Headers": "Authorization,Content-Type",
        "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
    }


def _json(status, body, origin):
    headers = {"Content-Type": "application/json", **_cors_headers(origin)}
    return {
        "statusCode": status,
        "headers": headers,
        "body": json.dumps(body, default=_json_default) if body else "",
    }


def _json_default(obj):
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    raise TypeError(type(obj))
