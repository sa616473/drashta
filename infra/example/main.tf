# example/main.tf — drop this in your own repo and run terraform apply

module "drashta" {
  source = "../modules/aws"

  drashta_api_key       = var.drashta_api_key
  aws_region            = "us-east-1"
  environment           = "production"
  retention_days        = 2555
  alert_email           = "sa616473aws@gmail.com"
  policy_min_confidence = 0.80
  policy_max_skip_rate  = 0.05

  portal_cors_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://drashta-97619.web.app",
    "https://drashta-97619.firebaseapp.com",
  ]

  tags = {
    Team       = "platform"
    CostCentre = "ai-compliance"
  }
}

output "ingest_endpoint" {
  value = module.drashta.ingest_endpoint
}

output "receipt_endpoint" {
  value = module.drashta.receipt_endpoint
}

output "portal_api_base_url" {
  value = module.drashta.portal_api_base_url
}

variable "drashta_api_key" {
  type      = string
  sensitive = true
}
