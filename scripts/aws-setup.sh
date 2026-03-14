#!/bin/bash
# AWS SSO Setup for SonicCert Coach

set -e

echo "🔐 AWS SSO Setup for SonicCert Coach"
echo ""
echo "This script will configure AWS SSO (IAM Identity Center) authentication."
echo "SSO is more secure than access keys - it uses temporary credentials."
echo ""

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo "❌ AWS CLI not found. Install it first:"
    echo "   https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html"
    exit 1
fi

echo "✓ AWS CLI found"
echo ""

# Check if SSO is already configured
if aws configure list-profiles | grep -q "soniccert"; then
    echo "✓ SSO profile 'soniccert' already exists"
    echo ""
    read -p "Reconfigure? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Skipping SSO configuration"
        exit 0
    fi
fi

echo "📋 You'll need:"
echo "  • Your AWS SSO start URL (e.g., https://your-org.awsapps.com/start)"
echo "  • SSO region (usually us-east-1)"
echo "  • Account ID and role name (from your admin)"
echo ""
read -p "Press Enter to continue..."
echo ""

# Configure SSO
echo "🔧 Configuring AWS SSO..."
aws configure sso --profile soniccert

echo ""
echo "✅ SSO configured!"
echo ""

# Test SSO login
echo "🧪 Testing SSO login..."
if aws sso login --profile soniccert; then
    echo "✓ SSO login successful"
else
    echo "❌ SSO login failed"
    exit 1
fi

echo ""

# Test Bedrock access
echo "🧪 Testing Bedrock access..."
if aws bedrock list-foundation-models --region us-east-1 --profile soniccert &> /dev/null; then
    echo "✓ Bedrock access confirmed"
else
    echo "⚠️  Bedrock access not available"
    echo ""
    echo "You need to:"
    echo "  1. Go to AWS Console → Bedrock"
    echo "  2. Request access to Amazon Nova Lite and Nova Pro models"
    echo "  3. Wait for approval (usually instant)"
fi

echo ""
echo "✅ AWS setup complete!"
echo ""
echo "💡 Usage:"
echo "  • Login: aws sso login --profile soniccert"
echo "  • Run app: AWS_PROFILE=soniccert python src/main.py"
echo "  • Or use: ./scripts/sso-login.sh"
