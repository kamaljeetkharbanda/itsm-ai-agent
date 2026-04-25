terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.70"
    }
  }
}

provider "aws" {
  region  = var.aws_region
  profile = var.aws_profile

  default_tags {
    tags = {
      Project     = "fleet-guardian"
      Environment = var.environment
      ManagedBy   = "terraform"
      Phase       = "1A.5"
      Component   = "mcp-server"
    }
  }
}

# Data source: pull AWS account ID for ECR URL construction
data "aws_caller_identity" "current" {}
