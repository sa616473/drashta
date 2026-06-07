# api_gateway.tf — the HTTPS ingest endpoint
# This is the only surface exposed to the internet.
# Every SDK event POST lands here first.

# ---------------------------------------------------------------------------
# REST API
# ---------------------------------------------------------------------------

resource "aws_api_gateway_rest_api" "drashta_ingest" {
  name        = "drashta-ingest-${var.environment}"
  description = "Drashta ingest endpoint — receives sealed agent run receipts from the SDK"

  endpoint_configuration {
    types = ["REGIONAL"]
  }

  # PDF receipts only — */* base64-encodes all JSON POST bodies before Lambda.
  binary_media_types = ["application/pdf"]

  tags = merge(var.tags, {
    Name        = "drashta-ingest"
    Environment = var.environment
    ManagedBy   = "drashta"
  })
}

# ---------------------------------------------------------------------------
# /v1 resource
# ---------------------------------------------------------------------------

resource "aws_api_gateway_resource" "v1" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_rest_api.drashta_ingest.root_resource_id
  path_part   = "v1"
}

# ---------------------------------------------------------------------------
# /v1/events resource
# ---------------------------------------------------------------------------

resource "aws_api_gateway_resource" "events" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  parent_id   = aws_api_gateway_resource.v1.id
  path_part   = "events"
}

# ---------------------------------------------------------------------------
# POST /v1/events — the ingest method
# ---------------------------------------------------------------------------

resource "aws_api_gateway_method" "post_events" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id   = aws_api_gateway_resource.events.id
  http_method   = "POST"
  authorization = "CUSTOM"
  authorizer_id = aws_api_gateway_authorizer.api_key_auth.id

  request_validator_id = aws_api_gateway_request_validator.body_validator.id

  request_parameters = {
    "method.request.header.X-Drashta-Key" = false
  }

  request_models = {
    "application/json" = aws_api_gateway_model.event_payload.name
  }
}

# ---------------------------------------------------------------------------
# Request validator — enforces schema before Lambda is invoked
# Malformed payloads are rejected at the gateway, never reach Lambda
# ---------------------------------------------------------------------------

resource "aws_api_gateway_request_validator" "body_validator" {
  rest_api_id                 = aws_api_gateway_rest_api.drashta_ingest.id
  name                        = "body-validator"
  validate_request_body       = true
  validate_request_parameters = false
}

# ---------------------------------------------------------------------------
# JSON schema — the contract every SDK payload must match
# ---------------------------------------------------------------------------

resource "aws_api_gateway_model" "event_payload" {
  rest_api_id  = aws_api_gateway_rest_api.drashta_ingest.id
  name         = "EventPayload"
  content_type = "application/json"

  schema = jsonencode({
    "$schema" = "http://json-schema.org/draft-04/schema#"
    type      = "object"
    required  = ["run_id", "agent", "steps", "sealed_at"]
    properties = {
      run_id    = { type = "string", minLength = 8, maxLength = 64 }
      agent     = { type = "string", minLength = 1, maxLength = 128 }
      sealed_at = { type = "number" }
      steps = {
        type     = "array"
        minItems = 0
        maxItems = 500
        items = {
          type     = "object"
          required = ["id", "tool", "started_at", "hash"]
          properties = {
            id          = { type = "string" }
            tool        = { type = "string" }
            started_at  = { type = "number" }
            hash        = { type = "string", minLength = 64, maxLength = 64 }
            prev_hash   = { type = "string" }
            inputs      = { type = "object" }
            output      = { type = "object" }
            duration_ms = { type = "integer" }
            error       = { type = "string" }
          }
        }
      }
    }
  })
}

# ---------------------------------------------------------------------------
# Lambda authorizer — validates the Bearer token (Drashta API key)
# Runs before the ingest Lambda — unauthorized requests cost nothing
# ---------------------------------------------------------------------------

resource "aws_api_gateway_authorizer" "api_key_auth" {
  rest_api_id                      = aws_api_gateway_rest_api.drashta_ingest.id
  name                             = "drashta-api-key-authorizer-v3"
  authorizer_uri                   = aws_lambda_function.authorizer.invoke_arn
  authorizer_credentials           = aws_iam_role.api_gateway_authorizer.arn
  type                             = "TOKEN"
  # Do not use Authorization — REST API parses it as SigV4 before custom authorizers run.
  identity_source                  = "method.request.header.X-Drashta-Key"
  authorizer_result_ttl_in_seconds = 300
}

