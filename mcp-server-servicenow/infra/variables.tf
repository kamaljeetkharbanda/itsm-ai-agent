variable "aws_profile" {
  type    = string
  default = "default"
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "project_name" {
  type    = string
  default = "fleet-guardian"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "image_tag" {
  description = "ECR image tag to deploy. Bump when rolling out new code."
  type        = string
  default     = "latest"
}

# ServiceNow connection - passed in at terraform apply time
variable "servicenow_instance_url" {
  description = "ServiceNow instance URL (e.g. https://dev187408.service-now.com)"
  type        = string
}

variable "servicenow_username" {
  description = "ServiceNow username (typically 'admin' for PDI)"
  type        = string
}

variable "servicenow_password" {
  description = "ServiceNow password (sensitive)"
  type        = string
  sensitive   = true
}

variable "servicenow_auth_type" {
  description = "ServiceNow auth type. Phase 1B supports basic only."
  type        = string
  default     = "basic"
  validation {
    condition     = var.servicenow_auth_type == "basic"
    error_message = "Phase 1B supports basic auth only. OAuth comes in Phase 1C."
  }
}
