"""
Azure FinOps Audit - Optimization Analyzer
==========================================
Core intelligence engine that identifies every possible savings opportunity.
Generates specific, actionable recommendations with estimated savings.
"""

from datetime import datetime
from typing import Any, Dict, List


class OptimizationAnalyzer:
    """
    Analyzes discovery data and metrics to identify optimization opportunities.
    Produces ranked recommendations with estimated savings.
    """

    # Azure App Service Plan pricing (INR/month approximate for Central India)
    APP_SERVICE_PRICING = {
        'F1': 0, 'D1': 700, 'B1': 950, 'B2': 1900, 'B3': 3800,
        'S1': 5500, 'S2': 11000, 'S3': 22000,
        'P1v2': 6500, 'P2v2': 13000, 'P3v2': 26000,
        'P1v3': 7500, 'P2v3': 15000, 'P3v3': 30000,
        'P0v3': 4000, 'P1mv3': 12000, 'P2mv3': 24000,
        'I1': 25000, 'I2': 50000, 'I3': 100000,
        'I1v2': 28000, 'I2v2': 56000, 'I3v2': 112000,
    }

    DOWNSIZE_MAP = {
        'P3v3': 'P2v3', 'P2v3': 'P1v3', 'P1v3': 'P0v3',
        'P3v2': 'P2v2', 'P2v2': 'P1v2',
        'S3': 'S2', 'S2': 'S1',
        'B3': 'B2', 'B2': 'B1',
        'I3v2': 'I2v2', 'I2v2': 'I1v2',
        'I3': 'I2', 'I2': 'I1',
    }

    def __init__(self, logger=None):
        self.logger = logger
        self.recommendations = []

    def _log(self, level, msg, data=None):
        if self.logger:
            self.logger.log(level, 'optimizer', msg, data)

    def _add_recommendation(self, category: str, resource_name: str,
                           resource_type: str, resource_id: str,
                           action: str, description: str,
                           estimated_monthly_savings_inr: float,
                           effort: str, risk: str, priority: int,
                           arm_change: Dict = None):
        """Add a recommendation to the list."""
        self.recommendations.append({
            'id': f'OPT-{len(self.recommendations) + 1:04d}',
            'category': category,
            'resource_name': resource_name,
            'resource_type': resource_type,
            'resource_id': resource_id,
            'action': action,
            'description': description,
            'estimated_monthly_savings_inr': estimated_monthly_savings_inr,
            'effort': effort,  # LOW, MEDIUM, HIGH
            'risk': risk,      # LOW, MEDIUM, HIGH
            'priority': priority,  # 1=highest
            'arm_change': arm_change,
            'timestamp': datetime.utcnow().isoformat(),
        })

    # ── App Service Optimization ────────────────────────────────────────

    def analyze_app_services(self, app_service_data: Dict, metrics_data: Dict) -> None:
        """Analyze App Service Plans for optimization."""
        plans = app_service_data.get('plans', [])
        apps = app_service_data.get('apps', [])
        slots = app_service_data.get('slots', [])

        for plan in plans:
            plan_name = plan.get('name', '')
            plan_id = plan.get('id', '')
            detail = plan.get('detail', plan)
            sku = detail.get('sku', {})
            sku_name = sku.get('name', '')
            sku_tier = sku.get('tier', '')
            sku_capacity = sku.get('capacity', 1)
            apps_on_plan = plan.get('apps_on_plan', [])
            rg = plan.get('resourceGroup', '')

            # Check 1: Empty App Service Plans
            if len(apps_on_plan) == 0:
                current_cost = self.APP_SERVICE_PRICING.get(sku_name, 5000) * sku_capacity
                self._add_recommendation(
                    category='App Service',
                    resource_name=plan_name,
                    resource_type='App Service Plan',
                    resource_id=plan_id,
                    action='DELETE',
                    description=f'Empty App Service Plan ({sku_tier}/{sku_name}) with 0 apps. '
                               f'Delete immediately - pure waste.',
                    estimated_monthly_savings_inr=current_cost,
                    effort='LOW', risk='LOW', priority=1,
                    arm_change={
                        'action': 'delete',
                        'resource_type': 'Microsoft.Web/serverfarms',
                        'resource_name': plan_name,
                        'resource_group': rg,
                    }
                )

            # Check 2: Over-provisioned plans (metrics-based)
            plan_metrics = metrics_data.get(plan_id, {}).get('metrics', {})
            cpu_avg = plan_metrics.get('CpuPercentage', {}).get('avg', -1)
            cpu_max = plan_metrics.get('CpuPercentage', {}).get('max', -1)
            mem_avg = plan_metrics.get('MemoryPercentage', {}).get('avg', -1)

            if cpu_avg >= 0 and cpu_avg < 30 and cpu_max < 60:
                target_sku = self.DOWNSIZE_MAP.get(sku_name)
                if target_sku:
                    current_cost = self.APP_SERVICE_PRICING.get(sku_name, 0) * sku_capacity
                    target_cost = self.APP_SERVICE_PRICING.get(target_sku, 0) * sku_capacity
                    savings = current_cost - target_cost

                    self._add_recommendation(
                        category='App Service',
                        resource_name=plan_name,
                        resource_type='App Service Plan',
                        resource_id=plan_id,
                        action='DOWNSIZE',
                        description=f'CPU avg={cpu_avg}%, max={cpu_max}%, Memory avg={mem_avg}%. '
                                   f'Downsize from {sku_name} to {target_sku}. '
                                   f'Capacity: {sku_capacity} instance(s).',
                        estimated_monthly_savings_inr=savings,
                        effort='LOW', risk='LOW', priority=2,
                        arm_change={
                            'action': 'modify',
                            'resource_type': 'Microsoft.Web/serverfarms',
                            'resource_name': plan_name,
                            'resource_group': rg,
                            'property': 'sku.name',
                            'from': sku_name,
                            'to': target_sku,
                        }
                    )

            # Check 3: Scale down instances
            if sku_capacity > 1 and cpu_avg >= 0 and cpu_avg < 20:
                target_capacity = max(1, sku_capacity // 2)
                per_instance = self.APP_SERVICE_PRICING.get(sku_name, 5000)
                savings = per_instance * (sku_capacity - target_capacity)

                self._add_recommendation(
                    category='App Service',
                    resource_name=plan_name,
                    resource_type='App Service Plan',
                    resource_id=plan_id,
                    action='SCALE_DOWN',
                    description=f'Running {sku_capacity} instances at {cpu_avg}% avg CPU. '
                               f'Reduce to {target_capacity} instance(s).',
                    estimated_monthly_savings_inr=savings,
                    effort='LOW', risk='MEDIUM', priority=2,
                    arm_change={
                        'action': 'modify',
                        'resource_type': 'Microsoft.Web/serverfarms',
                        'resource_name': plan_name,
                        'resource_group': rg,
                        'property': 'sku.capacity',
                        'from': sku_capacity,
                        'to': target_capacity,
                    }
                )

            # Check 4: Premium tier not needed
            if sku_tier in ('PremiumV2', 'PremiumV3', 'Premium') and cpu_avg >= 0 and cpu_avg < 40:
                self._add_recommendation(
                    category='App Service',
                    resource_name=plan_name,
                    resource_type='App Service Plan',
                    resource_id=plan_id,
                    action='TIER_CHANGE',
                    description=f'Running on {sku_tier} ({sku_name}) with avg CPU {cpu_avg}%. '
                               f'Evaluate moving to Standard tier (S1/S2) unless you need '
                               f'VNet integration, Private Endpoints, or auto-scale.',
                    estimated_monthly_savings_inr=self.APP_SERVICE_PRICING.get(sku_name, 0) * sku_capacity * 0.4,
                    effort='MEDIUM', risk='MEDIUM', priority=3,
                    arm_change={
                        'action': 'evaluate',
                        'note': 'Check for VNet, private endpoint, slot dependencies before changing tier'
                    }
                )

        # Check 5: Deployment slots running unnecessarily
        for slot in slots:
            if slot.get('state') == 'Running':
                self._add_recommendation(
                    category='App Service',
                    resource_name=f"{slot.get('app')}/{slot.get('slot')}",
                    resource_type='Deployment Slot',
                    resource_id='',
                    action='STOP_OR_DELETE',
                    description=f'Deployment slot "{slot.get("slot")}" on {slot.get("app")} '
                               f'is running. Slots on Standard+ plans consume resources. '
                               f'Stop if not actively used for traffic routing.',
                    estimated_monthly_savings_inr=2000,  # Estimate
                    effort='LOW', risk='LOW', priority=3,
                    arm_change=None
                )

    # ── VM Optimization ─────────────────────────────────────────────────

    def analyze_virtual_machines(self, vm_data: Dict, metrics_data: Dict) -> None:
        """Analyze VMs for right-sizing and shutdown opportunities."""
        vms = vm_data.get('vms', [])

        for vm in vms:
            vm_name = vm.get('name', '')
            vm_id = vm.get('id', '')
            vm_size = vm.get('hardwareProfile', {}).get('vmSize', '')
            power_state = vm.get('powerState', '')
            rg = vm.get('resourceGroup', '')

            # Deallocated VMs still incur disk costs
            if 'deallocated' in power_state.lower():
                self._add_recommendation(
                    category='Compute',
                    resource_name=vm_name,
                    resource_type='Virtual Machine',
                    resource_id=vm_id,
                    action='DELETE_OR_SNAPSHOT',
                    description=f'VM is deallocated but disks still incur storage costs. '
                               f'Size: {vm_size}. Either delete and snapshot disks, or '
                               f'confirm it\'s needed and re-start.',
                    estimated_monthly_savings_inr=3000,  # Disk cost estimate
                    effort='LOW', risk='LOW', priority=2,
                    arm_change={'action': 'delete', 'resource_type': 'Microsoft.Compute/virtualMachines',
                               'resource_name': vm_name, 'resource_group': rg}
                )
                continue

            # Running VMs - check metrics
            vm_metrics = metrics_data.get(vm_id, {}).get('metrics', {})
            cpu_avg = vm_metrics.get('Percentage CPU', {}).get('avg', -1)
            cpu_p95 = vm_metrics.get('Percentage CPU', {}).get('p95', -1)

            if cpu_avg >= 0 and cpu_avg < 5:
                self._add_recommendation(
                    category='Compute',
                    resource_name=vm_name,
                    resource_type='Virtual Machine',
                    resource_id=vm_id,
                    action='STOP_OR_DELETE',
                    description=f'VM appears idle: CPU avg={cpu_avg}%, Size={vm_size}. '
                               f'Stop or delete if not needed.',
                    estimated_monthly_savings_inr=15000,
                    effort='LOW', risk='MEDIUM', priority=1,
                    arm_change=None
                )
            elif cpu_avg >= 0 and cpu_avg < 30 and cpu_p95 < 60:
                self._add_recommendation(
                    category='Compute',
                    resource_name=vm_name,
                    resource_type='Virtual Machine',
                    resource_id=vm_id,
                    action='DOWNSIZE',
                    description=f'VM over-provisioned: CPU avg={cpu_avg}%, p95={cpu_p95}%, '
                               f'Size={vm_size}. Downsize to smaller VM.',
                    estimated_monthly_savings_inr=8000,
                    effort='LOW', risk='LOW', priority=2,
                    arm_change={'action': 'modify', 'resource_type': 'Microsoft.Compute/virtualMachines',
                               'property': 'hardwareProfile.vmSize', 'from': vm_size}
                )

    # ── Network Optimization ────────────────────────────────────────────

    def analyze_networking(self, network_data: Dict, metrics_data: Dict) -> None:
        """Analyze network resources for waste."""

        # Unattached Public IPs
        for pip in network_data.get('public_ips', []):
            ip_config = pip.get('ipConfiguration')
            if not ip_config:
                pip_name = pip.get('name', '')
                sku = pip.get('sku', {}).get('name', 'Basic')
                # Standard static IPs cost ~₹300/month
                cost = 300 if sku == 'Standard' else 100
                self._add_recommendation(
                    category='Networking',
                    resource_name=pip_name,
                    resource_type='Public IP',
                    resource_id=pip.get('id', ''),
                    action='DELETE',
                    description=f'Unattached Public IP ({sku}). Not associated with any resource. Delete.',
                    estimated_monthly_savings_inr=cost,
                    effort='LOW', risk='LOW', priority=1,
                    arm_change={'action': 'delete', 'resource_type': 'Microsoft.Network/publicIPAddresses',
                               'resource_name': pip_name, 'resource_group': pip.get('resourceGroup', '')}
                )

        # Application Gateways (₹15,000-80,000/month)
        for appgw in network_data.get('app_gateways', []):
            appgw_name = appgw.get('name', '')
            sku = appgw.get('sku', {})
            tier = sku.get('tier', '')
            capacity = sku.get('capacity', 1)

            # Check if App Gateway has any backend pools configured
            pools = appgw.get('backendAddressPools', [])
            empty_pools = [p for p in pools if not p.get('backendAddresses')]

            if len(empty_pools) == len(pools) and pools:
                self._add_recommendation(
                    category='Networking',
                    resource_name=appgw_name,
                    resource_type='Application Gateway',
                    resource_id=appgw.get('id', ''),
                    action='DELETE',
                    description=f'Application Gateway with ALL empty backend pools. '
                               f'Tier: {tier}, Capacity: {capacity}. Likely unused.',
                    estimated_monthly_savings_inr=25000 * capacity,
                    effort='MEDIUM', risk='MEDIUM', priority=1,
                    arm_change=None
                )
            elif capacity > 2:
                self._add_recommendation(
                    category='Networking',
                    resource_name=appgw_name,
                    resource_type='Application Gateway',
                    resource_id=appgw.get('id', ''),
                    action='EVALUATE_AUTOSCALE',
                    description=f'App Gateway running {capacity} fixed instances. '
                               f'Enable autoscale (min=1, max={capacity}) to save during low traffic.',
                    estimated_monthly_savings_inr=15000 * (capacity - 1),
                    effort='LOW', risk='LOW', priority=2,
                    arm_change=None
                )

        # Azure Firewall (₹80,000-100,000/month)
        for fw in network_data.get('firewalls', []):
            self._add_recommendation(
                category='Networking',
                resource_name=fw.get('name', ''),
                resource_type='Azure Firewall',
                resource_id=fw.get('id', ''),
                action='EVALUATE',
                description=f'Azure Firewall detected. These cost ₹80,000+/month. '
                           f'Evaluate: Can NSGs + Azure DDoS replace this? '
                           f'Consider Firewall Basic SKU if features allow.',
                estimated_monthly_savings_inr=40000,
                effort='HIGH', risk='HIGH', priority=3,
                arm_change=None
            )

        # Bastion Hosts
        for bastion in network_data.get('bastion_hosts', []):
            self._add_recommendation(
                category='Networking',
                resource_name=bastion.get('name', ''),
                resource_type='Bastion Host',
                resource_id=bastion.get('id', ''),
                action='EVALUATE',
                description=f'Azure Bastion running 24/7 (~₹13,000/month). '
                           f'Consider: Do you need Bastion always-on, or can you use '
                           f'JIT access / start-stop schedules?',
                estimated_monthly_savings_inr=8000,
                effort='LOW', risk='LOW', priority=3,
                arm_change=None
            )

        # Orphaned NICs
        for nic in network_data.get('network_interfaces', []):
            if not nic.get('virtualMachine'):
                self._add_recommendation(
                    category='Networking',
                    resource_name=nic.get('name', ''),
                    resource_type='Network Interface',
                    resource_id=nic.get('id', ''),
                    action='DELETE',
                    description='Orphaned NIC not attached to any VM. Delete.',
                    estimated_monthly_savings_inr=0,
                    effort='LOW', risk='LOW', priority=4,
                    arm_change=None
                )

    # ── Storage Optimization ────────────────────────────────────────────

    def analyze_storage(self, storage_data: Dict, metrics_data: Dict) -> None:
        """Analyze storage for tier optimization and orphaned resources."""

        # Orphaned Managed Disks
        for disk in storage_data.get('managed_disks', []):
            if not disk.get('managedBy'):
                disk_name = disk.get('name', '')
                disk_size = disk.get('diskSizeGb', 0)
                sku = disk.get('sku', {}).get('name', '')

                # Estimate cost based on tier and size
                cost_per_gb = {'Premium_LRS': 13, 'StandardSSD_LRS': 6,
                              'Standard_LRS': 3, 'UltraSSD_LRS': 25}
                monthly_cost = disk_size * cost_per_gb.get(sku, 5)

                self._add_recommendation(
                    category='Storage',
                    resource_name=disk_name,
                    resource_type='Managed Disk',
                    resource_id=disk.get('id', ''),
                    action='DELETE_OR_SNAPSHOT',
                    description=f'Orphaned disk: {disk_size}GB {sku}, not attached to any VM. '
                               f'Snapshot and delete, or delete if not needed.',
                    estimated_monthly_savings_inr=monthly_cost,
                    effort='LOW', risk='LOW', priority=1,
                    arm_change={'action': 'delete', 'resource_type': 'Microsoft.Compute/disks',
                               'resource_name': disk_name, 'resource_group': disk.get('resourceGroup', '')}
                )

        # Old Snapshots
        for snap in storage_data.get('snapshots', []):
            snap_name = snap.get('name', '')
            snap_size = snap.get('diskSizeGb', 0)
            created = snap.get('timeCreated', '')

            self._add_recommendation(
                category='Storage',
                resource_name=snap_name,
                resource_type='Snapshot',
                resource_id=snap.get('id', ''),
                action='REVIEW_DELETE',
                description=f'Snapshot: {snap_size}GB, created {created[:10]}. '
                           f'Old snapshots accumulate cost. Review and delete if not needed.',
                estimated_monthly_savings_inr=snap_size * 3,
                effort='LOW', risk='LOW', priority=3,
                arm_change=None
            )

        # Storage Account Tier Optimization
        for account in storage_data.get('accounts', []):
            acc_name = account.get('name', '')
            kind = account.get('kind', '')
            access_tier = account.get('accessTier', '')
            replication = account.get('sku', {}).get('name', '')

            # GRS/RAGRS is 2x the cost of LRS
            if 'GRS' in replication:
                self._add_recommendation(
                    category='Storage',
                    resource_name=acc_name,
                    resource_type='Storage Account',
                    resource_id=account.get('id', ''),
                    action='EVALUATE_REPLICATION',
                    description=f'Using {replication} (geo-redundant). If cross-region DR is '
                               f'not required, switch to LRS/ZRS for ~50% savings on storage.',
                    estimated_monthly_savings_inr=5000,
                    effort='LOW', risk='MEDIUM', priority=3,
                    arm_change={'action': 'modify', 'property': 'sku.name',
                               'from': replication, 'to': replication.replace('GRS', 'LRS')}
                )

            # Hot tier but potentially cold data
            if access_tier == 'Hot':
                self._add_recommendation(
                    category='Storage',
                    resource_name=acc_name,
                    resource_type='Storage Account',
                    resource_id=account.get('id', ''),
                    action='EVALUATE_LIFECYCLE',
                    description=f'Storage on Hot tier. Enable lifecycle management to auto-move '
                               f'data to Cool (30 days) and Archive (90 days). '
                               f'Cool is 50% cheaper, Archive is 90% cheaper.',
                    estimated_monthly_savings_inr=3000,
                    effort='LOW', risk='LOW', priority=3,
                    arm_change=None
                )

    # ── Database Optimization ───────────────────────────────────────────

    def analyze_databases(self, db_data: Dict, metrics_data: Dict) -> None:
        """Analyze database services for optimization."""

        # SQL Databases
        for server in db_data.get('sql_servers', []):
            for db in server.get('databases', []):
                db_name = db.get('name', '')
                if db_name == 'master':
                    continue
                sku = db.get('sku', {})
                tier = sku.get('tier', '')
                capacity = sku.get('capacity', 0)
                db_id = db.get('id', '')

                db_metrics = metrics_data.get(db_id, {}).get('metrics', {})
                dtu_avg = db_metrics.get('dtu_consumption_percent', {}).get('avg', -1)
                cpu_avg = db_metrics.get('cpu_percent', {}).get('avg', -1)

                if dtu_avg >= 0 and dtu_avg < 20:
                    self._add_recommendation(
                        category='Database',
                        resource_name=f"{server.get('name')}/{db_name}",
                        resource_type='SQL Database',
                        resource_id=db_id,
                        action='DOWNSIZE',
                        description=f'SQL DB using avg {dtu_avg}% DTU ({tier}, {capacity} DTU/vCores). '
                                   f'Reduce tier or switch to serverless for auto-pause.',
                        estimated_monthly_savings_inr=8000,
                        effort='LOW', risk='MEDIUM', priority=2,
                        arm_change={'action': 'modify', 'property': 'sku'}
                    )

            # Elastic Pools
            for pool in server.get('elastic_pools', []):
                pool_name = pool.get('name', '')
                self._add_recommendation(
                    category='Database',
                    resource_name=pool_name,
                    resource_type='Elastic Pool',
                    resource_id=pool.get('id', ''),
                    action='EVALUATE',
                    description=f'Review elastic pool utilization. If individual DBs don\'t '
                               f'have bursty patterns, standalone DBs may be cheaper.',
                    estimated_monthly_savings_inr=5000,
                    effort='MEDIUM', risk='MEDIUM', priority=3,
                    arm_change=None
                )

        # Redis
        for redis in db_data.get('redis', []):
            redis_name = redis.get('name', '')
            sku = redis.get('sku', {})
            family = sku.get('family', '')
            capacity = sku.get('capacity', 0)
            tier = sku.get('name', '')

            redis_id = redis.get('id', '')
            redis_metrics = metrics_data.get(redis_id, {}).get('metrics', {})
            cpu_avg = redis_metrics.get('percentProcessorTime', {}).get('avg', -1)
            mem_avg = redis_metrics.get('usedmemorypercentage', {}).get('avg', -1)

            if tier == 'Premium' and cpu_avg >= 0 and cpu_avg < 20 and mem_avg < 30:
                self._add_recommendation(
                    category='Database',
                    resource_name=redis_name,
                    resource_type='Redis Cache',
                    resource_id=redis_id,
                    action='DOWNSIZE',
                    description=f'Premium Redis with CPU avg={cpu_avg}%, Memory avg={mem_avg}%. '
                               f'Evaluate Standard tier unless clustering/geo-replication needed.',
                    estimated_monthly_savings_inr=20000,
                    effort='MEDIUM', risk='MEDIUM', priority=2,
                    arm_change=None
                )

    # ── Reservation Analysis ────────────────────────────────────────────

    def analyze_reservation_opportunities(self, resource_data: Dict,
                                         existing_reservations: Dict) -> None:
        """Identify resources that should have reservations."""
        # App Service Plans running > 3 months consistently
        plans = resource_data.get('compute', {}).get('app_services', {}).get('plans', [])
        for plan in plans:
            sku = plan.get('detail', plan).get('sku', {})
            tier = sku.get('tier', '')
            if tier in ('Standard', 'PremiumV2', 'PremiumV3', 'Isolated', 'IsolatedV2'):
                capacity = sku.get('capacity', 1)
                sku_name = sku.get('name', '')
                monthly_cost = self.APP_SERVICE_PRICING.get(sku_name, 5000) * capacity

                self._add_recommendation(
                    category='Reservations',
                    resource_name=plan.get('name', ''),
                    resource_type='App Service Plan',
                    resource_id=plan.get('id', ''),
                    action='BUY_RESERVATION',
                    description=f'App Service Plan ({sku_name} x{capacity}) running consistently. '
                               f'1-year RI saves ~30%, 3-year RI saves ~50%. '
                               f'Current monthly: ~₹{monthly_cost:,.0f}.',
                    estimated_monthly_savings_inr=monthly_cost * 0.35,
                    effort='LOW', risk='LOW', priority=1,
                    arm_change=None
                )

    # ── Monitoring & Logging Costs ──────────────────────────────────────

    def analyze_monitoring(self, monitoring_data: Dict) -> None:
        """Analyze monitoring/logging costs."""
        for law in monitoring_data.get('log_analytics', []):
            sku_name = law.get('sku', {}).get('name', '')
            retention = law.get('retentionInDays', 30)

            if retention > 90:
                self._add_recommendation(
                    category='Monitoring',
                    resource_name=law.get('name', ''),
                    resource_type='Log Analytics',
                    resource_id=law.get('id', ''),
                    action='REDUCE_RETENTION',
                    description=f'Log retention set to {retention} days. '
                               f'Reduce to 30-90 days and archive to Storage for long-term. '
                               f'Each GB retained costs ₹20+/month.',
                    estimated_monthly_savings_inr=5000,
                    effort='LOW', risk='LOW', priority=3,
                    arm_change=None
                )

        # App Insights can generate massive data volumes
        for ai in monitoring_data.get('app_insights', []):
            self._add_recommendation(
                category='Monitoring',
                resource_name=ai.get('name', ''),
                resource_type='Application Insights',
                resource_id=ai.get('id', ''),
                action='EVALUATE_SAMPLING',
                description=f'Review App Insights data volume. Enable sampling to reduce '
                           f'ingestion by 80-90% while maintaining statistical accuracy. '
                           f'Also review: daily cap, smart detection rules, continuous export.',
                estimated_monthly_savings_inr=8000,
                effort='LOW', risk='LOW', priority=3,
                arm_change=None
            )

    # ── Tag Governance ──────────────────────────────────────────────────

    def analyze_tags(self, tag_data: Dict) -> None:
        """Analyze tag governance for cost allocation."""
        untagged_pct = tag_data.get('untagged_percentage', 0)

        if untagged_pct > 20:
            self._add_recommendation(
                category='Governance',
                resource_name='All Resources',
                resource_type='Tags',
                resource_id='',
                action='IMPLEMENT_TAGGING',
                description=f'{untagged_pct}% of resources are untagged. '
                           f'Implement mandatory tags (Environment, Team, CostCenter, Project) '
                           f'via Azure Policy. This blocks cost allocation and accountability.',
                estimated_monthly_savings_inr=0,
                effort='MEDIUM', risk='LOW', priority=2,
                arm_change=None
            )

    # ── Dev/Test Environment Analysis ───────────────────────────────────

    def analyze_environments(self, all_resources: List[Dict]) -> None:
        """Identify non-production resources that should be scheduled."""
        env_keywords = {
            'dev': ['dev', 'develop', 'development'],
            'test': ['test', 'testing', 'qa', 'quality'],
            'staging': ['stag', 'staging', 'uat', 'preprod', 'pre-prod'],
            'demo': ['demo', 'sandbox', 'poc', 'proof'],
        }

        non_prod_resources = []
        for resource in all_resources:
            name = (resource.get('name', '') + ' ' +
                   resource.get('resourceGroup', '')).lower()
            tags = resource.get('tags', {}) or {}
            env_tag = (tags.get('environment', '') + tags.get('env', '') +
                      tags.get('Environment', '')).lower()

            for env_type, keywords in env_keywords.items():
                if any(kw in name or kw in env_tag for kw in keywords):
                    non_prod_resources.append({
                        'name': resource.get('name'),
                        'type': resource.get('type'),
                        'resource_group': resource.get('resourceGroup'),
                        'environment': env_type,
                    })
                    break

        if non_prod_resources:
            self._add_recommendation(
                category='Scheduling',
                resource_name=f'{len(non_prod_resources)} non-prod resources',
                resource_type='Multiple',
                resource_id='',
                action='SCHEDULE_SHUTDOWN',
                description=f'Found {len(non_prod_resources)} non-production resources '
                           f'(dev/test/staging/demo). Schedule auto-shutdown '
                           f'6PM-9AM IST + weekends = 70% runtime reduction. '
                           f'Use Azure Automation or DevTest Labs.',
                estimated_monthly_savings_inr=len(non_prod_resources) * 2000,
                effort='MEDIUM', risk='LOW', priority=1,
                arm_change=None
            )

    # ── Master Analyzer ─────────────────────────────────────────────────

    def analyze_all(self, discovery_data: Dict, cost_data: Dict,
                   metrics_data: Dict) -> Dict:
        """Alias for run_full_analysis (used by main orchestrator)."""
        return self.run_full_analysis(discovery_data, metrics_data)

    def run_full_analysis(self, discovery_data: Dict, metrics_data: Dict) -> Dict:
        """Run all optimizations and return ranked recommendations."""
        print("\n  Running optimization analysis...")

        for sub_id, sub_data in discovery_data.get('subscriptions', {}).items():
            # App Services
            app_svc = sub_data.get('compute', {}).get('app_services', {})
            self.analyze_app_services(app_svc, metrics_data)

            # VMs
            vm_data = sub_data.get('compute', {}).get('virtual_machines', {})
            self.analyze_virtual_machines(vm_data, metrics_data)

            # Networking
            self.analyze_networking(sub_data.get('networking', {}), metrics_data)

            # Storage
            self.analyze_storage(sub_data.get('storage', {}), metrics_data)

            # Databases
            self.analyze_databases(sub_data.get('databases', {}), metrics_data)

            # Reservations
            self.analyze_reservation_opportunities(
                sub_data, sub_data.get('reservations', {}))

            # Monitoring
            self.analyze_monitoring(sub_data.get('monitoring', {}))

            # Tags
            self.analyze_tags(sub_data.get('tags', {}))

            # Environments
            self.analyze_environments(sub_data.get('all_resources', []))

        # Sort by priority then by savings
        self.recommendations.sort(
            key=lambda r: (r['priority'], -r['estimated_monthly_savings_inr'])
        )

        # Calculate totals
        total_savings = sum(r['estimated_monthly_savings_inr'] for r in self.recommendations)
        by_category = {}
        for r in self.recommendations:
            cat = r['category']
            by_category[cat] = by_category.get(cat, 0) + r['estimated_monthly_savings_inr']

        result = {
            'total_recommendations': len(self.recommendations),
            'total_estimated_monthly_savings_inr': total_savings,
            'total_estimated_annual_savings_inr': total_savings * 12,
            'savings_by_category': by_category,
            'recommendations': self.recommendations,
            'analysis_timestamp': datetime.utcnow().isoformat(),
        }

        print(f"  Found {len(self.recommendations)} optimization opportunities")
        print(f"  Estimated monthly savings: ₹{total_savings:,.0f}")
        print(f"  Estimated annual savings:  ₹{total_savings * 12:,.0f}")

        return result
