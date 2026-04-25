variable "aws_profile" {
  description = "AWS CLI profile to use"
  type        = string
  default     = "default"
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Project name prefix"
  type        = string
  default     = "fleet-guardian"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "image_tag" {
  description = "ECR image tag to deploy. Bump when rolling out new code."
  type        = string
  default     = "latest"
}

# Connection to Phase 1A - read from the upstream Terraform state
variable "phase1a_api_url" {
  description = "Phase 1A API Gateway invoke URL (output of phase 1A terraform)"
  type        = string
}

variable "phase1a_api_key" {
  description = "Phase 1A API key value (sensitive)"
  type        = string
  sensitive   = true
}