# ---------------------------------------------------------------------------
# Lambda integration — forwards validated requests to the ingest Lambda
# ---------------------------------------------------------------------------

resource "aws_api_gateway_integration" "lambda_ingest" {
  rest_api_id             = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id             = aws_api_gateway_resource.events.id
  http_method             = aws_api_gateway_method.post_events.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.ingest.invoke_arn
}

# ---------------------------------------------------------------------------
# Method response — 200 and 4xx shapes
# ---------------------------------------------------------------------------

resource "aws_api_gateway_method_response" "response_200" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id = aws_api_gateway_resource.events.id
  http_method = aws_api_gateway_method.post_events.http_method
  status_code = "200"

  response_models = {
    "application/json" = "Empty"
  }
}

resource "aws_api_gateway_method_response" "response_400" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id = aws_api_gateway_resource.events.id
  http_method = aws_api_gateway_method.post_events.http_method
  status_code = "400"
}

resource "aws_api_gateway_method_response" "response_401" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  resource_id = aws_api_gateway_resource.events.id
  http_method = aws_api_gateway_method.post_events.http_method
  status_code = "401"
}

# ---------------------------------------------------------------------------
# Deployment + stage
# ---------------------------------------------------------------------------

resource "aws_api_gateway_deployment" "drashta" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id

  # force redeploy when any method or integration changes
  triggers = {
    redeployment = sha1(jsonencode([
      aws_api_gateway_rest_api.drashta_ingest.id,
      aws_api_gateway_rest_api.drashta_ingest.binary_media_types,
      aws_api_gateway_resource.events.id,
      aws_api_gateway_resource.runs.id,
      aws_api_gateway_resource.run_id.id,
      aws_api_gateway_resource.receipt.id,
      aws_api_gateway_resource.receipt_pdf.id,
      aws_api_gateway_method.post_events.id,
      aws_api_gateway_method.post_events.request_parameters,
      aws_api_gateway_method.get_receipt.id,
      aws_api_gateway_method.get_receipt.request_parameters,
      aws_api_gateway_method.get_receipt_pdf.id,
      aws_api_gateway_method.get_receipt_pdf.request_parameters,
      aws_api_gateway_authorizer.api_key_auth.id,
      aws_api_gateway_authorizer.api_key_auth.identity_source,
      aws_api_gateway_integration.lambda_ingest.id,
      aws_api_gateway_integration.lambda_receipt.id,
      aws_api_gateway_integration.lambda_receipt_pdf.id,
      aws_api_gateway_model.event_payload.schema,
      aws_api_gateway_resource.portal.id,
      aws_api_gateway_resource.portal_api_keys.id,
      aws_api_gateway_resource.portal_api_key_id.id,
      aws_api_gateway_method.portal_get_keys.authorization,
      aws_api_gateway_method.portal_post_keys.authorization,
      aws_api_gateway_method.portal_delete_key.authorization,
      aws_api_gateway_method.portal_options_keys.authorization,
      aws_api_gateway_method.portal_options_key_id.authorization,
      aws_api_gateway_integration.portal_get_keys.id,
      aws_api_gateway_integration.portal_post_keys.id,
      aws_api_gateway_integration.portal_delete_key.id,
      aws_api_gateway_integration.portal_options_keys.id,
      aws_api_gateway_integration.portal_options_key_id.id,
      aws_api_gateway_resource.portal_runs.id,
      aws_api_gateway_resource.portal_run_id.id,
      aws_api_gateway_resource.portal_receipt.id,
      aws_api_gateway_resource.portal_receipt_pdf.id,
      aws_api_gateway_method.portal_get_runs.authorization,
      aws_api_gateway_method.portal_get_receipt.authorization,
      aws_api_gateway_method.portal_get_receipt_pdf.authorization,
      aws_api_gateway_method.portal_options_runs.authorization,
      aws_api_gateway_method.portal_options_receipt.authorization,
      aws_api_gateway_method.portal_options_receipt_pdf.authorization,
      aws_api_gateway_integration.portal_get_runs.id,
      aws_api_gateway_integration.portal_get_receipt.id,
      aws_api_gateway_integration.portal_get_receipt_pdf.id,
      aws_api_gateway_integration.portal_options_runs.id,
      aws_api_gateway_integration.portal_options_receipt.id,
      aws_api_gateway_integration.portal_options_receipt_pdf.id,
    ]))
  }

  lifecycle {
    create_before_destroy = true
  }

  depends_on = [
    aws_api_gateway_method.post_events,
    aws_api_gateway_integration.lambda_ingest,
    aws_api_gateway_method.get_receipt,
    aws_api_gateway_method.get_receipt_pdf,
    aws_api_gateway_integration.lambda_receipt,
    aws_api_gateway_integration.lambda_receipt_pdf,
    aws_api_gateway_integration.portal_get_keys,
    aws_api_gateway_integration.portal_post_keys,
    aws_api_gateway_integration.portal_delete_key,
    aws_api_gateway_integration.portal_options_keys,
    aws_api_gateway_integration.portal_options_key_id,
    aws_api_gateway_integration.portal_get_runs,
    aws_api_gateway_integration.portal_get_receipt,
    aws_api_gateway_integration.portal_get_receipt_pdf,
    aws_api_gateway_integration.portal_options_runs,
    aws_api_gateway_integration.portal_options_receipt,
    aws_api_gateway_integration.portal_options_receipt_pdf,
  ]
}

