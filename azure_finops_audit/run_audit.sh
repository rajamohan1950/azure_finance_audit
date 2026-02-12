#!/bin/bash
# ============================================================
# Azure FinOps Audit System - Quick Start
# ============================================================
# Usage:
#   ./run_audit.sh
#   ./run_audit.sh --decrypt-all ./results_dir
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "╔══════════════════════════════════════════════════════════╗"
echo "║     AZURE FINOPS AUDIT SYSTEM - QUICK START             ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is required. Install it first."
    exit 1
fi

# Check Azure CLI
if ! command -v az &> /dev/null; then
    echo "ERROR: Azure CLI not found."
    echo "Install: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
    exit 1
fi

# Check Azure login
if ! az account show &> /dev/null; then
    echo "Not logged into Azure. Running 'az login'..."
    az login
fi

# Install dependencies
echo "Installing dependencies..."
pip install -r "$SCRIPT_DIR/requirements.txt" --break-system-packages -q 2>/dev/null || \
pip install -r "$SCRIPT_DIR/requirements.txt" -q

# Get passphrase
echo ""
echo "Enter encryption passphrase (will NOT be shown):"
echo "⚠  REMEMBER THIS - you need it to decrypt results!"
read -s PASSPHRASE
echo ""

if [ -z "$PASSPHRASE" ]; then
    echo "ERROR: Passphrase cannot be empty."
    exit 1
fi

if [ ${#PASSPHRASE} -lt 8 ]; then
    echo "WARNING: Passphrase is weak (< 8 chars). Strongly recommend a longer one."
    read -p "Continue anyway? (y/N): " confirm
    if [ "$confirm" != "y" ] && [ "$confirm" != "Y" ]; then
        exit 1
    fi
fi

# Handle decrypt mode
if [ "$1" == "--decrypt-all" ] && [ -n "$2" ]; then
    echo "Decrypting all files in $2..."
    python3 "$SCRIPT_DIR/main.py" --passphrase "$PASSPHRASE" --decrypt-all "$2"
    exit $?
fi

if [ "$1" == "--decrypt" ] && [ -n "$2" ]; then
    echo "Decrypting $2..."
    python3 "$SCRIPT_DIR/main.py" --passphrase "$PASSPHRASE" --decrypt "$2"
    exit $?
fi

# Run full audit
echo ""
echo "Starting full Azure audit..."
echo "Estimated time: 30-120 minutes (depends on resource count)"
echo ""

python3 "$SCRIPT_DIR/main.py" --passphrase "$PASSPHRASE" "$@"

echo ""
echo "Done! Results are fully encrypted."
echo "Use './run_audit.sh --decrypt-all <results_dir>' to decrypt."
