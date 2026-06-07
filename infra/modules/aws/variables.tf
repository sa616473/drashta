# variables.tf — all inputs the customer configures in their terraform.tfvars

variable "drashta_api_key" {
  description = "Your Drashta API key from drashta.dev — used to validate ingest requests"
  type        = string
  sensitive   = true
}

variable "aws_region" {
  description = "AWS region to deploy into — receipts never leave this region"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment tag applied to all resources"
  type        = string
  default     = "production"
}

variable "retention_days" {
  description = "How long to retain receipts in S3 before moving to Glacier (seconds for Object Lock)"
  type        = number
  default     = 2555  # 7 years — FCA / SOC 2 / HIPAA safe default
}

variable "alert_email" {
  description = "Email address for policy violation alerts"
  type        = string
  default     = ""
}

variable "policy_min_confidence" {
  description = "Alert when LLM confidence drops below this threshold"
  type        = number
  default     = 0.80
}

variable "policy_max_skip_rate" {
  description = "Alert when skip rate across a run exceeds this threshold"
  type        = number
  default     = 0.05
}

variable "tags" {
  description = "Additional tags applied to all resources"
  type        = map(string)
  default     = {}
}

variable "firebase_project_id" {
  description = "Firebase project ID for portal ID token verification"
  type        = string
  default     = "drashta-97619"
}

variable "portal_cors_origins" {
  description = "Allowed CORS origins for portal API (Firebase Hosting + local dev)"
  type        = list(string)
  default     = ["http://localhost:3000", "http://127.0.0.1:3000"]
}
