# IAM role for Lambda execution
resource "aws_iam_role" "device_health_lambda" {
  name = "${var.project_name}-device-health-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

# Basic Lambda execution policy (CloudWatch Logs)
resource "aws_iam_role_policy_attachment" "device_health_lambda_basic" {
  role       = aws_iam_role.device_health_lambda.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# Custom policy: DynamoDB read + S3 audit write
resource "aws_iam_role_policy" "device_health_lambda_data" {
  name = "${var.project_name}-device-health-data-access"
  role = aws_iam_role.device_health_lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:Query",
          "dynamodb:Scan",
          "dynamodb:BatchGetItem"
        ]
        Resource = [
          aws_dynamodb_table.devices.arn,
          "${aws_dynamodb_table.devices.arn}/index/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:PutObjectRetention"
        ]
        Resource = "${aws_s3_bucket.audit.arn}/*"
      }
    ]
  })
}

# Package the Lambda source
data "archive_file" "device_health_zip" {
  type        = "zip"
  source_dir  = "${path.module}/../../lambda/device_health"
  output_path = "${path.module}/device_health.zip"
  excludes    = ["__pycache__", "*.pyc"]
}

# CloudWatch Log Group with retention
resource "aws_cloudwatch_log_group" "device_health" {
  name              = "/aws/lambda/${var.project_name}-device-health"
  retention_in_days = 14
}

# The Lambda function
resource "aws_lambda_function" "device_health" {
  function_name    = "${var.project_name}-device-health"
  role             = aws_iam_role.device_health_lambda.arn
  handler          = "handler.lambda_handler"
  runtime          = var.lambda_runtime
  architectures    = [var.lambda_architecture]
  filename         = data.archive_file.device_health_zip.output_path
  source_code_hash = data.archive_file.device_health_zip.output_base64sha256

  timeout     = 10
  memory_size = 256

  environment {
    variables = {
      DEVICES_TABLE = aws_dynamodb_table.devices.name
      AUDIT_BUCKET  = aws_s3_bucket.audit.id
      LOG_LEVEL     = "INFO"
    }
  }

  depends_on = [
    aws_iam_role_policy_attachment.device_health_lambda_basic,
    aws_cloudwatch_log_group.device_health,
  ]

  tags = {
    Name = "${var.project_name}-device-health"
  }
}
