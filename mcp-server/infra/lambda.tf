locals {
  image_uri = "${aws_ecr_repository.mcp_server.repository_url}:${var.image_tag}"
}

# CloudWatch log group with retention (avoid Lambda's default no-retention behavior)
resource "aws_cloudwatch_log_group" "mcp_lambda" {
  name              = "/aws/lambda/${var.project_name}-mcp-server"
  retention_in_days = 14
}

# The Lambda function (container-based)
resource "aws_lambda_function" "mcp_server" {
  function_name = "${var.project_name}-mcp-server"
  role          = aws_iam_role.mcp_lambda.arn
  package_type  = "Image"
  image_uri     = local.image_uri
  architectures = ["arm64"]

  timeout     = 30
  memory_size = 1024

  environment {
    variables = {
      FLEET_GUARDIAN_API_URL     = var.phase1a_api_url
      FLEET_GUARDIAN_API_KEY     = var.phase1a_api_key
      FLEET_GUARDIAN_ENVIRONMENT = var.environment
      FLEET_GUARDIAN_LOG_LEVEL   = "INFO"
      FLEET_GUARDIAN_ENABLE_XRAY = "true"
    }
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [
    aws_cloudwatch_log_group.mcp_lambda,
  ]

  tags = {
    Name = "${var.project_name}-mcp-server"
  }
}

# API Gateway HTTP API in front of the Lambda
resource "aws_apigatewayv2_api" "mcp" {
  name          = "${var.project_name}-mcp-api"
  protocol_type = "HTTP"
  description   = "Fleet Guardian MCP Server HTTP API"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET", "POST", "OPTIONS"]
    allow_headers = ["content-type", "authorization", "x-amz-date", "x-amz-security-token", "mcp-session-id"]
    max_age       = 86400
  }
}

# Lambda integration (proxy)
resource "aws_apigatewayv2_integration" "mcp_lambda" {
  api_id                 = aws_apigatewayv2_api.mcp.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.mcp_server.invoke_arn
  integration_method     = "POST"
  payload_format_version = "2.0"
  timeout_milliseconds   = 29000  # API Gateway HTTP API max
}

# Catch-all route - any path/method goes to Lambda
resource "aws_apigatewayv2_route" "default" {
  api_id             = aws_apigatewayv2_api.mcp.id
  route_key          = "$default"
  target             = "integrations/${aws_apigatewayv2_integration.mcp_lambda.id}"
  authorization_type = "AWS_IAM"
}

# Public health endpoint (no auth) - for liveness checks
resource "aws_apigatewayv2_route" "health" {
  api_id             = aws_apigatewayv2_api.mcp.id
  route_key          = "GET /health"
  target             = "integrations/${aws_apigatewayv2_integration.mcp_lambda.id}"
  authorization_type = "NONE"
}

# Default stage with auto-deploy and access logs
resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.mcp.id
  name        = "$default"
  auto_deploy = true

  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.mcp_apigw.arn
    format = jsonencode({
      requestId      = "$context.requestId"
      requestTime    = "$context.requestTime"
      httpMethod     = "$context.httpMethod"
      routeKey       = "$context.routeKey"
      status         = "$context.status"
      responseLength = "$context.responseLength"
      sourceIp       = "$context.identity.sourceIp"
      userAgent      = "$context.identity.userAgent"
      errorMessage   = "$context.error.message"
    })
  }

  default_route_settings {
    throttling_burst_limit = 100
    throttling_rate_limit  = 200
  }
}

# Access log group
resource "aws_cloudwatch_log_group" "mcp_apigw" {
  name              = "/aws/apigateway/${var.project_name}-mcp"
  retention_in_days = 14
}

# Permission for API Gateway to invoke Lambda
resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.mcp_server.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.mcp.execution_arn}/*/*"
}
