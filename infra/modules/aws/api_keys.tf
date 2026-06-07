# api_keys.tf — per-developer API keys (hashed at rest)

resource "aws_dynamodb_table" "api_keys" {
  name         = "drashta-api-keys-${var.environment}"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "key_id"

  attribute {
    name = "key_id"
    type = "S"
  }

  attribute {
    name = "key_hash"
    type = "S"
  }

  attribute {
    name = "user_id"
    type = "S"
  }

  attribute {
    name = "created_at"
    type = "S"
  }

  global_secondary_index {
    name            = "key_hash-index"
    hash_key        = "key_hash"
    projection_type = "ALL"
  }

  global_secondary_index {
    name            = "user_id-created_at-index"
    hash_key        = "user_id"
    range_key       = "created_at"
    projection_type = "ALL"
  }

  tags = merge(var.tags, {
    Name        = "drashta-api-keys"
    Environment = var.environment
    ManagedBy   = "drashta"
  })
}
