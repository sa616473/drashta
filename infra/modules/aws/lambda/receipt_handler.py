"""API Gateway handler — fetch receipt by run_id, verify, timeline, optional PDF."""

import base64
import json
import os

import boto3
from botocore.exceptions import ClientError

try:
    from drashta.receipt_engine.pdf import render_receipt_pdf
    from drashta.receipt_engine.timeline import build_timeline
    from drashta.receipt_engine.verify import verify_receipt
except ImportError:
    from pdf import render_receipt_pdf
    from timeline import build_timeline
    from verify import verify_receipt

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
kms = boto3.client("kms")

BUCKET = os.environ["RECEIPT_BUCKET"]
TABLE = os.environ["RUN_INDEX_TABLE"]
table = dynamodb.Table(TABLE)


def handler(event, context):
    run_id = (event.get("pathParameters") or {}).get("run_id")
    if not run_id:
        return _json(400, {"error": "run_id required"})

    wants_pdf = _wants_pdf(event)

    try:
        meta = table.get_item(Key={"run_id": run_id}).get("Item")
    except Exception as exc:
        return _json(500, {"error": f"dynamodb lookup failed: {exc}"})

    if not meta:
        return _json(404, {"error": f"run not found: {run_id}"})

    auth = (event.get("requestContext") or {}).get("authorizer") or {}
    caller = auth.get("user_id") or ""
    is_admin = auth.get("is_admin") == "true"
    owner = meta.get("user_id")
    if not is_admin:
        if not owner or owner != caller:
            return _json(403, {"error": "forbidden"})

    s3_key = meta.get("s3_key")
    if not s3_key:
        return _json(404, {"error": "receipt location missing for run"})

    try:
        obj = s3.get_object(Bucket=BUCKET, Key=s3_key)
        receipt = json.loads(obj["Body"].read())
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "NoSuchKey":
            return _json(404, {"error": "receipt object not found in storage"})
        return _json(500, {"error": f"s3 read failed: {exc}"})
    except Exception as exc:
        return _json(500, {"error": f"s3 read failed: {exc}"})

    verification = verify_receipt(receipt, kms_client=kms)
    if not verification.get("overall"):
        return _json(422, {
            "error": "receipt verification failed",
            "verification": verification,
        })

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
    })


def _wants_pdf(event) -> bool:
    path = event.get("path") or ""
    if path.endswith(".pdf") or path.endswith("/receipt.pdf"):
        return True
    params = event.get("queryStringParameters") or {}
    return params.get("format") == "pdf"


def _json(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=str),
    }
