output "ecr_repository_url" {
  value = aws_ecr_repository.servicenow_mcp.repository_url
}

output "ecr_repository_name" {
  value = aws_ecr_repository.servicenow_mcp.name
}

output "lambda_function_name" {
  value = aws_lambda_function.servicenow_mcp.function_name
}

output "lambda_function_arn" {
  value = aws_lambda_function.servicenow_mcp.arn
}

output "api_gateway_invoke_url" {
  value = aws_apigatewayv2_api.servicenow_mcp.api_endpoint
}

output "mcp_endpoint_url" {
  value = "${aws_apigatewayv2_api.servicenow_mcp.api_endpoint}/mcp"
}

output "health_endpoint_url" {
  value = "${aws_apigatewayv2_api.servicenow_mcp.api_endpoint}/health"
}

output "log_group_lambda" {
  value = aws_cloudwatch_log_group.lambda.name
}

output "log_group_apigw" {
  value = aws_cloudwatch_log_group.apigw.name
}

output "dashboard_url" {
  value = "https://console.aws.amazon.com/cloudwatch/home?region=${var.aws_region}#dashboards:name=${aws_cloudwatch_dashboard.servicenow_mcp.dashboard_name}"
}
