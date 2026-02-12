# Azure FinOps Audit — Backend API

Runs **real audits** from the website. No client installation. User grants permissions only.

## Setup

### 1. Azure AD App Registration

1. Azure Portal → Microsoft Entra ID → App registrations → New registration
2. Name: `finops-audit-web`
3. Supported account types: "Accounts in any organizational directory"
4. Redirect URI: `Web` → `http://localhost:8000/api/auth/callback` (for local) or your production URL
5. Create **Client secret** (Certificates & secrets)
6. API permissions → Add → Microsoft APIs → **Azure Service Management** → Delegated → **user_impersonation**
7. Grant admin consent (if required by org)

### 2. Environment Variables

```bash
export AZURE_CLIENT_ID=<your-app-client-id>
export AZURE_CLIENT_SECRET=<your-app-client-secret>
export AZURE_TENANT_ID=<your-tenant-id>
export REDIRECT_URI=http://localhost:8000/api/auth/callback
export AUDIT_OUTPUT_DIR=/tmp/finops_audits
```

### 3. Run

```bash
cd Azure_Finance_Auditor
./backend/run_server.sh
```

Open **http://localhost:8000**

## Flow

1. User clicks **Connect to Azure** → redirects to Microsoft login
2. User signs in, grants Reader + Cost Management Reader
3. Redirect to `/run.html?auth_id=xxx`
4. User enters passphrase, clicks **Run Audit**
5. Backend runs discovery with user's token (Azure REST API)
6. Results encrypted, saved, downloadable

## Deploy to Azure

- Azure App Service (Python)
- Azure Container Apps
- Azure Functions (with custom handler)

Set env vars in app configuration. Update REDIRECT_URI to production URL.
