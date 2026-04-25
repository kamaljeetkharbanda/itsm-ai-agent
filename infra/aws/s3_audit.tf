resource "random_id" "audit_bucket_suffix" {
  byte_length = 4
}

resource "aws_s3_bucket" "audit" {
  bucket        = "${var.project_name}-audit-${random_id.audit_bucket_suffix.hex}"
  force_destroy = false

  # Object Lock MUST be enabled at creation time; cannot be enabled later
  object_lock_enabled = true

  tags = {
    Name    = "${var.project_name}-audit"
    Purpose = "stolen-device-audit-trail"
  }
}

# Compliance mode with 7-year retention for audit records
resource "aws_s3_bucket_object_lock_configuration" "audit" {
  bucket = aws_s3_bucket.audit.id

  rule {
    default_retention {
      mode  = "COMPLIANCE"
      years = 7
    }
  }
}

# Block all public access
resource "aws_s3_bucket_public_access_block" "audit" {
  bucket = aws_s3_bucket.audit.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Server-side encryption
resource "aws_s3_bucket_server_side_encryption_configuration" "audit" {
  bucket = aws_s3_bucket.audit.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Versioning (required for Object Lock)
resource "aws_s3_bucket_versioning" "audit" {
  bucket = aws_s3_bucket.audit.id
  versioning_configuration {
    status = "Enabled"
  }
}
