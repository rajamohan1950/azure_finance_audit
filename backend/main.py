"""
Azure FinOps Audit - Backend API
OAuth + real audit execution. No client install.
"""

import os
import uuid
import secrets
from pathlib import Path
from typing import Optional
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import msal

# Add parent for azure_finops_audit
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

app = FastAPI(title="Azure FinOps Audit API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Token store: auth_id -> {access_token, expires_at}
# In production use Redis
_token_store: dict = {}
_job_store: dict = {}
_executor = ThreadPoolExecutor(max_workers=4)

# Config from env
CLIENT_ID = os.getenv("AZURE_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("AZURE_CLIENT_SECRET", "")
TENANT_ID = os.getenv("AZURE_TENANT_ID", "common")
REDIRECT_URI = os.getenv("REDIRECT_URI", "http://localhost:8000/api/auth/callback")
# Delegated: user signs in, we get token to call ARM on their behalf
SCOPE = ["https://management.azure.com/user_impersonation", "offline_access"]
OUTPUT_BASE = Path(os.getenv("AUDIT_OUTPUT_DIR", "/tmp/finops_audits"))


def _msal_app():
    return msal.ConfidentialClientApplication(
        CLIENT_ID,
        authority=f"https://login.microsoftonline.com/{TENANT_ID}",
        client_credential=CLIENT_SECRET,
    )


@app.get("/api/auth/login")
def auth_login(request: Request):
    """Redirect to Microsoft login. User grants Reader + Cost Management Reader."""
    if not CLIENT_ID or not CLIENT_SECRET:
        return RedirectResponse(url="/auth-config-missing.html", status_code=302)
    msal_app = _msal_app()
    auth_url = msal_app.get_authorization_request_url(
        scopes=SCOPE,
        redirect_uri=REDIRECT_URI,
        state=secrets.token_urlsafe(16),
    )
    return RedirectResponse(url=auth_url, status_code=302)


@app.get("/api/auth/callback")
def auth_callback(request: Request, code: Optional[str] = None, error: Optional[str] = None):
    """Exchange code for token. Redirect to run.html with auth_id."""
    if error:
        return RedirectResponse(url=f"/run.html?error={error}", status_code=302)
    if not code:
        return RedirectResponse(url="/run.html?error=no_code", status_code=302)

    msal_app = _msal_app()
    result = msal_app.acquire_token_by_authorization_code(
        code, scopes=SCOPE, redirect_uri=REDIRECT_URI
    )
    if "error" in result:
        return RedirectResponse(url=f"/run.html?error={result.get('error_description', result['error'])}", status_code=302)

    access_token = result.get("access_token")
    if not access_token:
        return RedirectResponse(url="/run.html?error=no_token", status_code=302)

    auth_id = str(uuid.uuid4())
    _token_store[auth_id] = {
        "access_token": access_token,
        "expires_at": result.get("expires_in", 3600),
    }

    return RedirectResponse(url=f"/run.html?auth_id={auth_id}", status_code=302)


@app.post("/api/audit/run")
async def audit_run(
    auth_id: str = Form(...),
    passphrase: str = Form(...),
):
    """Run audit with token from auth_id. Returns job_id."""
    if auth_id not in _token_store:
        raise HTTPException(status_code=400, detail="Session expired. Please connect to Azure again.")

    token_data = _token_store.pop(auth_id)
    access_token = token_data["access_token"]

    job_id = str(uuid.uuid4())
    output_dir = str(OUTPUT_BASE / job_id)
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    def _run():
        from backend.audit_runner import run_audit
        try:
            result = run_audit(access_token, passphrase, output_dir)
            result["status"] = "completed" if result.get("success") else "failed"
            result["message"] = "Audit complete" if result.get("success") else result.get("error", "Failed")
        except Exception as ex:
            result = {"status": "failed", "success": False, "error": str(ex), "message": str(ex)}
        _job_store[job_id] = result

    _executor.submit(_run)
    _job_store[job_id] = {"status": "running", "message": "Audit started"}

    return {"job_id": job_id, "status": "running"}


@app.get("/api/audit/status/{job_id}")
def audit_status(job_id: str):
    """Get audit job status."""
    if job_id not in _job_store:
        raise HTTPException(status_code=404, detail="Job not found")
    return _job_store[job_id]


@app.get("/api/audit/download/{job_id}")
def audit_download(job_id: str):
    """Download encrypted report."""
    if job_id not in _job_store:
        raise HTTPException(status_code=404, detail="Job not found")
    result = _job_store[job_id]
    if result.get("status") == "running":
        raise HTTPException(status_code=400, detail="Audit still running")
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Audit failed"))

    report_path = Path(result.get("report_path", ""))
    if not report_path.exists():
        raise HTTPException(status_code=404, detail="Report file not found")

    return FileResponse(
        path=report_path,
        filename="AUDIT_REPORT.enc",
        media_type="application/octet-stream",
    )


# Serve website (must be last - catch-all)
website_path = Path(__file__).parent.parent / "website"
if website_path.exists():
    app.mount("/", StaticFiles(directory=str(website_path), html=True), name="website")
