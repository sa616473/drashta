# iam.tf — least-privilege roles for every component
# Every role can do exactly what it needs and nothing else

# ---------------------------------------------------------------------------
# Lambda execution role — shared by both ingest + authorizer
# ---------------------------------------------------------------------------

resource "aws_iam_role" "lambda_ingest" {
  name = "drashta-lambda-ingest-${var.environment}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = merge(var.tags, { ManagedBy = "drashta" })
}

# CloudWatch Logs — Lambda needs to write its own logs
resource "aws_iam_role_policy_attachment" "lambda_basic_execution" {
  role       = aws_iam_role.lambda_ingest.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# S3 — ingest Lambda can only PutObject on the receipts bucket
resource "aws_iam_role_policy" "lambda_s3" {
  name = "drashta-lambda-s3-${var.environment}"
  role = aws_iam_role.lambda_ingest.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "PutReceipts"
        Effect   = "Allow"
        Action   = [
          "s3:PutObject",
          "s3:PutObjectRetention",
        ]
        Resource = "${aws_s3_bucket.receipts.arn}/receipts/*"
      },
      {
        Sid      = "GetReceipts"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.receipts.arn}/receipts/*"
      }
    ]
  })
}

# DynamoDB — ingest Lambda can only PutItem and GetItem on the run index
resource "aws_iam_role_policy" "lambda_dynamodb" {
  name = "drashta-lambda-dynamodb-${var.environment}"
  role = aws_iam_role.lambda_ingest.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid    = "RunIndexAccess"
      Effect = "Allow"
      Action = [
        "dynamodb:PutItem",
        "dynamodb:GetItem",
        "dynamodb:Query",
      ]
      Resource = [
        aws_dynamodb_table.run_index.arn,
        "${aws_dynamodb_table.run_index.arn}/index/*",
      ]
    }]
  })
}

# API keys — authorizer Lambda queries hashed keys
resource "aws_iam_role_policy" "lambda_authorizer_api_keys" {
  name = "drashta-lambda-authorizer-keys-${var.environment}"
  role = aws_iam_role.lambda_ingest.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid    = "LookupApiKeys"
      Effect = "Allow"
      Action = ["dynamodb:Query"]
      Resource = [
        aws_dynamodb_table.api_keys.arn,
        "${aws_dynamodb_table.api_keys.arn}/index/*",
      ]
    }]
  })
}

# KMS — ingest Lambda can sign and get the public key, nothing else
resource "aws_iam_role_policy" "lambda_kms" {
  name = "drashta-lambda-kms-${var.environment}"
  role = aws_iam_role.lambda_ingest.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid    = "SignReceipts"
      Effect = "Allow"
      Action = ["kms:Sign", "kms:GetPublicKey"]
      Resource = aws_kms_key.receipt_signing.arn
    }]
  })
}

# ---------------------------------------------------------------------------
# API Gateway role — allows it to invoke the authorizer Lambda
# ---------------------------------------------------------------------------

resource "aws_iam_role" "api_gateway_authorizer" {
  name = "drashta-apigateway-authorizer-${var.environment}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "apigateway.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = merge(var.tags, { ManagedBy = "drashta" })
}

resource "aws_iam_role_policy" "api_gateway_invoke_authorizer" {
  name = "drashta-invoke-authorizer-${var.environment}"
  role = aws_iam_role.api_gateway_authorizer.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "lambda:InvokeFunction"
      Resource = aws_lambda_function.authorizer.arn
    }]
  })
}

# API Gateway → CloudWatch (account-wide; required for REST stage access_log_settings)
resource "aws_iam_role" "api_gateway_cloudwatch" {
  name = "drashta-apigateway-cw-${var.environment}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "apigateway.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = merge(var.tags, { ManagedBy = "drashta" })
}

resource "aws_iam_role_policy_attachment" "api_gateway_cloudwatch" {
  role       = aws_iam_role.api_gateway_cloudwatch.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonAPIGatewayPushToCloudWatchLogs"
}

resource "aws_api_gateway_account" "this" {
  cloudwatch_role_arn = aws_iam_role.api_gateway_cloudwatch.arn
}
