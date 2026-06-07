# receipt.tf — Component 3: fetch receipt by run_id, verify, timeline, PDF

# ---------------------------------------------------------------------------
# Lambda package — handler + shared receipt_engine modules
# ---------------------------------------------------------------------------

data "archive_file" "receipt" {
  type        = "zip"
  output_path = "${path.module}/lambda/receipt.zip"

  source {
    content  = file("${path.module}/lambda/receipt_handler.py")
    filename = "handler.py"
  }
  source {
    content  = file("${path.module}/../../../drashta/hasher.py")
    filename = "hasher.py"
  }
  source {
    content  = file("${path.module}/../../../drashta/receipt_engine/timeline.py")
    filename = "timeline.py"
  }
  source {
    content  = file("${path.module}/../../../drashta/receipt_engine/verify.py")
    filename = "verify.py"
  }
  source {
    content  = file("${path.module}/../../../drashta/receipt_engine/pdf.py")
    filename = "pdf.py"
  }
}

# ---------------------------------------------------------------------------
# IAM — dedicated receipt Lambda role (read-only on index + S3)
# ---------------------------------------------------------------------------

resource "aws_iam_role" "lambda_receipt" {
  name = "drashta-lambda-receipt-${var.environment}"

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

resource "aws_iam_role_policy_attachment" "receipt_basic_execution" {
  role       = aws_iam_role.lambda_receipt.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "lambda_receipt_read" {
  name = "drashta-lambda-receipt-read-${var.environment}"
  role = aws_iam_role.lambda_receipt.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "GetReceiptObjects"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.receipts.arn}/receipts/*"
      },
      {
        Sid    = "GetRunIndex"
        Effect = "Allow"
        Action = ["dynamodb:GetItem"]
        Resource = [
          aws_dynamodb_table.run_index.arn,
        ]
      },
      {
        Sid      = "VerifyReceiptSignature"
        Effect   = "Allow"
        Action   = ["kms:Verify", "kms:GetPublicKey"]
        Resource = aws_kms_key.receipt_signing.arn
      },
    ]
  })
}

resource "aws_lambda_function" "receipt" {
  function_name    = "drashta-receipt-${var.environment}"
  filename         = data.archive_file.receipt.output_path
  source_code_hash = data.archive_file.receipt.output_base64sha256
  runtime          = "python3.12"
  handler          = "handler.handler"
  role             = aws_iam_role.lambda_receipt.arn
  timeout          = 15
  memory_size      = 256

  environment {
    variables = {
      RECEIPT_BUCKET  = aws_s3_bucket.receipts.bucket
      RUN_INDEX_TABLE = aws_dynamodb_table.run_index.name
    }
  }

  tags = merge(var.tags, { ManagedBy = "drashta", Function = "receipt" })
}

resource "aws_cloudwatch_log_group" "receipt_lambda" {
  name              = "/aws/lambda/drashta-receipt-${var.environment}"
  retention_in_days = 30
  tags              = merge(var.tags, { ManagedBy = "drashta" })
}

# ---------------------------------------------------------------------------
# API Gateway — GET /v1/runs/{run_id}/receipt[.pdf]
# ---------------------------------------------------------------------------

resource "aws_api_gateway_resource" "runs" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.v1.id
  path_part   = "runs"
}

resource "aws_api_gateway_resource" "run_id" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.runs.id
  path_part   = "{run_id}"
}

resource "aws_api_gateway_resource" "receipt" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.run_id.id
  path_part   = "receipt"
}

resource "aws_api_gateway_resource" "receipt_pdf" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.run_id.id
  path_part   = "receipt.pdf"
}

resource "aws_api_gateway_method" "get_receipt" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.receipt.id
  http_method   = "GET"
  authorization = "CUSTOM"
  authorizer_id = aws_api_gateway_authorizer.api_key_auth.id

  request_parameters = {
    "method.request.path.run_id"          = true
    "method.request.header.X-Drashta-Key" = false
  }
}

resource "aws_api_gateway_method" "get_receipt_pdf" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.receipt_pdf.id
  http_method   = "GET"
  authorization = "CUSTOM"
  authorizer_id = aws_api_gateway_authorizer.api_key_auth.id

  request_parameters = {
    "method.request.path.run_id"          = true
    "method.request.header.X-Drashta-Key" = false
  }
}

resource "aws_api_gateway_integration" "lambda_receipt" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.receipt.id
  http_method             = aws_api_gateway_method.get_receipt.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.receipt.invoke_arn
}

resource "aws_api_gateway_integration" "lambda_receipt_pdf" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.receipt_pdf.id
  http_method             = aws_api_gateway_method.get_receipt_pdf.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.receipt.invoke_arn
}

resource "aws_lambda_permission" "api_gateway_receipt" {
  statement_id  = "AllowAPIGatewayInvokeReceipt"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.receipt.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.drashta_ingest.execution_arn}/*/*"
}
