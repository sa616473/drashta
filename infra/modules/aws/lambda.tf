# lambda.tf — the two Lambda functions
# 1. authorizer  — validates the Bearer token before anything else runs
# 2. ingest      — validates the hash chain and writes to S3 + DynamoDB

# ---------------------------------------------------------------------------
# Lambda 1 — API key authorizer
# Cheap: only runs once per 5 minutes per client (TTL cached)
# ---------------------------------------------------------------------------

data "archive_file" "authorizer" {
  type        = "zip"
  output_path = "${path.module}/lambda/authorizer.zip"
  source {
    content  = file("${path.module}/lambda/authorizer_handler.py")
    filename = "handler.py"
  }
}

resource "aws_lambda_function" "authorizer" {
  function_name    = "drashta-authorizer-${var.environment}"
  filename         = data.archive_file.authorizer.output_path
  source_code_hash = data.archive_file.authorizer.output_base64sha256
  runtime          = "python3.12"
  handler          = "handler.handler"
  role             = aws_iam_role.lambda_ingest.arn
  timeout          = 5
  memory_size      = 128

  environment {
    variables = {
      DRASHTA_API_KEY = var.drashta_api_key
      API_KEYS_TABLE  = aws_dynamodb_table.api_keys.name
    }
  }

  tags = merge(var.tags, { ManagedBy = "drashta", Function = "authorizer" })
}

# ---------------------------------------------------------------------------
# Lambda 2 — ingest function
# The core of the storage layer:
#   1. Verifies the hash chain is intact
#   2. Writes the receipt to S3 with Object Lock
#   3. Indexes the run in DynamoDB
#   4. Signs the merkle root with KMS
# ---------------------------------------------------------------------------

