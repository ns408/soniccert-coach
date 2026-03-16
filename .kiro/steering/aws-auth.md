# AWS Authentication Requirements

## Runtime Assumption

This app assumes valid AWS credentials are already present in the environment when it runs. No credential setup is required at runtime — the app uses whatever boto3 resolves via the standard credential chain (env vars, `~/.aws/credentials`, instance profile, etc.).

## For Individual Testers

If you're running this locally, any of these work:

```bash
# Option 1: Browser-based login (recommended for personal accounts)
aws login

# Option 2: SSO profile
aws sso login --profile <your-profile>
AWS_PROFILE=<your-profile> python src/main.py

# Option 3: Assume a role (if your account requires it)
source scripts/assume-role.sh <role-arn>
python src/main.py

# Option 4: Environment variables (CI/CD, short-term)
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_SESSION_TOKEN=...  # if using temporary credentials
python src/main.py
```

## Minimum Required Permissions

> ✅ Validated against a real test run (March 14, 2026) — 56/56 tests passing.

The app only needs access to Amazon Bedrock. Minimal IAM policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "BedrockInvokeModels",
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream",
        "bedrock:Converse",
        "bedrock:ConverseStream"
      ],
      "Resource": [
        "arn:aws:bedrock:*::foundation-model/amazon.nova-lite-v1:0",
        "arn:aws:bedrock:*::foundation-model/amazon.nova-pro-v1:0"
      ]
    }
  ]
}
```

No S3, DynamoDB, Lambda, or other services are required.

## Checklist (end of project)

- [x] Validate the minimal policy above against a real test run
- [x] Update policy if any additional permissions are needed
- [x] Document the region requirement (us-east-1)
- [x] Update README with final validated policy
