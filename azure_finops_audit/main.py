#!/usr/bin/env python3
"""
Azure FinOps Audit System - Main Orchestrator
==============================================
Military-grade encrypted Azure cost optimization audit.

Pipeline:
  1. Initialize encryption vault
  2. Discover all Azure resources (full depth, parallel)
  3. Pull cost data from Cost Management APIs
  4. Collect performance metrics from Azure Monitor
  5. Analyze for optimization opportunities
  6. Forecast costs (before/after)
  7. Generate ARM templates (dry-run only)
  8. Generate encrypted report

All intermediate data and final reports encrypted with AES-256-GCM.
Only passphrase holder can decrypt.

Usage:
  python3 main.py --passphrase <your_secret> [--output-dir ./audit_results]
  python3 main.py --decrypt <encrypted_file> --passphrase <your_secret>
"""

import argparse
import json
import os
import sys
import time
import traceback
from datetime import datetime, timezone

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from encryption.crypto import SecureVault, SecureLogger
from discovery.resource_discovery import AzureDiscoveryEngine
from discovery.cost_discovery import CostDiscoveryEngine
from discovery.metrics_discovery import MetricsDiscoveryEngine
from analysis.optimizer import OptimizationAnalyzer
from analysis.forecaster import CostForecaster
from analysis.arm_generator import ARMTemplateGenerator
from reports.report_generator import ReportGenerator


