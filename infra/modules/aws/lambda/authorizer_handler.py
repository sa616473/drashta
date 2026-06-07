"""API Gateway TOKEN authorizer — admin key or DynamoDB API key hash lookup."""

import hashlib
import hmac
import os

import boto3

ADMIN_KEY = os.environ.get("DRASHTA_API_KEY", "")
KEYS_TABLE = os.environ.get("API_KEYS_TABLE", "")

_keys_table = None
if KEYS_TABLE:
    _keys_table = boto3.resource("dynamodb").Table(KEYS_TABLE)


def handler(event, context):
    token = event.get("authorizationToken", "") or ""
    if token.startswith("Bearer "):
        token = token[7:]

    user_id = None
    is_admin = "false"

    if ADMIN_KEY and token and hmac.compare_digest(token, ADMIN_KEY):
        user_id = "admin"
        is_admin = "true"
    elif _keys_table and token:
        row = _lookup_key(token)
        if row:
            user_id = row["user_id"]

    effect = "Allow" if user_id else "Deny"
    tmp = event["methodArn"].split("/")
    resource = "/".join(tmp[:2]) + "/*/*"

    return {
        "principalId": user_id or "anonymous",
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [{
                "Action": "execute-api:Invoke",
                "Effect": effect,
                "Resource": resource,
            }],
        },
        "context": {
            "user_id": user_id or "",
            "is_admin": is_admin,
        },
    }


def _lookup_key(raw_key: str):
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
    resp = _keys_table.query(
        IndexName="key_hash-index",
        KeyConditionExpression="key_hash = :h",
        ExpressionAttributeValues={":h": key_hash},
    )
    for item in resp.get("Items", []):
        if not item.get("revoked"):
            return item
    return None
