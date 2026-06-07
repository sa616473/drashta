# storage.tf — S3 receipt store + DynamoDB run index + KMS signing key

# ---------------------------------------------------------------------------
# S3 — immutable receipt store
# Object Lock in COMPLIANCE mode = nobody can delete it
# Not even AWS Support. Not even the account root user.
# ---------------------------------------------------------------------------

resource "aws_s3_bucket" "receipts" {
  bucket        = "drashta-receipts-${var.environment}-${data.aws_caller_identity.current.account_id}"
  force_destroy = false  # safety: prevents terraform destroy from wiping receipts

  tags = merge(var.tags, {
    Name        = "drashta-receipts"
    Environment = var.environment
    ManagedBy   = "drashta"
    Compliance  = "object-lock-enabled"
  })
}

data "aws_caller_identity" "current" {}

# Versioning required for Object Lock
resource "aws_s3_bucket_versioning" "receipts" {
  bucket = aws_s3_bucket.receipts.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Object Lock must be enabled at bucket creation — cannot be added later
resource "aws_s3_bucket_object_lock_configuration" "receipts" {
  bucket = aws_s3_bucket.receipts.id
  depends_on = [aws_s3_bucket_versioning.receipts]

  rule {
    default_retention {
      mode = "COMPLIANCE"
      days = var.retention_days
    }
  }
}



# SSE-KMS encryption — all receipts encrypted at rest with the customer's key
resource "aws_s3_bucket_server_side_encryption_configuration" "receipts" {
  bucket = aws_s3_bucket.receipts.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.receipt_signing.arn
    }
    bucket_key_enabled = true  # reduces KMS API calls and cost
  }
}

# Block all public access — receipts are never public
resource "aws_s3_bucket_public_access_block" "receipts" {
  bucket                  = aws_s3_bucket.receipts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Lifecycle — move to Glacier after 90 days (same immutability, cheaper)
resource "aws_s3_bucket_lifecycle_configuration" "receipts" {
  bucket = aws_s3_bucket.receipts.id
  rule {
    id     = "archive-to-glacier"
    status = "Enabled"
    filter {
      prefix = "receipts/"
    }
    transition {
      days          = 90
      storage_class = "GLACIER"
    }
  }
}

# S3 event notification — triggers policy Lambda on every new receipt
resource "aws_s3_bucket_notification" "receipt_created" {
  bucket = aws_s3_bucket.receipts.id
  lambda_function {
    lambda_function_arn = aws_lambda_function.policy_checker.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "receipts/"
    filter_suffix       = ".json"
  }
  depends_on = [aws_lambda_permission.s3_policy_checker]
}

# ---------------------------------------------------------------------------
# DynamoDB — run index
# Fast lookups without reading S3. Receipt Lambda queries this for run metadata.
# ---------------------------------------------------------------------------

resource "aws_dynamodb_table" "run_index" {
  name         = "drashta-runs-${var.environment}"
  billing_mode = "PAY_PER_REQUEST"  # on-demand — zero cost until you have traffic
  hash_key     = "run_id"

  attribute {
    name = "run_id"
    type = "S"
  }

  attribute {
    name = "agent"
    type = "S"
  }

  attribute {
    name = "sealed_at"
    type = "S"
  }

  attribute {
    name = "verdict"
    type = "S"
  }

  attribute {
    name = "user_id"
    type = "S"
  }

  global_secondary_index {
    name            = "user_id-sealed_at-index"
    hash_key        = "user_id"
    range_key       = "sealed_at"
    projection_type = "ALL"
  }

  # GSI 1 — query all runs for a given agent, sorted by time
  global_secondary_index {
    name            = "agent-sealed_at-index"
    hash_key        = "agent"
    range_key       = "sealed_at"
    projection_type = "ALL"
  }

  # GSI 2 — query all approved / declined / referred runs across all agents
  global_secondary_index {
    name            = "verdict-sealed_at-index"
    hash_key        = "verdict"
    range_key       = "sealed_at"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = true
  }

  tags = merge(var.tags, {
    Name        = "drashta-run-index"
    Environment = var.environment
    ManagedBy   = "drashta"
  })
}

# ---------------------------------------------------------------------------
# KMS — customer-managed signing key
# Drashta Lambda can SIGN. Customer admin can VERIFY.
# The private key never leaves AWS. Drashta never holds it.
# ---------------------------------------------------------------------------

resource "aws_kms_key" "receipt_signing" {
  description              = "Drashta receipt signing key — ${var.environment}"
  key_usage                = "SIGN_VERIFY"
  customer_master_key_spec = "RSA_4096"
  deletion_window_in_days  = 30
  enable_key_rotation      = false  # rotation not supported for asymmetric keys

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "RootFullAccess"
        Effect = "Allow"
        Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
        Action   = "kms:*"
        Resource = "*"
      },
      {
        Sid    = "DrashtaLambdaCanSign"
        Effect = "Allow"
        Principal = { AWS = aws_iam_role.lambda_ingest.arn }
        Action   = ["kms:Sign", "kms:GetPublicKey"]
        Resource = "*"
      },
      {
        Sid    = "AnyoneCanVerify"
        Effect = "Allow"
        Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
        Action   = ["kms:Verify", "kms:GetPublicKey"]
        Resource = "*"
      }
    ]
  })

  tags = merge(var.tags, {
    Name        = "drashta-receipt-signing"
    Environment = var.environment
    ManagedBy   = "drashta"
  })
}

resource "aws_kms_alias" "receipt_signing" {
  name          = "alias/drashta-receipt-signing-${var.environment}"
  target_key_id = aws_kms_key.receipt_signing.key_id
}
