# Azure Financial Audit — Service Discovery Coverage

All services from your bill are now discovered by the audit system.

## Discovery Coverage

| Service (from your bill) | Discovery Method | Resource Type |
|--------------------------|------------------|---------------|
| **Log Analytics** | `discover_monitoring` | `Microsoft.OperationalInsights/workspaces` |
| **SQL Database** | `discover_databases` | `Microsoft.Sql/servers`, databases, elastic pools |
| **Foundry Tools** | `discover_foundry_tools` | `Microsoft.CognitiveServices/accounts`, `Microsoft.AI.Foundry/accounts` |
| **Azure App Service** | `discover_app_services` | `Microsoft.Web/sites`, `Microsoft.Web/serverFarms` |
| **Virtual Machines** | `discover_virtual_machines` | `Microsoft.Compute/virtualMachines` |
| **Storage** | `discover_storage` | `Microsoft.Storage/storageAccounts`, disks, snapshots |
| **Azure Container Apps** | `discover_container_apps` | `Microsoft.App/containerApps` |
| **Azure Cognitive Search** | `discover_ai_services` | `Microsoft.Search/searchServices` |
| **Microsoft Defender for Cloud** | `discover_defender_pricing` | `Microsoft.Security/pricings` |
| **Azure DevOps** | Cost Management API | Billed as SaaS; captured in `cost_by_service` |
| **Azure Database for PostgreSQL** | `discover_databases` | `Microsoft.DBforPostgreSQL/flexibleServers` |
| **Container Registry** | `discover_container_registry` | `Microsoft.ContainerRegistry/registries` |
| **Redis Cache** | `discover_databases` | `Microsoft.Cache/Redis` |
| **Virtual Network** | `discover_network_topology` | `Microsoft.Network/virtualNetworks` |
| **Bandwidth** | Cost Management API | Data transfer; captured in `cost_by_service` |
| **Azure Monitor** | `discover_monitoring` | `Microsoft.Insights/components`, Log Analytics |
| **Key Vault** | `discover_security` | `Microsoft.KeyVault/vaults` |
| **API Management** | `discover_integration` | `Microsoft.ApiManagement/service` |
| **Container Instances** | `discover_all_resources` | `Microsoft.ContainerInstance/containerGroups` |
| **VPN Gateway** | `discover_network_topology` | `Microsoft.Network/vpnGateways` |
| **Virtual Machines Licenses** | Cost Management API | Captured in `cost_by_service` / `cost_by_meter` |
| **Backup** | `discover_backup_vaults` | `Microsoft.RecoveryServices/vaults` |
| **Load Balancer** | `discover_network_topology` | `Microsoft.Network/loadBalancers` |
| **Email** | `discover_communication_services` | `Microsoft.Communication/emailServices` |
| **Functions** | `discover_functions` | `Microsoft.Web/sites` (Functions) |
| **Automation** | `discover_automation_accounts` | `Microsoft.Automation/automationAccounts` |
| **SQL elastic pool** | `discover_databases` | Per SQL server: `elastic_pools` |
| **Azure database for MySQL** | `discover_databases` | `Microsoft.DBforMySQL/flexibleServers` |
| **Azure Bastion** | `discover_network_topology` | `Microsoft.Network/bastionHosts` |
| **Azure Front Door Service** | `discover_network_topology` | `az afd profile list`, `Microsoft.Cdn/profiles` |
| **Azure Kubernetes Service** | `discover_aks_clusters` | `Microsoft.ContainerService/managedClusters` |
| **Azure DNS** | `discover_network_topology` | `Microsoft.Network/dnszones` |
| **Content Delivery Network** | `discover_network_topology` | `Microsoft.Cdn/profiles` |
| **Foundry Models** | `discover_foundry_tools` | Part of Cognitive Services / AI Foundry |
| **Azure Active Directory for External Identities** | Cost Management API | Tenant-level; captured in `cost_by_service` |
| **Azure Arc** | `discover_arc_resources` | `Microsoft.HybridCompute/machines`, `Microsoft.HybridKubernetes/connectedClusters` |
| **Microsoft Entra** | Cost Management API | Tenant-level; captured in `cost_by_service` |
| **SaaS** | Cost Management API | Captured in `cost_by_service` (ServiceName) |

## Cost Capture

All services are captured in the **Cost Management API** response via `get_cost_by_service`, which groups by `ServiceName`. Azure uses these names in billing:

- Azure App Service
- Azure Container Apps
- Log Analytics
- Foundry Tools
- Container Registry
- Redis Cache
- Virtual Machines
- Storage
- Virtual Network
- Bandwidth
- Azure Monitor
- Key Vault
- Grand Total
- API Management
- Azure Cognitive Search
- Azure DevOps
- Container Instances
- VPN Gateway
- Virtual Machines Licenses
- Backup
- Load Balancer
- Email
- Functions
- Automation
- Azure Bastion
- Azure Front Door Service
- Azure Kubernetes Service
- Azure DNS
- Content Delivery Network
- Foundry Models
- Microsoft Entra
- Azure Arc
- etc.

The `cost_by_service` query returns all service names present in your billing data.
