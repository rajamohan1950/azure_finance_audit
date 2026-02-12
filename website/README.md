# Azure FinOps Audit — Marketing Website

**No installation on client premises.** Everything runs from the website via button clicks. Bare minimum permissions only.

## Test Locally

```bash
cd website
python3 -m http.server 8080
```

Open **http://localhost:8080**

### Test Flow

1. Click **Run Audit Now** on home or nav
2. On run.html: Click **Run Audit** → **Connect to Azure**
3. Demo simulates discovery; results step appears
4. Click **Download Encrypted Report** (demo: alert only)

## Pages

| Page | Purpose |
|------|---------|
| **index.html** | Landing, features, testimonials, form, permissions |
| **run.html** | Run Audit flow: connect → run → download |
| **deploy.html** | No-install summary, minimal permissions |

## Deploy to Cloud

Azure Static Web Apps or any static host. No backend required for demo.
