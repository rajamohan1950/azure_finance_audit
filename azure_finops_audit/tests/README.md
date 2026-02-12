# Azure FinOps Audit - Test Suite

## Overview

Comprehensive test suite:

- **Unit tests** – 100% coverage target, all modules
- **Integration tests** – Component interactions
- **Functional tests** – End-to-end pipeline
- **System tests** – Environment and dependency checks
- **Performance tests** – Benchmark, load, stress, latency
- **Reliability tests** – SPOF analysis
- **Regression tests** – Run on every change

## Quick Start

```bash
cd azure_finops_audit
pip install -r requirements.txt -r requirements-dev.txt
./run_tests.sh
```

Or run subsets:

```bash
# Unit only (fast)
pytest tests/unit -v -m unit

# Regression only (run on every commit)
pytest tests/regression tests/reliability -v -m regression

# With coverage
pytest tests/unit -v --cov=. --cov-report=term-missing --cov-fail-under=70
```

## Test Structure

```
tests/
├── conftest.py          # Shared fixtures
├── unit/                # Unit tests (mocked)
├── integration/          # Component interactions
├── functional/           # E2E pipeline
├── system/               # System checks
├── performance/          # Benchmarks, load, stress
├── reliability/          # SPOF, reliability
└── regression/           # Must pass on every change
```

## Run on Every Change

```bash
# Pre-commit hook (optional)
pip install pre-commit
pre-commit install

# Or manually before commit
pytest tests/regression tests/reliability tests/unit -v -m "regression or unit"
```

## CI

GitHub Actions runs on push/PR:

- Unit tests
- Regression tests
- Integration tests
- Coverage report (60% minimum)

## Markers

| Marker | Description |
|--------|-------------|
| `unit` | Fast, no external deps |
| `integration` | Component interactions |
| `functional` | E2E |
| `system` | Environment checks |
| `performance` | Benchmarks |
| `load` | Load testing |
| `stress` | Stress testing |
| `regression` | Run on every change |
