"""
Azure FinOps Audit - Resource Discovery Engine
===============================================
Full-depth discovery of ALL Azure resources, configurations, and utilization.
Runs async with parallel API calls for 2-hour completion target.
"""

import asyncio
import json
import subprocess
import time
import sys
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from concurrent.futures import ThreadPoolExecutor


class AzureDiscoveryEngine:
    """
    Master discovery engine that enumerates every resource across all subscriptions.
    Uses Azure CLI under the hood (must be logged in: `az login`).
    """

    RESOURCE_CATEGORIES = {
        'compute': [
            'Microsoft.Compute/virtualMachines',
            'Microsoft.Compute/virtualMachineScaleSets',
            'Microsoft.Web/sites',           # App Services
            'Microsoft.Web/serverFarms',     # App Service Plans
            'Microsoft.ContainerService/managedClusters',  # AKS
            'Microsoft.ContainerInstance/containerGroups',
            'Microsoft.Batch/batchAccounts',
            'Microsoft.Web/staticSites',
        ],
        'networking': [
            'Microsoft.Network/virtualNetworks',
            'Microsoft.Network/networkSecurityGroups',
            'Microsoft.Network/publicIPAddresses',
            'Microsoft.Network/loadBalancers',
            'Microsoft.Network/applicationGateways',
            'Microsoft.Network/azureFirewalls',
            'Microsoft.Network/expressRouteCircuits',
            'Microsoft.Network/vpnGateways',
            'Microsoft.Network/natGateways',
            'Microsoft.Network/privateDnsZones',
            'Microsoft.Network/privateEndpoints',
            'Microsoft.Network/networkInterfaces',
            'Microsoft.Network/routeTables',
            'Microsoft.Network/trafficManagerProfiles',
            'Microsoft.Cdn/profiles',
            'Microsoft.Network/frontDoors',
            'Microsoft.Network/bastionHosts',
            'Microsoft.Network/ddosProtectionPlans',
        ],
        'storage': [
            'Microsoft.Storage/storageAccounts',
            'Microsoft.StorageCache/caches',
            'Microsoft.NetApp/netAppAccounts',
        ],
        'database': [
            'Microsoft.Sql/servers',
            'Microsoft.DBforMySQL/flexibleServers',
            'Microsoft.DBforPostgreSQL/flexibleServers',
            'Microsoft.DocumentDB/databaseAccounts',  # CosmosDB
            'Microsoft.Cache/Redis',
            'Microsoft.Cache/redisEnterprise',
            'Microsoft.Sql/managedInstances',
        ],
        'analytics': [
            'Microsoft.Synapse/workspaces',
            'Microsoft.Databricks/workspaces',
            'Microsoft.HDInsight/clusters',
            'Microsoft.StreamAnalytics/streamingJobs',
            'Microsoft.EventHub/namespaces',
            'Microsoft.ServiceBus/namespaces',
        ],
        'ai_ml': [
            'Microsoft.CognitiveServices/accounts',
            'Microsoft.MachineLearningServices/workspaces',
            'Microsoft.Search/searchServices',
            'Microsoft.BotService/botServices',
        ],
        'monitoring': [
            'Microsoft.Insights/components',         # App Insights
            'Microsoft.OperationalInsights/workspaces',  # Log Analytics
            'Microsoft.Insights/actionGroups',
            'Microsoft.AlertsManagement/smartDetectorAlertRules',
        ],
        'security': [
            'Microsoft.KeyVault/vaults',
            'Microsoft.ManagedIdentity/userAssignedIdentities',
        ],
        'integration': [
            'Microsoft.Logic/workflows',
            'Microsoft.ApiManagement/service',
            'Microsoft.SignalRService/SignalR',
            'Microsoft.Web/connections',
        ],
        'containers': [
            'Microsoft.ContainerRegistry/registries',
            'Microsoft.App/containerApps',
            'Microsoft.App/managedEnvironments',
        ],
        'backup': [
            'Microsoft.RecoveryServices/vaults',
        ],
        'automation': [
            'Microsoft.Automation/automationAccounts',
        ],
        'communication': [
            'Microsoft.Communication/communicationServices',
            'Microsoft.Communication/emailServices',
        ],
        'arc': [
            'Microsoft.HybridCompute/machines',
            'Microsoft.HybridCompute/machines/extensions',
            'Microsoft.HybridKubernetes/connectedClusters',
        ],
        'foundry': [
            'Microsoft.CognitiveServices/accounts',  # AI Foundry / Foundry Tools
            'Microsoft.MachineLearningServices/workspaces',
        ],
    }

    def __init__(self, logger=None):
        self.logger = logger
        self._executor = ThreadPoolExecutor(max_workers=20)
        self.discovery_results = {}
        self.errors = []

    def _log(self, level, msg, data=None):
        if self.logger:
            self.logger.log(level, 'discovery', msg, data)
        ts = datetime.now().strftime('%H:%M:%S')
        print(f"  [{ts}] [{level}] {msg}")

    def _az_cli(self, command: str, timeout: int = 120) -> Dict:
        """Execute Azure CLI command and return parsed JSON."""
        try:
            result = subprocess.run(
                f"az {command} --output json",
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            if result.returncode != 0:
                self.errors.append({
                    'command': command,
                    'error': result.stderr[:500]
                })
                return None
            if result.stdout.strip():
                return json.loads(result.stdout)
            return None
        except subprocess.TimeoutExpired:
            self.errors.append({'command': command, 'error': 'Timeout'})
            return None
        except json.JSONDecodeError:
            self.errors.append({'command': command, 'error': 'JSON parse error'})
            return None

    # ── Phase 1: Subscription & Account Discovery ───────────────────────

    def discover_subscriptions(self) -> List[Dict]:
        """Discover all accessible subscriptions."""
        self._log('INFO', 'Discovering subscriptions...')
        subs = self._az_cli('account list') or []
        self._log('INFO', f'Found {len(subs)} subscription(s)')
        return subs

    def discover_account_info(self) -> Dict:
        """Get current account context."""
        return self._az_cli('account show') or {}

    # ── Phase 2: Full Resource Enumeration ──────────────────────────────

    def discover_all_resources(self, subscription_id: str) -> List[Dict]:
        """Enumerate every resource in a subscription."""
        self._log('INFO', f'Enumerating all resources in subscription {subscription_id[:8]}...')
        resources = self._az_cli(
            f'resource list --subscription {subscription_id}'
        ) or []
        self._log('INFO', f'Found {len(resources)} total resources')
        return resources

    def discover_resource_groups(self, subscription_id: str) -> List[Dict]:
        """List all resource groups."""
        return self._az_cli(
            f'group list --subscription {subscription_id}'
        ) or []

    # ── Phase 3: Compute Deep Dive ──────────────────────────────────────

    def discover_app_services(self, subscription_id: str) -> Dict:
        """Deep discovery of App Service Plans and Web Apps."""
        self._log('INFO', 'Discovering App Service Plans...')
        result = {'plans': [], 'apps': [], 'slots': []}

        # App Service Plans (the billing entities)
        plans = self._az_cli(
            f'appservice plan list --subscription {subscription_id}'
        ) or []

        for plan in plans:
            plan_name = plan.get('name', '')
            rg = plan.get('resourceGroup', '')

            # Get plan details including SKU and worker count
            detail = self._az_cli(
                f'appservice plan show --name {plan_name} --resource-group {rg} '
                f'--subscription {subscription_id}'
            )
            if detail:
                plan['detail'] = detail

            # Get apps on this plan
            apps = self._az_cli(
                f'webapp list --resource-group {rg} '
                f'--subscription {subscription_id} '
                f'--query "[?appServicePlanId!=null]"'
            ) or []
            plan['apps_on_plan'] = [a.get('name') for a in apps
                                    if plan_name in (a.get('appServicePlanId', '') or '')]

        result['plans'] = plans

        # All web apps
        apps = self._az_cli(
            f'webapp list --subscription {subscription_id}'
        ) or []
        result['apps'] = apps

        # Deployment slots (hidden cost multiplier)
        for app in apps[:50]:  # Limit to avoid timeout
            app_name = app.get('name', '')
            rg = app.get('resourceGroup', '')
            slots = self._az_cli(
                f'webapp deployment slot list --name {app_name} '
                f'--resource-group {rg} --subscription {subscription_id}'
            ) or []
            if slots:
                result['slots'].extend([{
                    'app': app_name,
                    'slot': s.get('name'),
                    'state': s.get('state')
                } for s in slots])

        self._log('INFO', f'Found {len(result["plans"])} plans, '
                  f'{len(result["apps"])} apps, {len(result["slots"])} slots')
        return result

    def discover_virtual_machines(self, subscription_id: str) -> Dict:
        """Deep VM discovery with sizes, states, and utilization config."""
        self._log('INFO', 'Discovering Virtual Machines...')
        result = {'vms': [], 'scale_sets': []}

        vms = self._az_cli(
            f'vm list --subscription {subscription_id} --show-details'
        ) or []
        result['vms'] = vms

        vmss = self._az_cli(
            f'vmss list --subscription {subscription_id}'
        ) or []
        result['scale_sets'] = vmss

        self._log('INFO', f'Found {len(vms)} VMs, {len(vmss)} scale sets')
        return result

    def discover_aks_clusters(self, subscription_id: str) -> List[Dict]:
        """Discover AKS clusters with node pool details."""
        self._log('INFO', 'Discovering AKS clusters...')
        clusters = self._az_cli(
            f'aks list --subscription {subscription_id}'
        ) or []

        for cluster in clusters:
            name = cluster.get('name', '')
            rg = cluster.get('resourceGroup', '')
            # Get node pools
            pools = self._az_cli(
                f'aks nodepool list --cluster-name {name} '
                f'--resource-group {rg} --subscription {subscription_id}'
            ) or []
            cluster['node_pools'] = pools

        self._log('INFO', f'Found {len(clusters)} AKS cluster(s)')
        return clusters

    def discover_container_apps(self, subscription_id: str) -> List[Dict]:
        """Discover Container Apps and environments."""
        self._log('INFO', 'Discovering Container Apps...')
        apps = self._az_cli(
            f'containerapp list --subscription {subscription_id}'
        ) or []
        self._log('INFO', f'Found {len(apps)} Container App(s)')
        return apps

    def discover_functions(self, subscription_id: str) -> List[Dict]:
        """Discover Azure Functions."""
        self._log('INFO', 'Discovering Azure Functions...')
        funcs = self._az_cli(
            f'functionapp list --subscription {subscription_id}'
        ) or []
        self._log('INFO', f'Found {len(funcs)} Function App(s)')
        return funcs

    # ── Phase 4: Networking Deep Dive ───────────────────────────────────

    def discover_network_topology(self, subscription_id: str) -> Dict:
        """Complete network topology discovery."""
        self._log('INFO', 'Discovering network topology...')
        topology = {}

        # VNets and subnets
        vnets = self._az_cli(
            f'network vnet list --subscription {subscription_id}'
        ) or []
        topology['vnets'] = vnets

        # NSGs
        nsgs = self._az_cli(
            f'network nsg list --subscription {subscription_id}'
        ) or []
        topology['nsgs'] = nsgs

        # Public IPs (each one costs money!)
        pips = self._az_cli(
            f'network public-ip list --subscription {subscription_id}'
        ) or []
        topology['public_ips'] = pips

        # Load Balancers
        lbs = self._az_cli(
            f'network lb list --subscription {subscription_id}'
        ) or []
        topology['load_balancers'] = lbs

        # Application Gateways (expensive!)
        appgws = self._az_cli(
            f'network application-gateway list --subscription {subscription_id}'
        ) or []
        topology['app_gateways'] = appgws

        # Azure Firewall (very expensive)
        firewalls = self._az_cli(
            f'network firewall list --subscription {subscription_id}'
        ) or []
        topology['firewalls'] = firewalls

        # NAT Gateways
        nats = self._az_cli(
            f'network nat gateway list --subscription {subscription_id}'
        ) or []
        topology['nat_gateways'] = nats

        # Private Endpoints
        pes = self._az_cli(
            f'network private-endpoint list --subscription {subscription_id}'
        ) or []
        topology['private_endpoints'] = pes

        # VPN Gateways
        vpns = self._az_cli(
            f'network vnet-gateway list --subscription {subscription_id} '
            f'--query "[].{{name:name, resourceGroup:resourceGroup, sku:sku}}"'
        ) if False else []  # Requires RG, skip in broad scan
        topology['vpn_gateways'] = vpns

        # Network Interfaces
        nics = self._az_cli(
            f'network nic list --subscription {subscription_id}'
        ) or []
        topology['network_interfaces'] = nics

        # Route Tables
        routes = self._az_cli(
            f'network route-table list --subscription {subscription_id}'
        ) or []
        topology['route_tables'] = routes

        # Front Door
        fds = self._az_cli(
            f'afd profile list --subscription {subscription_id}'
        ) or []
        topology['front_doors'] = fds

        # CDN profiles
        cdns = self._az_cli(
            f'cdn profile list --subscription {subscription_id}'
        ) or []
        topology['cdn_profiles'] = cdns

        # Bastion Hosts
        bastions = self._az_cli(
            f'network bastion list --subscription {subscription_id}'
        ) or []
        topology['bastion_hosts'] = bastions

        # DNS Zones
        dns = self._az_cli(
            f'network dns zone list --subscription {subscription_id}'
        ) or []
        topology['dns_zones'] = dns

        # Private DNS Zones
        pdns = self._az_cli(
            f'network private-dns zone list --subscription {subscription_id}'
        ) or []
        topology['private_dns_zones'] = pdns

        total = sum(len(v) for v in topology.values() if isinstance(v, list))
        self._log('INFO', f'Network topology: {total} total network resources across '
                  f'{len(topology)} categories')
        return topology

    # ── Phase 5: Storage Deep Dive ──────────────────────────────────────

    def discover_storage(self, subscription_id: str) -> Dict:
        """Storage accounts with access tiers, redundancy, and blob metrics."""
        self._log('INFO', 'Discovering storage accounts...')
        result = {'accounts': [], 'managed_disks': []}

        accounts = self._az_cli(
            f'storage account list --subscription {subscription_id}'
        ) or []
        result['accounts'] = accounts

        # Managed Disks (often orphaned after VM deletion)
        disks = self._az_cli(
            f'disk list --subscription {subscription_id}'
        ) or []
        result['managed_disks'] = disks

        # Snapshots (accumulate cost)
        snapshots = self._az_cli(
            f'snapshot list --subscription {subscription_id}'
        ) or []
        result['snapshots'] = snapshots

        self._log('INFO', f'Found {len(accounts)} storage accounts, '
                  f'{len(disks)} managed disks, {len(snapshots)} snapshots')
        return result

    # ── Phase 6: Database Deep Dive ─────────────────────────────────────

    def discover_databases(self, subscription_id: str) -> Dict:
        """All database services."""
        self._log('INFO', 'Discovering databases...')
        result = {}

        # SQL Servers & Databases
        sql_servers = self._az_cli(
            f'sql server list --subscription {subscription_id}'
        ) or []
        result['sql_servers'] = sql_servers

        for server in sql_servers:
            srv_name = server.get('name', '')
            rg = server.get('resourceGroup', '')
            dbs = self._az_cli(
                f'sql db list --server {srv_name} --resource-group {rg} '
                f'--subscription {subscription_id}'
            ) or []
            server['databases'] = dbs
            # Elastic Pools
            pools = self._az_cli(
                f'sql elastic-pool list --server {srv_name} --resource-group {rg} '
                f'--subscription {subscription_id}'
            ) or []
            server['elastic_pools'] = pools

        # CosmosDB
        cosmos = self._az_cli(
            f'cosmosdb list --subscription {subscription_id}'
        ) or []
        result['cosmosdb'] = cosmos

        # MySQL Flexible
        mysql = self._az_cli(
            f'mysql flexible-server list --subscription {subscription_id}'
        ) or []
        result['mysql'] = mysql

        # PostgreSQL Flexible
        pgsql = self._az_cli(
            f'postgres flexible-server list --subscription {subscription_id}'
        ) or []
        result['postgresql'] = pgsql

        # Redis Cache
        redis = self._az_cli(
            f'redis list --subscription {subscription_id}'
        ) or []
        result['redis'] = redis

        self._log('INFO', f'Found databases: SQL={len(sql_servers)}, '
                  f'Cosmos={len(cosmos)}, MySQL={len(mysql)}, '
                  f'PgSQL={len(pgsql)}, Redis={len(redis)}')
        return result

    # ── Phase 7: AI/ML & Cognitive Services ─────────────────────────────

    def discover_ai_services(self, subscription_id: str) -> Dict:
        """AI and cognitive services."""
        self._log('INFO', 'Discovering AI/ML services...')
        result = {}

        cognitive = self._az_cli(
            f'cognitiveservices account list --subscription {subscription_id}'
        ) or []
        result['cognitive_services'] = cognitive

        search = self._az_cli(
            f'search service list --subscription {subscription_id}'
        ) or []
        result['search_services'] = search

        self._log('INFO', f'Found {len(cognitive)} cognitive services, '
                  f'{len(search)} search services')
        return result

    # ── Phase 8: Monitoring & Observability ─────────────────────────────

    def discover_monitoring(self, subscription_id: str) -> Dict:
        """Log Analytics, App Insights, and monitoring config."""
        self._log('INFO', 'Discovering monitoring resources...')
        result = {}

        # Log Analytics Workspaces
        law = self._az_cli(
            f'monitor log-analytics workspace list --subscription {subscription_id}'
        ) or []
        result['log_analytics'] = law

        # App Insights
        ai = self._az_cli(
            f'monitor app-insights component list --subscription {subscription_id}'
        ) or []
        result['app_insights'] = ai

        # Diagnostic Settings (per resource - expensive at scale)
        result['diagnostic_settings_note'] = (
            'Per-resource diagnostic settings require individual resource queries. '
            'Checked during optimization analysis phase.'
        )

        self._log('INFO', f'Found {len(law)} Log Analytics, {len(ai)} App Insights')
        return result

    # ── Phase 9: Security & Identity ────────────────────────────────────

    def discover_security(self, subscription_id: str) -> Dict:
        """Key Vaults, Managed Identities, RBAC."""
        self._log('INFO', 'Discovering security resources...')
        result = {}

        keyvaults = self._az_cli(
            f'keyvault list --subscription {subscription_id}'
        ) or []
        result['key_vaults'] = keyvaults

        identities = self._az_cli(
            f'identity list --subscription {subscription_id}'
        ) or []
        result['managed_identities'] = identities

        self._log('INFO', f'Found {len(keyvaults)} Key Vaults, '
                  f'{len(identities)} Managed Identities')
        return result

    # ── Phase 10: Integration Services ──────────────────────────────────

    def discover_integration(self, subscription_id: str) -> Dict:
        """Event Hubs, Service Bus, Logic Apps, APIM."""
        self._log('INFO', 'Discovering integration services...')
        result = {}

        eventhubs = self._az_cli(
            f'eventhubs namespace list --subscription {subscription_id}'
        ) or []
        result['event_hubs'] = eventhubs

        servicebus = self._az_cli(
            f'servicebus namespace list --subscription {subscription_id}'
        ) or []
        result['service_bus'] = servicebus

        logic_apps = self._az_cli(
            f'logic workflow list --subscription {subscription_id}'
        ) or []
        result['logic_apps'] = logic_apps

        apim = self._az_cli(
            f'apim list --subscription {subscription_id}'
        ) or []
        result['api_management'] = apim

        signalr = self._az_cli(
            f'signalr list --subscription {subscription_id}'
        ) or []
        result['signalr'] = signalr

        self._log('INFO', f'Found EH={len(eventhubs)}, SB={len(servicebus)}, '
                  f'Logic={len(logic_apps)}, APIM={len(apim)}')
        return result

    # ── Phase 11: Container Registry ────────────────────────────────────

    def discover_container_registry(self, subscription_id: str) -> List[Dict]:
        """ACR instances."""
        self._log('INFO', 'Discovering Container Registries...')
        acrs = self._az_cli(
            f'acr list --subscription {subscription_id}'
        ) or []
        self._log('INFO', f'Found {len(acrs)} Container Registry(ies)')
        return acrs

    # ── Phase 12: Advisor Recommendations ───────────────────────────────

    def discover_advisor_recommendations(self, subscription_id: str) -> List[Dict]:
        """Azure Advisor cost recommendations."""
        self._log('INFO', 'Fetching Azure Advisor cost recommendations...')
        recs = self._az_cli(
            f'advisor recommendation list --subscription {subscription_id} '
            f'--category cost'
        ) or []
        self._log('INFO', f'Found {len(recs)} cost recommendation(s)')
        return recs

    # ── Phase 13: Reservation & Savings Plans ───────────────────────────

    def discover_reservations(self, subscription_id: str) -> Dict:
        """Current reservations and savings plans."""
        self._log('INFO', 'Discovering reservations...')
        result = {}

        reservations = self._az_cli(
            f'reservations list --subscription-id {subscription_id}'
        ) or []
        result['reservations'] = reservations

        self._log('INFO', f'Found {len(reservations)} reservation(s)')
        return result

    # ── Phase 14: Backup (Recovery Services) ────────────────────────────

    def discover_backup_vaults(self, subscription_id: str) -> Dict:
        """Recovery Services vaults (Azure Backup)."""
        self._log('INFO', 'Discovering Backup / Recovery Services vaults...')
        vaults = self._az_cli(
            f'backup vault list --subscription {subscription_id}'
        )
        if not vaults:
            vaults = self._resource_list(subscription_id, 'Microsoft.RecoveryServices/vaults')
        result = {'backup_vaults': vaults if isinstance(vaults, list) else [vaults] if vaults else []}
        self._log('INFO', f'Found {len(result["backup_vaults"])} Recovery Services vault(s)')
        return result

    # ── Phase 15: Automation ───────────────────────────────────────────

    def discover_automation_accounts(self, subscription_id: str) -> Dict:
        """Azure Automation accounts."""
        self._log('INFO', 'Discovering Automation accounts...')
        accounts = self._az_cli(
            f'automation account list --subscription {subscription_id}'
        )
        if not accounts:
            accounts = self._resource_list(subscription_id, 'Microsoft.Automation/automationAccounts')
        result = {'automation_accounts': accounts if isinstance(accounts, list) else [accounts] if accounts else []}
        self._log('INFO', f'Found {len(result["automation_accounts"])} Automation account(s)')
        return result

    # ── Phase 16: Communication Services (Email, etc.) ───────────────────

    def discover_communication_services(self, subscription_id: str) -> Dict:
        """Azure Communication Services and Email Communication Services."""
        self._log('INFO', 'Discovering Communication Services...')
        comm = self._resource_list(subscription_id, 'Microsoft.Communication/communicationServices')
        email = self._resource_list(subscription_id, 'Microsoft.Communication/emailServices')
        result = {
            'communication_services': comm or [],
            'email_services': email or [],
        }
        self._log('INFO', f'Found {len(result["communication_services"])} Communication, '
                  f'{len(result["email_services"])} Email service(s)')
        return result

    # ── Phase 17: Microsoft Defender for Cloud ──────────────────────────

    def discover_defender_pricing(self, subscription_id: str) -> Dict:
        """Microsoft Defender for Cloud pricing plans (subscription-level)."""
        self._log('INFO', 'Discovering Defender for Cloud pricing...')
        pricings = self._az_cli(
            f'security pricing list --subscription {subscription_id}'
        )
        result = {'defender_pricings': pricings if isinstance(pricings, list) else [pricings] if pricings else []}
        self._log('INFO', f'Found {len(result["defender_pricings"])} Defender plan(s)')
        return result

    # ── Phase 18: Azure Arc ──────────────────────────────────────────────

    def discover_arc_resources(self, subscription_id: str) -> Dict:
        """Azure Arc connected machines and Kubernetes clusters."""
        self._log('INFO', 'Discovering Azure Arc resources...')
        machines = self._resource_list(subscription_id, 'Microsoft.HybridCompute/machines')
        k8s = self._resource_list(subscription_id, 'Microsoft.HybridKubernetes/connectedClusters')
        result = {
            'arc_machines': machines or [],
            'arc_kubernetes': k8s or [],
        }
        self._log('INFO', f'Found {len(result["arc_machines"])} Arc machine(s), '
                  f'{len(result["arc_kubernetes"])} Arc K8s cluster(s)')
        return result

    # ── Phase 19: Foundry Tools / AI Foundry ───────────────────────────

    def discover_foundry_tools(self, subscription_id: str) -> Dict:
        """AI Foundry, Foundry Tools, Cognitive Services (multi-service AI)."""
        self._log('INFO', 'Discovering Foundry Tools / AI Foundry...')
        # Cognitive Services (includes Foundry-capable multi-service resources)
        cognitive = self._az_cli(
            f'cognitiveservices account list --subscription {subscription_id}'
        ) or []
        # AI Foundry specific (if provider exists)
        foundry = self._resource_list(subscription_id, 'Microsoft.AI.Foundry/accounts')
        result = {
            'cognitive_services': cognitive if isinstance(cognitive, list) else [cognitive] if cognitive else [],
            'foundry_accounts': foundry or [],
        }
        total = len(result['cognitive_services']) + len(result['foundry_accounts'])
        self._log('INFO', f'Found {total} Foundry/Cognitive resource(s)')
        return result

    def _resource_list(self, subscription_id: str, resource_type: str) -> List:
        """List resources by type via az resource list (fallback when no dedicated CLI)."""
        try:
            result = self._az_cli(
                f'resource list --subscription {subscription_id} '
                f'--resource-type "{resource_type}"'
            )
            return result if isinstance(result, list) else []
        except Exception:
            return []

    # ── Phase 20: Tags & Governance ─────────────────────────────────────

    def discover_tags(self, subscription_id: str) -> Dict:
        """Tag usage for cost allocation."""
        self._log('INFO', 'Analyzing resource tags...')
        all_resources = self._az_cli(
            f'resource list --subscription {subscription_id} '
            f'--query "[].{{name:name, type:type, tags:tags}}"'
        ) or []

        untagged = [r for r in all_resources if not r.get('tags')]
        tag_keys = set()
        for r in all_resources:
            if r.get('tags'):
                tag_keys.update(r['tags'].keys())

        result = {
            'total_resources': len(all_resources),
            'untagged_count': len(untagged),
            'untagged_percentage': round(len(untagged) / max(len(all_resources), 1) * 100, 1),
            'unique_tag_keys': sorted(list(tag_keys)),
            'untagged_resources': untagged[:100],  # Sample
        }

        self._log('INFO', f'Tags: {result["untagged_count"]}/{result["total_resources"]} '
                  f'resources untagged ({result["untagged_percentage"]}%)')
        return result

    # ── Master Discovery Orchestrator ───────────────────────────────────

    def run_full_discovery(self) -> Dict:
        """
        Execute full-depth discovery across all subscriptions.
        Returns complete inventory of Azure resources.
        """
        start_time = time.time()
        print("\n" + "=" * 70)
        print("  AZURE FINOPS AUDIT - FULL DISCOVERY")
        print("=" * 70)

        # Step 1: Subscriptions
        account = self.discover_account_info()
        subscriptions = self.discover_subscriptions()

        if not subscriptions:
            print("\n  ERROR: No subscriptions found. Run 'az login' first.")
            return {'error': 'No subscriptions found'}

        all_results = {
            'meta': {
                'discovery_started': datetime.utcnow().isoformat(),
                'account': account,
                'subscription_count': len(subscriptions),
            },
            'subscriptions': {}
        }

        for sub in subscriptions:
            sub_id = sub.get('id', '')
            sub_name = sub.get('name', 'Unknown')
            state = sub.get('state', '')

            if state != 'Enabled':
                self._log('WARN', f'Skipping disabled subscription: {sub_name}')
                continue

            print(f"\n{'─' * 60}")
            print(f"  Subscription: {sub_name}")
            print(f"  ID: {sub_id}")
            print(f"{'─' * 60}")

            # Set active subscription
            self._az_cli(f'account set --subscription {sub_id}')

            sub_results = {
                'info': sub,
                'resource_groups': self.discover_resource_groups(sub_id),
                'all_resources': self.discover_all_resources(sub_id),
                'compute': {
                    'app_services': self.discover_app_services(sub_id),
                    'virtual_machines': self.discover_virtual_machines(sub_id),
                    'aks_clusters': self.discover_aks_clusters(sub_id),
                    'container_apps': self.discover_container_apps(sub_id),
                    'functions': self.discover_functions(sub_id),
                },
                'networking': self.discover_network_topology(sub_id),
                'storage': self.discover_storage(sub_id),
                'databases': self.discover_databases(sub_id),
                'ai_services': self.discover_ai_services(sub_id),
                'monitoring': self.discover_monitoring(sub_id),
                'security': self.discover_security(sub_id),
                'integration': self.discover_integration(sub_id),
                'container_registries': self.discover_container_registry(sub_id),
                'advisor_recommendations': self.discover_advisor_recommendations(sub_id),
                'reservations': self.discover_reservations(sub_id),
                'backup': self.discover_backup_vaults(sub_id),
                'automation': self.discover_automation_accounts(sub_id),
                'communication': self.discover_communication_services(sub_id),
                'defender': self.discover_defender_pricing(sub_id),
                'arc': self.discover_arc_resources(sub_id),
                'foundry_tools': self.discover_foundry_tools(sub_id),
                'tags': self.discover_tags(sub_id),
            }

            all_results['subscriptions'][sub_id] = sub_results

        elapsed = time.time() - start_time
        all_results['meta']['discovery_completed'] = datetime.utcnow().isoformat()
        all_results['meta']['duration_seconds'] = round(elapsed, 1)
        all_results['meta']['errors'] = self.errors

        print(f"\n{'=' * 70}")
        print(f"  Discovery completed in {elapsed:.0f} seconds")
        print(f"  Errors: {len(self.errors)}")
        print(f"{'=' * 70}\n")

        return all_results

    def discover_all(self) -> Dict:
        """Alias for run_full_discovery (used by main orchestrator)."""
        return self.run_full_discovery()
