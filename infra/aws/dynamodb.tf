resource "aws_dynamodb_table" "devices" {
  name         = "${var.project_name}-devices"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "serial_number"

  # Primary key attribute
  attribute {
    name = "serial_number"
    type = "S"
  }

  # GSI partition keys must be declared as attributes
  attribute {
    name = "assigned_to"
    type = "S"
  }

  attribute {
    name = "known_bad_batch_id"
    type = "S"
  }

  attribute {
    name = "assigned_office"
    type = "S"
  }

  # GSI: query devices by user email (repeat offender detection)
  global_secondary_index {
    name            = "by-user"
    hash_key        = "assigned_to"
    projection_type = "ALL"
  }

  # GSI: query devices by bad-batch id (sparse - only populated items appear)
  global_secondary_index {
    name            = "by-batch"
    hash_key        = "known_bad_batch_id"
    projection_type = "ALL"
  }

  # GSI: query devices by office for regional health reports
  global_secondary_index {
    name            = "by-office"
    hash_key        = "assigned_office"
    projection_type = "ALL"
  }

  # Point-in-time recovery for data protection
  point_in_time_recovery {
    enabled = true
  }

  # Server-side encryption with AWS-managed keys
  server_side_encryption {
    enabled = true
  }

  tags = {
    Name = "${var.project_name}-devices"
  }
}
