output "api_invoke_url" {
  description = "API Gateway invoke URL (use this base URL with x-api-key header)"
  value       = aws_api_gateway_stage.prod.invoke_url
}

output "api_key_id" {
  description = "API Gateway API key ID (use get-api-key --include-value to retrieve secret)"
  value       = aws_api_gateway_api_key.fleet_guardian.id
}

output "devices_table_name" {
  description = "DynamoDB devices table name"
  value       = aws_dynamodb_table.devices.name
}

output "devices_table_arn" {
  description = "DynamoDB devices table ARN"
  value       = aws_dynamodb_table.devices.arn
}

output "audit_bucket_name" {
  description = "S3 audit bucket name"
  value       = aws_s3_bucket.audit.id
}

output "lambda_function_name" {
  description = "Device Health Lambda function name"
  value       = aws_lambda_function.device_health.function_name
}

output "cloudwatch_log_group" {
  description = "CloudWatch log group for Lambda"
  value       = aws_cloudwatch_log_group.device_health.name
}
