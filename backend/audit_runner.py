"""
Runs full audit with token. Reuses analysis/encryption from azure_finops_audit.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict

# Add paths for azure_finops_audit imports
_parent = Path(__file__).parent.parent
sys.path.insert(0, str(_parent))
sys.path.insert(0, str(_parent / "azure_finops_audit"))

from backend.discovery_token import run_full_discovery, get_cost_by_service


def run_audit(access_token: str, passphrase: str, output_dir: str) -> Dict:
    """
    Run full audit with user's token. Returns paths to encrypted outputs.
    """
    try:
        from encryption.crypto import SecureVault
        from analysis.optimizer import OptimizationAnalyzer
        from analysis.forecaster import CostForecaster
        from analysis.arm_generator import ARMTemplateGenerator
        from reports.report_generator import ReportGenerator
    except ImportError as e:
        return {"error": f"Import failed: {e}", "success": False}

    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(os.path.join(output_dir, "raw_data"), exist_ok=True)
    os.makedirs(os.path.join(output_dir, "arm_templates"), exist_ok=True)

    vault = SecureVault(passphrase)
    results = {}

    # 1. Discovery
    discovery = run_full_discovery(access_token)
    if "error" in discovery:
        return {"error": discovery["error"], "success": False}
    results["discovery"] = discovery

    # 2. Cost data (first subscription)
    sub_ids = list(discovery.get("subscriptions", {}).keys())
    if sub_ids:
        sub_id = sub_ids[0]
        cost_by_svc = get_cost_by_service(access_token, sub_id)
        cost_data = {
            "cost_by_service": cost_by_svc,
            "subscriptions": {sub_id: {"cost_by_service": cost_by_svc}},
            "budgets": [],
            "reservation_recommendations": [],
            "daily_costs": {},
            "forecast": {},
            "cost_by_resource_group": {},
            "cost_by_resource": {},
            "cost_by_meter": {},
        }
        results["costs"] = cost_data
    else:
        results["costs"] = {
            "cost_by_service": {}, "subscriptions": {},
            "budgets": [], "daily_costs": {}, "forecast": {},
        }

    # 3. Metrics (simplified - no per-resource metrics without more API calls)
    results["metrics"] = {}

    # 4. Optimization
    analyzer = OptimizationAnalyzer()
    results["optimizations"] = analyzer.run_full_analysis(discovery, results["metrics"])

    # 5. Forecast
    forecaster = CostForecaster()
    results["forecast"] = forecaster.forecast_with_optimizations(
        cost_data=results["costs"],
        optimization_results=results["optimizations"],
        months_ahead=6,
    )

    # 6. ARM templates
    generator = ARMTemplateGenerator()
    results["arm_templates"] = generator.generate_all_templates(
        recommendations=results["optimizations"].get("recommendations", []),
        discovery_data=discovery,
    )

    # 7. Report
    report_gen = ReportGenerator()
    results["report"] = report_gen.generate_full_report(
        discovery_data=discovery,
        cost_data=results["costs"],
        metrics_data=results["metrics"],
        optimization_data=results["optimizations"],
        forecast_data=results["forecast"],
        templates_data=results["arm_templates"],
    )

    # Encrypt and save
    vault.encrypt_to_file(
        json.dumps(results["discovery"], indent=2, default=str),
        os.path.join(output_dir, "raw_data", "discovery.enc"),
    )
    vault.encrypt_to_file(
        json.dumps(results["costs"], indent=2, default=str),
        os.path.join(output_dir, "raw_data", "costs.enc"),
    )
    vault.encrypt_to_file(
        json.dumps(results["optimizations"], indent=2, default=str),
        os.path.join(output_dir, "raw_data", "optimizations.enc"),
    )
    vault.encrypt_to_file(
        json.dumps(results["report"], indent=2, default=str),
        os.path.join(output_dir, "AUDIT_REPORT.enc"),
    )

    return {
        "success": True,
        "output_dir": output_dir,
        "report_path": os.path.join(output_dir, "AUDIT_REPORT.enc"),
        "recommendations_count": len(results["optimizations"].get("recommendations", [])),
    }
