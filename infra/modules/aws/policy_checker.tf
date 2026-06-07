# policy_checker.tf — the Lambda that fires on every new receipt
# Evaluates policy rules and sends SNS alerts when thresholds are crossed

data "archive_file" "policy_checker" {
  type        = "zip"
  output_path = "${path.module}/lambda/policy_checker.zip"
  source {
    content  = <<-PYTHON
import os
import json
import boto3

sns       = boto3.client("sns")
s3        = boto3.client("s3")
SNS_ARN   = os.environ.get("ALERT_SNS_ARN", "")
MIN_CONF  = float(os.environ.get("MIN_CONFIDENCE", "0.80"))
MAX_SKIP  = float(os.environ.get("MAX_SKIP_RATE", "0.05"))

def handler(event, context):
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key    = record["s3"]["object"]["key"]

        obj     = s3.get_object(Bucket=bucket, Key=key)
        receipt = json.loads(obj["Body"].read())

        violations = _check_policies(receipt)

        if violations and SNS_ARN:
            _send_alert(receipt, violations)

    return {"status": "ok"}


def _check_policies(receipt):
    violations = []
    steps      = receipt.get("steps", [])
    total      = len(steps)

    if total == 0:
        return violations

    # check confidence on decision steps
    for step in steps:
        output = step.get("output", {})
        if isinstance(output, dict):
            conf = output.get("confidence")
            if conf is not None and float(conf) < MIN_CONF:
                violations.append(
                    f"Low confidence on step '{step['tool']}': {conf:.0%} < {MIN_CONF:.0%} threshold"
                )

    # check skip rate
    skipped    = sum(1 for s in steps if s.get("inputs", {}).get("status") == "SKIPPED")
    skip_rate  = skipped / total if total > 0 else 0
    if skip_rate > MAX_SKIP:
        violations.append(
            f"High skip rate: {skip_rate:.0%} ({skipped}/{total} steps skipped) > {MAX_SKIP:.0%} threshold"
        )

    # check for any error steps
    errors = [s["tool"] for s in steps if s.get("error")]
    if errors:
        violations.append(f"Steps with errors: {', '.join(errors)}")

    return violations


def _send_alert(receipt, violations):
    run_id = receipt.get("run_id", "unknown")
    agent  = receipt.get("agent", "unknown")

    message = (
        f"Drashta policy alert\n\n"
        f"Run:   {run_id}\n"
        f"Agent: {agent}\n\n"
        f"Violations:\n" +
        "\n".join(f"  • {v}" for v in violations)
    )

    sns.publish(
        TopicArn = SNS_ARN,
        Subject  = f"[Drashta] Policy violation — {agent}",
        Message  = message,
    )
PYTHON
    filename = "handler.py"
  }
}

resource "aws_lambda_function" "policy_checker" {
  function_name    = "drashta-policy-checker-${var.environment}"
  filename         = data.archive_file.policy_checker.output_path
  source_code_hash = data.archive_file.policy_checker.output_base64sha256
  runtime          = "python3.12"
  handler          = "handler.handler"
  role             = aws_iam_role.lambda_ingest.arn
  timeout          = 30
  memory_size      = 256

  environment {
    variables = {
      ALERT_SNS_ARN  = var.alert_email != "" ? aws_sns_topic.alerts[0].arn : ""
      MIN_CONFIDENCE = tostring(var.policy_min_confidence)
      MAX_SKIP_RATE  = tostring(var.policy_max_skip_rate)
    }
  }

  tags = merge(var.tags, { ManagedBy = "drashta", Function = "policy-checker" })
}

resource "aws_lambda_permission" "s3_policy_checker" {
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.policy_checker.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.receipts.arn
}

resource "aws_cloudwatch_log_group" "policy_checker_lambda" {
  name              = "/aws/lambda/drashta-policy-checker-${var.environment}"
  retention_in_days = 30
  tags              = merge(var.tags, { ManagedBy = "drashta" })
}

# ---------------------------------------------------------------------------
# SNS — alert topic (only created if alert_email is set)
# ---------------------------------------------------------------------------

resource "aws_sns_topic" "alerts" {
  count = var.alert_email != "" ? 1 : 0
  name  = "drashta-alerts-${var.environment}"
  tags  = merge(var.tags, { ManagedBy = "drashta" })
}

resource "aws_sns_topic_subscription" "email_alert" {
  count     = var.alert_email != "" ? 1 : 0
  topic_arn = aws_sns_topic.alerts[0].arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# Allow policy checker Lambda to publish to SNS
resource "aws_iam_role_policy" "lambda_sns" {
  count = var.alert_email != "" ? 1 : 0
  name  = "drashta-lambda-sns-${var.environment}"
  role  = aws_iam_role.lambda_ingest.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "sns:Publish"
      Resource = aws_sns_topic.alerts[0].arn
    }]
  })
}
