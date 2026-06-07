# portal.tf — Firebase-authenticated developer portal API

resource "null_resource" "portal_package" {
  triggers = {
    handler  = filemd5("${path.module}/lambda/portal_handler.py")
    script   = filemd5("${path.module}/lambda/package_portal.sh")
    hasher   = filemd5("${path.module}/../../../drashta/hasher.py")
    timeline = filemd5("${path.module}/../../../drashta/receipt_engine/timeline.py")
    verify   = filemd5("${path.module}/../../../drashta/receipt_engine/verify.py")
    pdf      = filemd5("${path.module}/../../../drashta/receipt_engine/pdf.py")
  }

  provisioner "local-exec" {
    command     = "bash ${path.module}/lambda/package_portal.sh"
    interpreter = ["bash", "-c"]
  }
}

data "archive_file" "portal" {
  depends_on  = [null_resource.portal_package]
  type        = "zip"
  source_dir  = "${path.module}/lambda/portal_build"
  output_path = "${path.module}/lambda/portal.zip"
}

resource "aws_iam_role" "lambda_portal" {
  name = "drashta-lambda-portal-${var.environment}"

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

resource "aws_iam_role_policy_attachment" "portal_basic_execution" {
  role       = aws_iam_role.lambda_portal.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "lambda_portal_data" {
  name = "drashta-lambda-portal-data-${var.environment}"
  role = aws_iam_role.lambda_portal.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "ApiKeys"
        Effect = "Allow"
        Action = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:Query"]
        Resource = [
          aws_dynamodb_table.api_keys.arn,
          "${aws_dynamodb_table.api_keys.arn}/index/*",
        ]
      },
      {
        Sid    = "RunIndex"
        Effect = "Allow"
        Action = ["dynamodb:GetItem", "dynamodb:Query"]
        Resource = [
          aws_dynamodb_table.run_index.arn,
          "${aws_dynamodb_table.run_index.arn}/index/*",
        ]
      },
      {
        Sid      = "GetReceiptObjects"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.receipts.arn}/receipts/*"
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

resource "aws_lambda_function" "portal" {
  function_name    = "drashta-portal-${var.environment}"
  filename         = data.archive_file.portal.output_path
  source_code_hash = data.archive_file.portal.output_base64sha256
  runtime          = "python3.12"
  handler          = "handler.handler"
  role             = aws_iam_role.lambda_portal.arn
  timeout          = 15
  memory_size      = 256

  environment {
    variables = {
      API_KEYS_TABLE      = aws_dynamodb_table.api_keys.name
      RUN_INDEX_TABLE     = aws_dynamodb_table.run_index.name
      RECEIPT_BUCKET      = aws_s3_bucket.receipts.bucket
      FIREBASE_PROJECT_ID = var.firebase_project_id
      PORTAL_CORS_ORIGINS = join(",", var.portal_cors_origins)
    }
  }

  tags = merge(var.tags, { ManagedBy = "drashta", Function = "portal" })
}

resource "aws_cloudwatch_log_group" "portal_lambda" {
  name              = "/aws/lambda/drashta-portal-${var.environment}"
  retention_in_days = 30
  tags              = merge(var.tags, { ManagedBy = "drashta" })
}

# ---------------------------------------------------------------------------
# API Gateway — /v1/portal/* (Lambda validates Firebase JWT)
# ---------------------------------------------------------------------------

resource "aws_api_gateway_resource" "portal" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.v1.id
  path_part   = "portal"
}

resource "aws_api_gateway_resource" "portal_api_keys" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.portal.id
  path_part   = "api-keys"
}

resource "aws_api_gateway_resource" "portal_api_key_id" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.portal_api_keys.id
  path_part   = "{key_id}"
}

resource "aws_api_gateway_method" "portal_options_keys" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_api_keys.id
  http_method   = "OPTIONS"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "portal_get_keys" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_api_keys.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "portal_post_keys" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_api_keys.id
  http_method   = "POST"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "portal_options_key_id" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_api_key_id.id
  http_method   = "OPTIONS"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "portal_delete_key" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_api_key_id.id
  http_method   = "DELETE"
  authorization = "NONE"

  request_parameters = {
    "method.request.path.key_id" = true
  }
}

resource "aws_api_gateway_integration" "portal_options_keys" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_api_keys.id
  http_method             = aws_api_gateway_method.portal_options_keys.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_get_keys" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_api_keys.id
  http_method             = aws_api_gateway_method.portal_get_keys.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_post_keys" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_api_keys.id
  http_method             = aws_api_gateway_method.portal_post_keys.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_options_key_id" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_api_key_id.id
  http_method             = aws_api_gateway_method.portal_options_key_id.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_delete_key" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_api_key_id.id
  http_method             = aws_api_gateway_method.portal_delete_key.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_lambda_permission" "api_gateway_portal" {
  statement_id  = "AllowAPIGatewayInvokePortal"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.portal.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.drashta_ingest.execution_arn}/*/*"
}

# ---------------------------------------------------------------------------
# /portal/runs — list + receipt detail (Firebase JWT)
# ---------------------------------------------------------------------------

resource "aws_api_gateway_resource" "portal_runs" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.portal.id
  path_part   = "runs"
}

resource "aws_api_gateway_resource" "portal_run_id" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.portal_runs.id
  path_part   = "{run_id}"
}

resource "aws_api_gateway_resource" "portal_receipt" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.portal_run_id.id
  path_part   = "receipt"
}

resource "aws_api_gateway_resource" "portal_receipt_pdf" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.portal_run_id.id
  path_part   = "receipt.pdf"
}

resource "aws_api_gateway_method" "portal_options_runs" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_runs.id
  http_method   = "OPTIONS"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "portal_get_runs" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_runs.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "portal_options_receipt" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_receipt.id
  http_method   = "OPTIONS"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "portal_get_receipt" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_receipt.id
  http_method   = "GET"
  authorization = "NONE"

  request_parameters = {
    "method.request.path.run_id" = true
  }
}

resource "aws_api_gateway_method" "portal_get_receipt_pdf" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_receipt_pdf.id
  http_method   = "GET"
  authorization = "NONE"

  request_parameters = {
    "method.request.path.run_id" = true
  }
}

resource "aws_api_gateway_method" "portal_options_receipt_pdf" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.portal_receipt_pdf.id
  http_method   = "OPTIONS"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "portal_options_runs" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_runs.id
  http_method             = aws_api_gateway_method.portal_options_runs.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_get_runs" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_runs.id
  http_method             = aws_api_gateway_method.portal_get_runs.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_options_receipt" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_receipt.id
  http_method             = aws_api_gateway_method.portal_options_receipt.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_get_receipt" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_receipt.id
  http_method             = aws_api_gateway_method.portal_get_receipt.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_get_receipt_pdf" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_receipt_pdf.id
  http_method             = aws_api_gateway_method.portal_get_receipt_pdf.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}

resource "aws_api_gateway_integration" "portal_options_receipt_pdf" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.portal_receipt_pdf.id
  http_method             = aws_api_gateway_method.portal_options_receipt_pdf.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.portal.invoke_arn
}
