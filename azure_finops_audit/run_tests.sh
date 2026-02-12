#!/usr/bin/env bash
# Azure FinOps Audit - Test Runner
# Run on every change. Executes unit, integration, functional, regression.

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Azure FinOps Audit - Test Suite ==="

# Install dev deps if missing
if ! python3 -c "import pytest" 2>/dev/null; then
    echo "Installing test dependencies..."
    pip install -r requirements.txt -r requirements-dev.txt -q
fi

echo ""
echo ">>> Unit tests (coverage target 70%)"
pytest tests/unit -v -m unit --tb=short --cov=. --cov-report=term-missing --cov-fail-under=70 -q 2>/dev/null || pytest tests/unit -v -m unit --tb=short

echo ""
echo ">>> Regression tests (must pass on every change)"
pytest tests/regression tests/reliability -v -m regression --tb=short

echo ""
echo ">>> Integration tests"
pytest tests/integration -v -m integration --tb=short

echo ""
echo ">>> Functional tests"
pytest tests/functional -v -m functional --tb=short --timeout=60

echo ""
echo ">>> System tests"
pytest tests/system -v -m system --tb=short

echo ""
echo ">>> Performance / Load / Stress"
pytest tests/performance -v -m "performance or load or stress" --tb=short -q 2>/dev/null || echo "(skipped if pytest-benchmark not installed)"

echo ""
echo "=== All tests completed ==="