data "archive_file" "ingest" {
  type        = "zip"
  output_path = "${path.module}/lambda/ingest.zip"
  source {
    content  = <<-PYTHON
import base64
import os
import json
import hashlib
import boto3
import time
from datetime import datetime

s3        = boto3.client("s3")
dynamodb  = boto3.resource("dynamodb")
kms       = boto3.client("kms")

BUCKET    = os.environ["RECEIPT_BUCKET"]
TABLE     = os.environ["RUN_INDEX_TABLE"]
KMS_KEY   = os.environ["KMS_KEY_ARN"]
RETENTION = int(os.environ.get("RETENTION_DAYS", "2555"))

table = dynamodb.Table(TABLE)


def _parse_json_body(event):
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    return json.loads(raw)


def handler(event, context):
    try:
        body = _parse_json_body(event)
    except json.JSONDecodeError:
        return _response(400, {"error": "invalid JSON"})

    run_id    = body.get("run_id")
    agent     = body.get("agent")
    steps     = body.get("steps", [])
    sealed_at = body.get("sealed_at", time.time())

    auth_ctx  = (event.get("requestContext") or {}).get("authorizer") or {}
    user_id   = auth_ctx.get("user_id") or "unknown"

    # --- 1. verify hash chain ---
    ok, err = _verify_chain(steps)
    if not ok:
        return _response(400, {"error": f"chain verification failed: {err}"})

    # --- 2. compute merkle root ---
    root = _merkle_root([s["hash"] for s in steps]) if steps else None

    # --- 3. sign merkle root with KMS ---
    signature = None
    if root and KMS_KEY:
        try:
            resp      = kms.sign(
                KeyId            = KMS_KEY,
                Message          = root.encode(),
                MessageType      = "RAW",
                SigningAlgorithm = "RSASSA_PKCS1_V1_5_SHA_256",
            )
            signature = resp["Signature"].hex()
        except Exception as e:
            # signature failure is non-fatal — log and continue
            print(f"KMS sign failed: {e}")

    # --- 4. build the final receipt ---
    receipt = {
        **body,
        "user_id":        user_id,
        "merkle_root":    root,
        "kms_signature":  signature,
        "kms_key_id":     KMS_KEY,
        "ingested_at":    time.time(),
        "verified":       True,
    }

    # --- 5. write to S3 with Object Lock ---
    dt      = datetime.utcfromtimestamp(sealed_at)
    s3_key  = f"receipts/{agent}/{dt.year}/{dt.month:02d}/{run_id}.json"

    s3.put_object(
        Bucket                    = BUCKET,
        Key                       = s3_key,
        Body                      = json.dumps(receipt, default=str).encode(),
        ContentType               = "application/json",
        ServerSideEncryption      = "aws:kms",
        ObjectLockMode            = "COMPLIANCE",
        ObjectLockRetainUntilDate = _retain_until(sealed_at, RETENTION),
    )

    # --- 6. index in DynamoDB ---
    table.put_item(Item={
        "run_id":       run_id,
        "user_id":      user_id,
        "sealed_at":    str(sealed_at),
        "agent":        agent,
        "step_count":   len(steps),
        "s3_key":       s3_key,
        "merkle_root":  root,
        "verified":     True,
        "ingested_at":  str(time.time()),
    })

    return _response(200, {
        "run_id":      run_id,
        "s3_key":      s3_key,
        "merkle_root": root,
        "verified":    True,
    })


def _verify_chain(steps):
    """Walk every prev_hash link — reject if anything is broken."""
    if not steps:
        return True, None
    if steps[0].get("prev_hash") is not None:
        return False, "first step must have no prev_hash"
    for i in range(1, len(steps)):
        expected = steps[i - 1].get("hash")
        actual   = steps[i].get("prev_hash")
        if expected != actual:
            return False, f"step {i} prev_hash mismatch: expected {expected[:16]}... got {str(actual)[:16]}..."
    return True, None


def _merkle_root(hashes):
    if not hashes:
        return None
    while len(hashes) > 1:
        if len(hashes) % 2 != 0:
            hashes.append(hashes[-1])
        hashes = [
            hashlib.sha256((hashes[i] + hashes[i + 1]).encode()).hexdigest()
            for i in range(0, len(hashes), 2)
        ]
    return hashes[0]


def _retain_until(sealed_at, days):
    from datetime import timezone, timedelta
    dt = datetime.utcfromtimestamp(sealed_at).replace(tzinfo=timezone.utc)
    return (dt + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _response(status, body):
    return {
        "statusCode": status,
        "headers":    {"Content-Type": "application/json"},
        "body":       json.dumps(body),
    }
PYTHON
    filename = "handler.py"
  }
}

resource "aws_lambda_function" "ingest" {
  function_name    = "drashta-ingest-${var.environment}"
  filename         = data.archive_file.ingest.output_path
  source_code_hash = data.archive_file.ingest.output_base64sha256
  runtime          = "python3.12"
  handler          = "handler.handler"
  role             = aws_iam_role.lambda_ingest.arn
  timeout          = 10
  memory_size      = 256

  environment {
    variables = {
      RECEIPT_BUCKET  = aws_s3_bucket.receipts.bucket
      RUN_INDEX_TABLE = aws_dynamodb_table.run_index.name
      KMS_KEY_ARN     = aws_kms_key.receipt_signing.arn
      RETENTION_DAYS  = tostring(var.retention_days)
    }
  }

  tags = merge(var.tags, { ManagedBy = "drashta", Function = "ingest" })
}

resource "aws_cloudwatch_log_group" "ingest_lambda" {
  name              = "/aws/lambda/drashta-ingest-${var.environment}"
  retention_in_days = 30
  tags              = merge(var.tags, { ManagedBy = "drashta" })
}

resource "aws_cloudwatch_log_group" "authorizer_lambda" {
  name              = "/aws/lambda/drashta-authorizer-${var.environment}"
  retention_in_days = 30
  tags              = merge(var.tags, { ManagedBy = "drashta" })
}
