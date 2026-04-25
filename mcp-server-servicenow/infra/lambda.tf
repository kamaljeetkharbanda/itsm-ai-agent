locals {
  image_uri = "${aws_ecr_repository.servicenow_mcp.repository_url}:${var.image_tag}"
}

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.project_name}-servicenow-mcp"
  retention_in_days = 14
}

resource "aws_lambda_function" "servicenow_mcp" {
  function_name = "${var.project_name}-servicenow-mcp"
  role          = aws_iam_role.servicenow_mcp_lambda.arn
  package_type  = "Image"
  image_uri     = local.image_uri
  architectures = ["arm64"]

  timeout     = 30
  memory_size = 1024

  environment {
    variables = {
      # Upstream community package config (SERVICENOW_*)
      SERVICENOW_INSTANCE_URL = var.servicenow_instance_url
      SERVICENOW_AUTH_TYPE    = var.servicenow_auth_type
      SERVICENOW_USERNAME     = var.servicenow_username
      SERVICENOW_PASSWORD     = var.servicenow_password
      SERVICENOW_TIMEOUT      = "30"

      # Wrapper-level config (FLEET_GUARDIAN_*)
      FLEET_GUARDIAN_ENVIRONMENT = var.environment
      FLEET_GUARDIAN_LOG_LEVEL   = "INFO"
      FLEET_GUARDIAN_ENABLE_XRAY = "true"
    }
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [aws_cloudwatch_log_group.lambda]
}

# API Gateway HTTP API in front
resource "aws_apigatewayv2_api" "servicenow_mcp" {
  name          = "${var.project_name}-servicenow-mcp-api"
  protocol_type = "HTTP"
  description   = "Fleet Guardian ServiceNow MCP HTTP API"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET", "POST", "OPTIONS"]
    allow_headers = ["content-type", "authorization", "x-amz-date", "x-amz-security-token", "mcp-session-id"]
    max_age       = 86400
  }
}

resource "aws_apigatewayv2_integration" "lambda" {
  api_id                 = aws_apigatewayv2_api.servicenow_mcp.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.servicenow_mcp.invoke_arn
  integration_method     = "POST"
  payload_format_version = "2.0"
  timeout_milliseconds   = 29000
}

resource "aws_apigatewayv2_route" "default" {
  api_id             = aws_apigatewayv2_api.servicenow_mcp.id
  route_key          = "$default"
  target             = "integrations/${aws_apigatewayv2_integration.lambda.id}"
  authorization_type = "AWS_IAM"
}

resource "aws_apigatewayv2_route" "health" {
  api_id             = aws_apigatewayv2_api.servicenow_mcp.id
  route_key          = "GET /health"
  target             = "integrations/${aws_apigatewayv2_integration.lambda.id}"
  authorization_type = "NONE"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.servicenow_mcp.id
  name        = "$default"
  auto_deploy = true

  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.apigw.arn
    format = jsonencode({
      requestId    = "$context.requestId"
      requestTime  = "$context.requestTime"
      httpMethod   = "$context.httpMethod"
      routeKey     = "$context.routeKey"
      status       = "$context.status"
      sourceIp     = "$context.identity.sourceIp"
      errorMessage = "$context.error.message"
    })
  }

  default_route_settings {
    throttling_burst_limit = 100
    throttling_rate_limit  = 200
  }
}

resource "aws_cloudwatch_log_group" "apigw" {
  name              = "/aws/apigateway/${var.project_name}-servicenow-mcp"
  retention_in_days = 14
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.servicenow_mcp.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.servicenow_mcp.execution_arn}/*/*"
}
