output "ecr_repository_url" {
  description = "ECR repository URL - push images here before terraform apply"
  value       = aws_ecr_repository.mcp_server.repository_url
}

output "ecr_repository_name" {
  description = "ECR repository name"
  value       = aws_ecr_repository.mcp_server.name
}

output "lambda_function_name" {
  description = "MCP Lambda function name"
  value       = aws_lambda_function.mcp_server.function_name
}

output "lambda_function_arn" {
  description = "MCP Lambda ARN"
  value       = aws_lambda_function.mcp_server.arn
}

output "api_gateway_invoke_url" {
  description = "API Gateway base URL - MCP endpoint at this URL + /mcp"
  value       = aws_apigatewayv2_api.mcp.api_endpoint
}

output "mcp_endpoint_url" {
  description = "Full MCP endpoint (POST here for Streamable HTTP)"
  value       = "${aws_apigatewayv2_api.mcp.api_endpoint}/mcp"
}

output "health_endpoint_url" {
  description = "Public health check endpoint"
  value       = "${aws_apigatewayv2_api.mcp.api_endpoint}/health"
}

output "log_group_lambda" {
  description = "CloudWatch log group for the MCP Lambda"
  value       = aws_cloudwatch_log_group.mcp_lambda.name
}

output "log_group_apigw" {
  description = "CloudWatch log group for API Gateway access logs"
  value       = aws_cloudwatch_log_group.mcp_apigw.name
}

output "dashboard_url" {
  description = "CloudWatch dashboard URL"
  value       = "https://console.aws.amazon.com/cloudwatch/home?region=${var.aws_region}#dashboards:name=${aws_cloudwatch_dashboard.mcp.dashboard_name}"
}