resource "aws_api_gateway_stage" "v1" {
  rest_api_id   = aws_api_gateway_rest_api.drashta_ingest.id
  deployment_id = aws_api_gateway_deployment.drashta.id
  stage_name    = "v1"

  # structured access logs → CloudWatch
  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.api_gateway.arn
    format = jsonencode({
      requestId      = "$context.requestId"
      ip             = "$context.identity.sourceIp"
      requestTime    = "$context.requestTime"
      httpMethod     = "$context.httpMethod"
      resourcePath     = "$context.resourcePath"
      status         = "$context.status"
      responseLength = "$context.responseLength"
      integrationError = "$context.integrationErrorMessage"
    })
  }
    depends_on = [
    aws_api_gateway_account.this,
    aws_cloudwatch_log_group.api_gateway,
  ]

  tags = merge(var.tags, { ManagedBy = "drashta" })
}
# REST API stage throttling — default_route_settings is only for HTTP API v2
resource "aws_api_gateway_method_settings" "stage_throttling" {
  rest_api_id = aws_api_gateway_rest_api.drashta_ingest.id
  stage_name  = aws_api_gateway_stage.v1.stage_name
  method_path = "*/*"
  settings {
    throttling_rate_limit  = 100
    throttling_burst_limit = 200
  }
}
# ---------------------------------------------------------------------------
# Usage plan + API key for rate limiting
# ---------------------------------------------------------------------------

resource "aws_api_gateway_usage_plan" "drashta" {
  name = "drashta-usage-plan-${var.environment}"

  api_stages {
    api_id = aws_api_gateway_rest_api.drashta_ingest.id
    stage  = aws_api_gateway_stage.v1.stage_name
  }

  throttle_settings {
    rate_limit  = 100
    burst_limit = 200
  }

  quota_settings {
    limit  = 1000000   # 1M requests per month — plenty for MVP
    period = "MONTH"
  }
}

# ---------------------------------------------------------------------------
# CloudWatch log group for API Gateway access logs
# ---------------------------------------------------------------------------

resource "aws_cloudwatch_log_group" "api_gateway" {
  name              = "/aws/apigateway/drashta-ingest-${var.environment}"
  retention_in_days = 30
  tags              = merge(var.tags, { ManagedBy = "drashta" })
}

# ---------------------------------------------------------------------------
# Lambda permission — allows API Gateway to invoke the ingest Lambda
# ---------------------------------------------------------------------------

resource "aws_lambda_permission" "api_gateway_ingest" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.ingest.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.drashta_ingest.execution_arn}/*/*"
}

resource "aws_lambda_permission" "api_gateway_authorizer" {
  statement_id  = "AllowAPIGatewayInvokeAuthorizer"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.authorizer.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.drashta_ingest.execution_arn}/authorizers/*"
}
