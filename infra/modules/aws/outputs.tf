# outputs.tf — values the customer needs after terraform apply

output "ingest_endpoint" {
  description = "The HTTPS endpoint the Drashta SDK sends events to"
  value       = "https://${aws_api_gateway_rest_api.drashta_ingest.id}.execute-api.${var.aws_region}.amazonaws.com/${aws_api_gateway_stage.v1.stage_name}${aws_api_gateway_resource.events.path}"
}

output "receipt_endpoint" {
  description = "Base URL for receipt API — append /{run_id}/receipt or /{run_id}/receipt.pdf"
  value       = "https://${aws_api_gateway_rest_api.drashta_ingest.id}.execute-api.${var.aws_region}.amazonaws.com/${aws_api_gateway_stage.v1.stage_name}${aws_api_gateway_resource.runs.path}"
}

output "portal_api_base_url" {
  description = "Firebase-authenticated portal API (api-keys) — stage + /v1/portal path"
  value       = "https://${aws_api_gateway_rest_api.drashta_ingest.id}.execute-api.${var.aws_region}.amazonaws.com/${aws_api_gateway_stage.v1.stage_name}${aws_api_gateway_resource.portal.path}"
}

output "receipt_bucket" {
  description = "S3 bucket storing all immutable receipts"
  value       = aws_s3_bucket.receipts.bucket
}

output "run_index_table" {
  description = "DynamoDB table name for the run index"
  value       = aws_dynamodb_table.run_index.name
}

output "kms_key_arn" {
  description = "KMS key ARN used to sign receipts — share with auditors for independent verification"
  value       = aws_kms_key.receipt_signing.arn
}

output "kms_key_alias" {
  description = "Human-readable KMS key alias"
  value       = aws_kms_alias.receipt_signing.name
}