class AuditOrchestrator:
    """
    Master orchestrator for the Azure FinOps Audit.
    Chains all modules, handles encryption, manages state.
    """

    VERSION = "1.0.0"
    BANNER = r"""
    ╔══════════════════════════════════════════════════════════╗
    ║          AZURE FINOPS AUDIT SYSTEM v1.0.0               ║
    ║          ─────────────────────────────────               ║
    ║   Military-Grade Encrypted Cost Optimization Audit      ║
    ║                                                          ║
    ║   ● AES-256-GCM Encryption                              ║
    ║   ● Full-Depth Resource Discovery                       ║
    ║   ● Cost Forecasting & Optimization                     ║
    ║   ● ARM Template Generation (Dry-Run)                   ║
    ║                                                          ║
    ║   ⚠  ALL DATA ENCRYPTED AT REST                         ║
    ║   ⚠  NO CHANGES APPLIED - AUDIT ONLY                   ║
    ╚══════════════════════════════════════════════════════════╝
    """

    def __init__(self, passphrase: str, output_dir: str = None):
        self.passphrase = passphrase
        self.output_dir = output_dir or os.path.join(
            os.path.expanduser("~"), "azure_finops_results",
            datetime.now().strftime("%Y%m%d_%H%M%S")
        )
        self.vault = None
        self.logger = None
        self.audit_state = {
            "started_at": None,
            "phases": {},
            "errors": [],
            "warnings": [],
        }
        self.results = {
            "discovery": None,
            "costs": None,
            "metrics": None,
            "optimizations": None,
            "forecast": None,
            "arm_templates": None,
            "report": None,
        }

    def _phase(self, name: str, description: str):
        """Track phase timing."""
        class PhaseContext:
            def __init__(ctx):
                ctx.name = name
                ctx.desc = description
            def __enter__(ctx):
                ctx.start = time.time()
                print(f"\n{'═' * 60}")
                print(f"  PHASE: {ctx.desc}")
                print(f"{'═' * 60}")
                self.audit_state["phases"][ctx.name] = {
                    "started_at": datetime.now(timezone.utc).isoformat(),
                    "status": "RUNNING",
                }
                return ctx
            def __exit__(ctx, exc_type, exc_val, exc_tb):
                elapsed = time.time() - ctx.start
                status = "COMPLETED" if exc_type is None else "FAILED"
                self.audit_state["phases"][ctx.name].update({
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "elapsed_seconds": round(elapsed, 2),
                    "status": status,
                })
                icon = "✓" if status == "COMPLETED" else "✗"
                print(f"  {icon} {ctx.desc} [{elapsed:.1f}s] - {status}")
                if exc_type:
                    error_msg = f"{ctx.name}: {exc_val}"
                    self.audit_state["errors"].append(error_msg)
                    print(f"  ERROR: {exc_val}")
                    if self.logger:
                        self.logger.log("ERROR", "PHASE", error_msg)
                    return True  # Suppress exception, continue pipeline
        return PhaseContext()

    def initialize(self):
        """Phase 0: Initialize encryption, directories, logging."""
        print(self.BANNER)
        print(f"  Audit started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"  Output dir:    {self.output_dir}")
        self.audit_state["started_at"] = datetime.now(timezone.utc).isoformat()

        # Create output directories
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, "arm_templates"), exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, "raw_data"), exist_ok=True)

        # Initialize encryption vault
        self.vault = SecureVault(self.passphrase)
        print("  ✓ Encryption vault initialized (AES-256-GCM)")

        # Initialize encrypted logger
        log_dir = os.path.join(self.output_dir, "logs")
        self.logger = SecureLogger(self.vault, log_dir)
        self.logger.log("INFO", "INIT", f"Audit system v{self.VERSION} initialized")
        print("  ✓ Encrypted audit logger ready")

        # Verify Azure CLI
        import subprocess
        try:
            result = subprocess.run(
                ["az", "account", "show", "--output", "json"],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode != 0:
                print("\n  ⚠ CRITICAL: Not logged into Azure CLI!")
                print("    Run: az login")
                print("    Then re-run this audit.")
                self.logger.log("FATAL", "AUTH", "Azure CLI not authenticated")
                return False
            account = json.loads(result.stdout)
            print(f"  ✓ Azure CLI authenticated")
            print(f"    Account: {account.get('name', 'Unknown')}")
            print(f"    Subscription: {account.get('id', 'Unknown')[:12]}...")
            self.logger.log("INFO", "AUTH", f"Authenticated to {account.get('name')}")
        except FileNotFoundError:
            print("\n  ⚠ CRITICAL: Azure CLI not installed!")
            print("    Install: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli")
            return False
        except Exception as e:
            print(f"\n  ⚠ Azure CLI check failed: {e}")
            return False

        return True

    def run_discovery(self):
        """Phase 1: Full-depth Azure resource discovery."""
        with self._phase("discovery", "Full-Depth Resource Discovery"):
            engine = AzureDiscoveryEngine(logger=self.logger)
            self.results["discovery"] = engine.discover_all()

            # Encrypt and save raw discovery data
            raw_path = os.path.join(self.output_dir, "raw_data", "discovery.enc")
            self.vault.encrypt_to_file(
                json.dumps(self.results["discovery"], indent=2, default=str),
                raw_path
            )

            # Print summary (aggregate across subscriptions)
            data = self.results["discovery"]
            subs = data.get("subscriptions", {})
            sub_list = list(subs.values()) if isinstance(subs, dict) else subs
            print(f"\n  Discovery Summary:")
            print(f"    Subscriptions:      {len(sub_list)}")

            all_resources = []
            for sub_data in sub_list:
                all_resources.extend(sub_data.get("all_resources", []))
            print(f"    Total resources:    {len(all_resources)}")

            # Aggregate counts by category
            compute = [s.get("compute", {}) for s in sub_list]
            app_svc = [c.get("app_services", {}) for c in compute]
            plans = sum(len((a.get("plans") or [])) for a in app_svc)
            print(f"    App Service Plans:  {plans}")
            print(f"    Web Apps:           {sum(len((a.get('apps') or [])) for a in app_svc)}")
            print(f"    Virtual Machines:   {sum(len((c.get('virtual_machines', {}).get('vms') or [])) for c in compute)}")
            print(f"    Container Apps:    {sum(len((c.get('container_apps') or [])) for c in compute)}")
            print(f"    AKS Clusters:       {sum(len((c.get('aks_clusters') or [])) for c in compute)}")
            print(f"    Functions:          {sum(len((c.get('functions') or [])) for c in compute)}")

            net = [s.get("networking", {}) for s in sub_list]
            print(f"    VNets:              {sum(len((n.get('vnets') or [])) for n in net)}")
            print(f"    Public IPs:         {sum(len((n.get('public_ips') or [])) for n in net)}")
            print(f"    Load Balancers:     {sum(len((n.get('load_balancers') or [])) for n in net)}")
            print(f"    App Gateways:       {sum(len((n.get('app_gateways') or [])) for n in net)}")
            print(f"    Bastion Hosts:      {sum(len((n.get('bastion_hosts') or [])) for n in net)}")
            print(f"    Front Door / CDN:   {sum(len((n.get('front_doors') or [])) + len((n.get('cdn_profiles') or [])) for n in net)}")
            print(f"    VPN Gateways:       {sum(len((n.get('vpn_gateways') or [])) for n in net)}")
            print(f"    DNS Zones:          {sum(len((n.get('dns_zones') or [])) for n in net)}")

            storage = [s.get("storage", {}) for s in sub_list]
            print(f"    Storage Accounts:   {sum(len((s.get('accounts') or [])) for s in storage)}")
            print(f"    Managed Disks:      {sum(len((s.get('managed_disks') or [])) for s in storage)}")

            dbs = [s.get("databases", {}) for s in sub_list]
            print(f"    SQL Servers:        {sum(len((d.get('sql_servers') or [])) for d in dbs)}")
            print(f"    SQL Elastic Pools:  {sum(len(srv.get('elastic_pools') or []) for d in dbs for srv in (d.get('sql_servers') or []))}")
            print(f"    CosmosDB:           {sum(len((d.get('cosmosdb') or [])) for d in dbs)}")
            print(f"    MySQL Flexible:    {sum(len((d.get('mysql') or [])) for d in dbs)}")
            print(f"    PostgreSQL Flex:    {sum(len((d.get('postgresql') or [])) for d in dbs)}")
            print(f"    Redis Caches:       {sum(len((d.get('redis') or [])) for d in dbs)}")

            print(f"    Log Analytics:      {sum(len((s.get('monitoring', {}).get('log_analytics') or [])) for s in sub_list)}")
            print(f"    App Insights:       {sum(len((s.get('monitoring', {}).get('app_insights') or [])) for s in sub_list)}")
            print(f"    Key Vaults:         {sum(len((s.get('security', {}).get('key_vaults') or [])) for s in sub_list)}")
            print(f"    API Management:     {sum(len((s.get('integration', {}).get('api_management') or [])) for s in sub_list)}")
            print(f"    Container Registry: {sum(len((s.get('container_registries') or [])) for s in sub_list)}")
            print(f"    Cognitive Search:   {sum(len((s.get('ai_services', {}).get('search_services') or [])) for s in sub_list)}")
            print(f"    Backup Vaults:      {sum(len((s.get('backup', {}).get('backup_vaults') or [])) for s in sub_list)}")
            print(f"    Automation:         {sum(len((s.get('automation', {}).get('automation_accounts') or [])) for s in sub_list)}")
            print(f"    Communication Svc:  {sum(len((s.get('communication', {}).get('communication_services') or [])) for s in sub_list)}")
            print(f"    Email Services:     {sum(len((s.get('communication', {}).get('email_services') or [])) for s in sub_list)}")
            print(f"    Defender Plans:     {sum(len((s.get('defender', {}).get('defender_pricings') or [])) for s in sub_list)}")
            print(f"    Azure Arc:          {sum(len((s.get('arc', {}).get('arc_machines') or [])) + len((s.get('arc', {}).get('arc_kubernetes') or [])) for s in sub_list)}")
            print(f"    Foundry/Cognitive:  {sum(len((s.get('foundry_tools', {}).get('cognitive_services') or [])) + len((s.get('foundry_tools', {}).get('foundry_accounts') or [])) for s in sub_list)}")

            errors = data.get("meta", {}).get("errors", data.get("errors", []))
            if errors:
                print(f"\n    ⚠ Discovery errors: {len(errors)}")
                for err in errors[:5]:
                    print(f"      - {err.get('command', 'unknown')}: {err.get('error', '')[:80]}")

    def run_cost_analysis(self):
        """Phase 2: Pull billing and cost data."""
        with self._phase("costs", "Cost Data Collection"):
            engine = CostDiscoveryEngine(logger=self.logger)
            self.results["costs"] = engine.discover_all_costs()

            # Encrypt and save
            raw_path = os.path.join(self.output_dir, "raw_data", "costs.enc")
            self.vault.encrypt_to_file(
                json.dumps(self.results["costs"], indent=2, default=str),
                raw_path
            )

            # Print summary
            cost_data = self.results["costs"]
            print(f"\n  Cost Data Summary:")
            by_service = cost_data.get("cost_by_service", {})
            if isinstance(by_service, dict):
                rows = by_service.get("properties", {}).get("rows", [])
                if rows:
                    total = sum(r[0] for r in rows if len(r) > 0 and isinstance(r[0], (int, float)))
                    print(f"    Total cost (period): ₹{total:,.2f}")
                    print(f"    Service categories:  {len(rows)}")

            budgets = cost_data.get("budgets", [])
            print(f"    Active budgets:     {len(budgets)}")

            reservations = cost_data.get("reservation_recommendations", [])
            print(f"    RI recommendations: {len(reservations)}")

    def run_metrics_collection(self):
        """Phase 3: Collect performance metrics from Azure Monitor."""
        with self._phase("metrics", "Performance Metrics Collection"):
            # Flatten discovery to list of resources (metrics expects List[Dict])
            all_resources = []
            for sub_data in (self.results.get("discovery", {}).get("subscriptions", {}) or {}).values():
                all_resources.extend(sub_data.get("all_resources", []))
            engine = MetricsDiscoveryEngine(logger=self.logger)
            self.results["metrics"] = engine.collect_all_metrics(all_resources)

            # Encrypt and save
            raw_path = os.path.join(self.output_dir, "raw_data", "metrics.enc")
            self.vault.encrypt_to_file(
                json.dumps(self.results["metrics"], indent=2, default=str),
                raw_path
            )

            # Print summary
            metrics = self.results["metrics"]
            print(f"\n  Metrics Summary:")
            print(f"    Resources analyzed: {metrics.get('resources_analyzed', 0)}")
            print(f"    Idle resources:     {len(metrics.get('idle_resources', []))}")
            print(f"    Over-provisioned:   {len(metrics.get('over_provisioned', []))}")
            print(f"    Collection errors:  {len(metrics.get('errors', []))}")

    def run_optimization_analysis(self):
        """Phase 4: Analyze all data for optimization opportunities."""
        with self._phase("optimization", "Optimization Analysis"):
            analyzer = OptimizationAnalyzer(logger=self.logger)
            self.results["optimizations"] = analyzer.analyze_all(
                discovery_data=self.results.get("discovery", {}),
                cost_data=self.results.get("costs", {}),
                metrics_data=self.results.get("metrics", {}),
            )

            # Encrypt and save
            raw_path = os.path.join(self.output_dir, "raw_data", "optimizations.enc")
            self.vault.encrypt_to_file(
                json.dumps(self.results["optimizations"], indent=2, default=str),
                raw_path
            )

            # Print summary
            opt = self.results["optimizations"]
            recs = opt.get("recommendations", [])
            total_savings = opt.get("total_estimated_monthly_savings_inr", 0)
            print(f"\n  Optimization Summary:")
            print(f"    Total recommendations:    {len(recs)}")
            print(f"    Monthly savings potential: ₹{total_savings:,.0f}")
            print(f"    Annual savings potential:  ₹{total_savings * 12:,.0f}")

            # By priority
            from collections import Counter
            priorities = Counter(r.get("priority", "UNKNOWN") for r in recs)
            print(f"\n    By Priority:")
            for p in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
                if priorities.get(p, 0) > 0:
                    print(f"      {p}: {priorities[p]}")

            # By category
            categories = Counter(r.get("category", "Unknown") for r in recs)
            print(f"\n    By Category:")
            for cat, count in categories.most_common(10):
                cat_savings = sum(
                    r.get("estimated_monthly_savings_inr", 0)
                    for r in recs if r.get("category") == cat
                )
                print(f"      {cat}: {count} items (₹{cat_savings:,.0f}/month)")

            # Top 5 recommendations
            recs_sorted = sorted(recs, key=lambda r: r.get("estimated_monthly_savings_inr", 0), reverse=True)
            if recs_sorted:
                print(f"\n    Top 5 Savings Opportunities:")
                for i, r in enumerate(recs_sorted[:5]):
                    print(f"      {i+1}. [{r.get('priority', '?')}] {r.get('description', 'N/A')[:60]}")
                    print(f"         → ₹{r.get('estimated_monthly_savings_inr', 0):,.0f}/month | {r.get('effort', '?')} effort")

    def run_forecasting(self):
        """Phase 5: Forecast costs with and without optimizations."""
        with self._phase("forecasting", "Cost Forecasting"):
            forecaster = CostForecaster(logger=self.logger)
            self.results["forecast"] = forecaster.forecast_with_optimizations(
                cost_data=self.results.get("costs", {}),
                optimization_results=self.results.get("optimizations", {}),
                months_ahead=6,
            )

            # Encrypt and save
            raw_path = os.path.join(self.output_dir, "raw_data", "forecast.enc")
            self.vault.encrypt_to_file(
                json.dumps(self.results["forecast"], indent=2, default=str),
                raw_path
            )

            # Print summary
            fc = self.results["forecast"]
            if "error" not in fc:
                savings = fc.get("savings_summary", {})
                print(f"\n  Forecast Summary:")
                print(f"    Monthly savings potential: ₹{savings.get('total_monthly_savings_potential', 0):,.0f}")
                print(f"    Annual savings potential:  ₹{savings.get('total_annual_savings_potential', 0):,.0f}")
                print(f"    6-month cumulative:        ₹{savings.get('cumulative_6_month_savings', 0):,.0f}")

                print(f"\n    Implementation Phases:")
                for phase in fc.get("implementation_phases", []):
                    print(f"      Phase {phase['phase']}: {phase['name']} ({phase['timeline']})")
                    print(f"        → ₹{phase.get('monthly_savings', 0):,.0f}/month | {phase['effort']} effort")

                baseline = fc.get("baseline_forecast", {}).get("trend", {})
                print(f"\n    Trend: {baseline.get('direction', 'UNKNOWN')}")
                print(f"    Monthly change: ₹{baseline.get('monthly_change_inr', 0):,.0f} ({baseline.get('monthly_change_pct', 0):.1f}%)")
                print(f"    Model fit: {baseline.get('model_fit', 'UNKNOWN')} (R²={baseline.get('r_squared', 0):.3f})")
            else:
                print(f"\n  ⚠ Forecast unavailable: {fc.get('error', 'Unknown error')}")

    def run_arm_generation(self):
        """Phase 6: Generate ARM templates for all recommended changes."""
        with self._phase("arm_templates", "ARM Template Generation (Dry-Run)"):
            generator = ARMTemplateGenerator(logger=self.logger)
            self.results["arm_templates"] = generator.generate_all_templates(
                recommendations=self.results.get("optimizations", {}).get("recommendations", []),
                discovery_data=self.results.get("discovery", {}),
            )

            # Export templates to disk (encrypted)
            template_dir = os.path.join(self.output_dir, "arm_templates")
            exported = generator.export_templates(self.results["arm_templates"], template_dir)

            # Encrypt each template file
            for filepath in exported:
                if os.path.exists(filepath):
                    with open(filepath, 'r') as f:
                        content = f.read()
                    enc_path = filepath + ".enc"
                    self.vault.encrypt_to_file(content, enc_path)
                    os.remove(filepath)  # Remove plaintext

            # Also save full template data encrypted
            raw_path = os.path.join(self.output_dir, "raw_data", "arm_templates.enc")
            self.vault.encrypt_to_file(
                json.dumps(self.results["arm_templates"], indent=2, default=str),
                raw_path
            )

            # Print summary
            tpls = self.results["arm_templates"]
            print(f"\n  ARM Templates Generated:")
            print(f"    Resize templates:    {len(tpls.get('resize_templates', []))}")
            print(f"    Delete scripts:      {len(tpls.get('delete_scripts', []))}")
            print(f"    Lifecycle policies:  {len(tpls.get('lifecycle_templates', []))}")
            print(f"    Shutdown schedules:  {len(tpls.get('shutdown_templates', []))}")
            print(f"    Policy templates:    {len(tpls.get('policy_templates', []))}")
            print(f"    Manual actions:      {len(tpls.get('manual_actions', []))}")
            print(f"\n    ⚠ ALL templates are DRY-RUN only")
            print(f"    ⚠ Review with 'az deployment group what-if' before deploying")

    def run_report_generation(self):
        """Phase 7: Generate comprehensive encrypted report."""
        with self._phase("reporting", "Encrypted Report Generation"):
            generator = ReportGenerator(logger=self.logger)
            self.results["report"] = generator.generate_full_report(
                discovery_data=self.results.get("discovery", {}),
                cost_data=self.results.get("costs", {}),
                metrics_data=self.results.get("metrics", {}),
                optimization_data=self.results.get("optimizations", {}),
                forecast_data=self.results.get("forecast", {}),
                arm_templates=self.results.get("arm_templates", {}),
            )

            # Save encrypted report
            report_path = os.path.join(self.output_dir, "AUDIT_REPORT.enc")
            self.vault.encrypt_to_file(
                json.dumps(self.results["report"], indent=2, default=str),
                report_path
            )
            print(f"\n  Report saved: {report_path}")

            # Also generate a human-readable summary (encrypted)
            exec_summary = self.results["report"].get("executive_summary", {})
            summary_text = self._format_executive_summary(exec_summary)
            summary_path = os.path.join(self.output_dir, "EXECUTIVE_SUMMARY.enc")
            self.vault.encrypt_to_file(summary_text, summary_path)
            print(f"  Executive summary: {summary_path}")

    def _format_executive_summary(self, summary: dict) -> str:
        """Format executive summary as readable text."""
        lines = [
            "=" * 70,
            "  AZURE FINOPS AUDIT - EXECUTIVE SUMMARY",
            f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 70,
            "",
        ]

        # Current state
        cs = summary.get("current_state", {})
        lines.append("CURRENT STATE")
        lines.append("-" * 40)
        lines.append(f"  Total Resources:          {cs.get('total_resources', 'N/A')}")
        lines.append(f"  Active Subscriptions:     {cs.get('subscription_count', 'N/A')}")
        lines.append(f"  Total Recommendations:    {summary.get('total_recommendations', 'N/A')}")
        lines.append(f"  Critical Issues:          {summary.get('critical_items', 'N/A')}")
        lines.append("")

        # Savings
        lines.append("SAVINGS POTENTIAL")
        lines.append("-" * 40)
        monthly = summary.get("estimated_monthly_savings_inr", 0)
        annual = summary.get("estimated_annual_savings_inr", 0)
        lines.append(f"  Monthly Savings:          ₹{monthly:,.0f}")
        lines.append(f"  Annual Savings:           ₹{annual:,.0f}")
        lines.append(f"  Quick Wins:               {summary.get('quick_wins', 'N/A')}")
        lines.append("")

        # Top actions
        top_actions = summary.get("top_5_actions", [])
        if top_actions:
            lines.append("TOP ACTIONS")
            lines.append("-" * 40)
            for i, action in enumerate(top_actions):
                lines.append(f"  {i+1}. [{action.get('priority', '?')}] {action.get('description', 'N/A')}")
                lines.append(f"     Savings: ₹{action.get('estimated_monthly_savings_inr', 0):,.0f}/month")
                lines.append(f"     Effort: {action.get('effort', 'N/A')}")
            lines.append("")

        lines.append("=" * 70)
        lines.append("  ⚠ ALL DATA ENCRYPTED - PASSPHRASE REQUIRED FOR FULL ACCESS")
        lines.append("  ⚠ NO CHANGES APPLIED - REVIEW ARM TEMPLATES BEFORE DEPLOYMENT")
        lines.append("=" * 70)

        return "\n".join(lines)

    def finalize(self):
        """Save audit state and print final summary."""
        self.audit_state["completed_at"] = datetime.now(timezone.utc).isoformat()

        # Flush encrypted logs
        if self.logger:
            log_file = self.logger.flush()
            if log_file:
                print(f"  Audit log flushed: {log_file}")

        # Calculate total time
        start = datetime.fromisoformat(self.audit_state["started_at"])
        end = datetime.fromisoformat(self.audit_state["completed_at"])
        total_seconds = (end - start).total_seconds()
        self.audit_state["total_elapsed_seconds"] = round(total_seconds, 2)

        # Save audit state (encrypted)
        state_path = os.path.join(self.output_dir, "audit_state.enc")
        self.vault.encrypt_to_file(
            json.dumps(self.audit_state, indent=2, default=str),
            state_path
        )

        # Print final summary
        print(f"\n{'═' * 60}")
        print(f"  AUDIT COMPLETE")
        print(f"{'═' * 60}")
        print(f"  Total time:    {total_seconds:.0f}s ({total_seconds/60:.1f} min)")
        print(f"  Output dir:    {self.output_dir}")
        print(f"  Errors:        {len(self.audit_state['errors'])}")
        print(f"\n  Encrypted Files:")
        for f in sorted(os.listdir(self.output_dir)):
            fpath = os.path.join(self.output_dir, f)
            if os.path.isfile(fpath):
                size_kb = os.path.getsize(fpath) / 1024
                print(f"    {f} ({size_kb:.1f} KB)")

        # List ARM template dir
        arm_dir = os.path.join(self.output_dir, "arm_templates")
        if os.path.exists(arm_dir):
            arm_files = os.listdir(arm_dir)
            if arm_files:
                print(f"\n  ARM Templates ({len(arm_files)} files):")
                for f in sorted(arm_files)[:10]:
                    print(f"    {f}")
                if len(arm_files) > 10:
                    print(f"    ... and {len(arm_files) - 10} more")

        # Raw data dir
        raw_dir = os.path.join(self.output_dir, "raw_data")
        if os.path.exists(raw_dir):
            raw_files = os.listdir(raw_dir)
            print(f"\n  Raw Data ({len(raw_files)} encrypted files):")
            for f in sorted(raw_files):
                fpath = os.path.join(raw_dir, f)
                size_kb = os.path.getsize(fpath) / 1024
                print(f"    {f} ({size_kb:.1f} KB)")

        print(f"\n  To decrypt any file:")
        print(f"    python3 main.py --decrypt <file.enc> --passphrase <your_passphrase>")
        print(f"\n  To decrypt all results:")
        print(f"    python3 main.py --decrypt-all {self.output_dir} --passphrase <your_passphrase>")
        print(f"\n  ⚠ REMEMBER: No changes have been applied.")
        print(f"  ⚠ Review ARM templates with 'az deployment group what-if' first.")

    def run_full_audit(self):
        """Execute the full audit pipeline."""
        if not self.initialize():
            return False

        self.run_discovery()
        self.run_cost_analysis()
        self.run_metrics_collection()
        self.run_optimization_analysis()
        self.run_forecasting()
        self.run_arm_generation()
        self.run_report_generation()
        self.finalize()

        return True


def decrypt_file(filepath: str, passphrase: str, output: str = None):
    """Decrypt a single encrypted file."""
    vault = SecureVault(passphrase)
    try:
        data = vault.decrypt_from_file(filepath)
        # Convert back to formatted string
        if isinstance(data, (dict, list)):
            plaintext = json.dumps(data, indent=2, default=str, ensure_ascii=False)
        else:
            plaintext = str(data)

        if output:
            with open(output, 'w') as f:
                f.write(plaintext)
            print(f"Decrypted to: {output}")
        else:
            out_path = filepath.replace(".enc", ".json")
            if out_path == filepath:
                out_path = filepath + ".dec"
            with open(out_path, 'w') as f:
                f.write(plaintext)
            print(f"Decrypted to: {out_path}")
    except Exception as e:
        print(f"Decryption failed: {e}")
        print("Wrong passphrase or corrupted file.")
        sys.exit(1)


def decrypt_all(directory: str, passphrase: str):
    """Decrypt all .enc files in a directory tree."""
    vault = SecureVault(passphrase)
    count = 0
    failed = 0

    for root, dirs, files in os.walk(directory):
        for fname in files:
            if fname.endswith(".enc"):
                fpath = os.path.join(root, fname)
                out_path = fpath.replace(".enc", ".json")
                if out_path == fpath:
                    out_path = fpath + ".dec"
                try:
                    data = vault.decrypt_from_file(fpath)
                    if isinstance(data, (dict, list)):
                        plaintext = json.dumps(data, indent=2, default=str, ensure_ascii=False)
                    else:
                        plaintext = str(data)
                    with open(out_path, 'w') as f:
                        f.write(plaintext)
                    count += 1
                    print(f"  ✓ {fname} → {os.path.basename(out_path)}")
                except Exception as e:
                    failed += 1
                    print(f"  ✗ {fname}: {e}")

    print(f"\nDecrypted {count} files, {failed} failed.")


def main():
    parser = argparse.ArgumentParser(
        description="Azure FinOps Audit System - Encrypted Cost Optimization",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run full audit
  python3 main.py --passphrase MySecretPass123!

  # Run with custom output directory
  python3 main.py --passphrase MySecretPass123! --output-dir ./my_audit

  # Decrypt a single file
  python3 main.py --decrypt results/AUDIT_REPORT.enc --passphrase MySecretPass123!

  # Decrypt all results
  python3 main.py --decrypt-all results/ --passphrase MySecretPass123!
        """
    )
    parser.add_argument(
        "--passphrase", required=True,
        help="Encryption passphrase (only you should know this)"
    )
    parser.add_argument(
        "--output-dir",
        help="Output directory for encrypted results (default: ~/azure_finops_results/<timestamp>)"
    )
    parser.add_argument(
        "--decrypt",
        help="Decrypt a single .enc file"
    )
    parser.add_argument(
        "--decrypt-all",
        help="Decrypt all .enc files in a directory"
    )
    parser.add_argument(
        "--output",
        help="Output path for decrypted file (used with --decrypt)"
    )

    args = parser.parse_args()

    # Decrypt mode
    if args.decrypt:
        decrypt_file(args.decrypt, args.passphrase, args.output)
        return

    if args.decrypt_all:
        decrypt_all(args.decrypt_all, args.passphrase)
        return

    # Full audit mode
    orchestrator = AuditOrchestrator(
        passphrase=args.passphrase,
        output_dir=args.output_dir,
    )

    success = orchestrator.run_full_audit()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
