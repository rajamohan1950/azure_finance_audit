#!/bin/bash
# Run backend API locally. Requires Azure AD app registration for OAuth.

cd "$(dirname "$0")/.."

echo "Starting Azure FinOps Audit Backend..."
echo ""
echo "For OAuth to work, set:"
echo "  export AZURE_CLIENT_ID=your-app-id"
echo "  export AZURE_CLIENT_SECRET=your-app-secret"
echo "  export AZURE_TENANT_ID=your-tenant-id"
echo "  export REDIRECT_URI=http://localhost:8000/api/auth/callback"
echo ""
echo "Without these, Connect to Azure will show config page."
echo ""

pip install -q -r backend/requirements.txt -r azure_finops_audit/requirements.txt 2>/dev/null || true

mkdir -p /tmp/finops_audits
export AUDIT_OUTPUT_DIR=/tmp/finops_audits

uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
