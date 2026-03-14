#!/bin/bash
# Assume the SonicCert Coach IAM role before running the app.
# Usage: source scripts/assume-role.sh [role-arn]
#
# NOTE: Must be sourced (not executed) so exports persist in your shell:
#   source scripts/assume-role.sh
#   . scripts/assume-role.sh

# TODO: Replace with actual role ARN once the role is created
DEFAULT_ROLE_ARN="arn:aws:iam::<account-id>:role/<role-name>"

ROLE_ARN="${1:-$DEFAULT_ROLE_ARN}"

if [[ "$ROLE_ARN" == *"<account-id>"* || "$ROLE_ARN" == *"<role-name>"* ]]; then
    echo "❌ Role ARN not configured yet."
    echo "   Edit scripts/assume-role.sh and set DEFAULT_ROLE_ARN, or pass it as an argument:"
    echo "   source scripts/assume-role.sh arn:aws:iam::123456789012:role/soniccert-role"
    return 1 2>/dev/null || exit 1
fi

echo "🔐 Assuming role: $ROLE_ARN"

CREDS=$(aws sts assume-role \
    --role-arn "$ROLE_ARN" \
    --role-session-name soniccert-session \
    --query 'Credentials.[AccessKeyId,SecretAccessKey,SessionToken]' \
    --output text)

if [ $? -ne 0 ]; then
    echo "❌ Failed to assume role. Make sure you're logged in first: aws login"
    return 1 2>/dev/null || exit 1
fi

export AWS_ACCESS_KEY_ID=$(echo "$CREDS" | awk '{print $1}')
export AWS_SECRET_ACCESS_KEY=$(echo "$CREDS" | awk '{print $2}')
export AWS_SESSION_TOKEN=$(echo "$CREDS" | awk '{print $3}')

echo "✅ Role assumed. Credentials exported to current shell."
echo "   Run the app: python src/main.py"
