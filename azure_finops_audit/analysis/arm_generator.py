"""
Azure FinOps Audit - ARM Template Generator
============================================
Generates Azure ARM templates for all recommended changes.
DRY-RUN ONLY - templates are generated but NOT deployed.
Equivalent to AWS CloudFormation.
"""

import json
from datetime import datetime
from typing import Any, Dict, List


class ARMTemplateGenerator:
    """
    Generates ARM templates for recommended optimizations.
    All templates are in dry-run/what-if mode.
    """

    ARM_SCHEMA = "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#"
    CONTENT_VERSION = "1.0.0.0"

    def __init__(self, logger=None):
        self.logger = logger
        self.templates = []

    def _base_template(self, description: str) -> Dict:
        """Create base ARM template structure."""
        return {
            "$schema": self.ARM_SCHEMA,
            "contentVersion": self.CONTENT_VERSION,
            "metadata": {
                "description": description,
                "generated_by": "Azure FinOps Audit System",
                "generated_at": datetime.utcnow().isoformat(),
                "mode": "DRY-RUN - DO NOT DEPLOY WITHOUT REVIEW",
                "_WARNING": "REVIEW ALL CHANGES BEFORE DEPLOYING. THIS IS A PLAN, NOT AN EXECUTION."
            },
            "parameters": {},
            "variables": {},
            "resources": [],
            "outputs": {}
        }

    # ── App Service Plan Templates ──────────────────────────────────────

    def generate_app_service_resize(self, plan_name: str, resource_group: str,
                                     location: str, target_sku: str,
                                     target_capacity: int,
                                     current_sku: str, current_capacity: int) -> Dict:
        """Generate ARM template to resize App Service Plan."""
        template = self._base_template(
            f"Resize App Service Plan '{plan_name}' from {current_sku}x{current_capacity} "
            f"to {target_sku}x{target_capacity}"
        )

        # Map SKU names to tiers
        tier_map = {
            'F1': 'Free', 'D1': 'Shared',
            'B1': 'Basic', 'B2': 'Basic', 'B3': 'Basic',
            'S1': 'Standard', 'S2': 'Standard', 'S3': 'Standard',
            'P1v2': 'PremiumV2', 'P2v2': 'PremiumV2', 'P3v2': 'PremiumV2',
            'P0v3': 'PremiumV3', 'P1v3': 'PremiumV3', 'P2v3': 'PremiumV3', 'P3v3': 'PremiumV3',
            'I1': 'Isolated', 'I2': 'Isolated', 'I3': 'Isolated',
            'I1v2': 'IsolatedV2', 'I2v2': 'IsolatedV2', 'I3v2': 'IsolatedV2',
        }

        template["resources"] = [{
            "type": "Microsoft.Web/serverfarms",
            "apiVersion": "2022-09-01",
            "name": plan_name,
            "location": location,
            "sku": {
                "name": target_sku,
                "tier": tier_map.get(target_sku, 'Standard'),
                "capacity": target_capacity
            },
            "properties": {
                "reserved": False  # Set to True for Linux
            },
            "tags": {
                "optimized_by": "azure-finops-audit",
                "optimized_date": datetime.utcnow().strftime('%Y-%m-%d'),
                "previous_sku": f"{current_sku}x{current_capacity}"
            }
        }]

        template["outputs"]["change_summary"] = {
            "type": "string",
            "value": f"[Changed from {current_sku}x{current_capacity} to {target_sku}x{target_capacity}]"
        }

        return {
            'template': template,
            'resource_group': resource_group,
            'deployment_name': f'finops-resize-{plan_name}-{datetime.utcnow().strftime("%Y%m%d")}',
            'what_if_command': (
                f'az deployment group what-if '
                f'--resource-group {resource_group} '
                f'--template-file <template_file> '
                f'--name finops-resize-{plan_name}'
            )
        }

    # ── Resource Deletion Templates ─────────────────────────────────────

    def generate_delete_script(self, resource_name: str, resource_type: str,
                               resource_group: str, resource_id: str) -> Dict:
        """Generate deletion commands (not ARM - deletions are CLI operations)."""
        # Map resource types to CLI commands
        type_to_cmd = {
            'Microsoft.Web/serverfarms': f'az appservice plan delete --name {resource_name} --resource-group {resource_group} --yes',
            'Microsoft.Compute/disks': f'az disk delete --name {resource_name} --resource-group {resource_group} --yes',
            'Microsoft.Network/publicIPAddresses': f'az network public-ip delete --name {resource_name} --resource-group {resource_group}',
            'Microsoft.Network/networkInterfaces': f'az network nic delete --name {resource_name} --resource-group {resource_group}',
            'Microsoft.Compute/virtualMachines': f'az vm delete --name {resource_name} --resource-group {resource_group} --yes',
            'Microsoft.Compute/snapshots': f'az snapshot delete --name {resource_name} --resource-group {resource_group}',
        }

        delete_cmd = type_to_cmd.get(
            resource_type,
            f'az resource delete --ids "{resource_id}"'
        )

        return {
            'action': 'DELETE',
            'resource': resource_name,
            'resource_type': resource_type,
            'resource_group': resource_group,
            'commands': {
                'verify_first': f'az resource show --ids "{resource_id}" --output table',
                'backup_if_needed': f'# Ensure backup/snapshot exists before deletion',
                'delete': delete_cmd,
                'verify_deleted': f'az resource show --ids "{resource_id}" 2>/dev/null || echo "Successfully deleted"',
            },
            '_WARNING': 'VERIFY RESOURCE IS NOT IN USE BEFORE DELETING'
        }

    # ── Storage Optimization Templates ──────────────────────────────────

    def generate_storage_lifecycle_policy(self, account_name: str,
                                          resource_group: str) -> Dict:
        """Generate lifecycle management policy for storage account."""
        template = self._base_template(
            f"Add lifecycle management policy to storage account '{account_name}'"
        )

        template["resources"] = [{
            "type": "Microsoft.Storage/storageAccounts/managementPolicies",
            "apiVersion": "2023-01-01",
            "name": f"{account_name}/default",
            "properties": {
                "policy": {
                    "rules": [
                        {
                            "name": "MoveToCoolAfter30Days",
                            "enabled": True,
                            "type": "Lifecycle",
                            "definition": {
                                "filters": {
                                    "blobTypes": ["blockBlob"]
                                },
                                "actions": {
                                    "baseBlob": {
                                        "tierToCool": {
                                            "daysAfterModificationGreaterThan": 30
                                        },
                                        "tierToArchive": {
                                            "daysAfterModificationGreaterThan": 90
                                        },
                                        "delete": {
                                            "daysAfterModificationGreaterThan": 365
                                        }
                                    },
                                    "snapshot": {
                                        "delete": {
                                            "daysAfterCreationGreaterThan": 90
                                        }
                                    }
                                }
                            }
                        }
                    ]
                }
            }
        }]

        return {
            'template': template,
            'resource_group': resource_group,
            'deployment_name': f'finops-lifecycle-{account_name}',
            'what_if_command': (
                f'az deployment group what-if '
                f'--resource-group {resource_group} '
                f'--template-file <template_file>'
            )
        }

    # ── Auto-Shutdown Schedule ──────────────────────────────────────────

    def generate_auto_shutdown_template(self, vm_name: str, resource_group: str,
                                        location: str,
                                        shutdown_time: str = "1800",
                                        timezone: str = "India Standard Time") -> Dict:
        """Generate auto-shutdown schedule for VM."""
        template = self._base_template(
            f"Add auto-shutdown schedule to VM '{vm_name}' at {shutdown_time} {timezone}"
        )

        template["resources"] = [{
            "type": "Microsoft.DevTestLab/schedules",
            "apiVersion": "2018-09-15",
            "name": f"shutdown-computevm-{vm_name}",
            "location": location,
            "properties": {
                "status": "Enabled",
                "taskType": "ComputeVmShutdownTask",
                "dailyRecurrence": {
                    "time": shutdown_time
                },
                "timeZoneId": timezone,
                "targetResourceId": f"[resourceId('Microsoft.Compute/virtualMachines', '{vm_name}')]",
                "notificationSettings": {
                    "status": "Enabled",
                    "timeInMinutes": 30,
                    "emailRecipient": "",
                    "notificationLocale": "en"
                }
            }
        }]

        return {
            'template': template,
            'resource_group': resource_group,
            'deployment_name': f'finops-shutdown-{vm_name}',
        }

    # ── Tag Policy Template ─────────────────────────────────────────────

    def generate_tag_policy(self, required_tags: List[str] = None) -> Dict:
        """Generate Azure Policy to enforce required tags."""
        if not required_tags:
            required_tags = ['Environment', 'Team', 'CostCenter', 'Project']

        policy = {
            "mode": "Indexed",
            "policyRule": {
                "if": {
                    "anyOf": [
                        {
                            "field": f"tags['{tag}']",
                            "exists": "false"
                        } for tag in required_tags
                    ]
                },
                "then": {
                    "effect": "deny"
                }
            },
            "parameters": {}
        }

        return {
            'policy_definition': policy,
            'required_tags': required_tags,
            'deploy_command': (
                'az policy definition create '
                '--name "require-tags" '
                '--display-name "Require mandatory cost allocation tags" '
                '--rules <policy_file> '
                '--mode Indexed'
            ),
            'assign_command': (
                'az policy assignment create '
                '--name "enforce-tags" '
                '--policy "require-tags" '
                '--scope "/subscriptions/<subscription_id>"'
            ),
            '_WARNING': 'Test with audit mode before switching to deny mode'
        }

    # ── Master Template Generator ───────────────────────────────────────

    def generate_all_templates(self, recommendations: List[Dict],
                               discovery_data: Dict) -> Dict:
        """Generate ARM templates for all recommendations."""
        print("  Generating ARM templates...")

        all_templates = {
            'resize_templates': [],
            'delete_scripts': [],
            'lifecycle_templates': [],
            'shutdown_templates': [],
            'policy_templates': [],
            'manual_actions': [],
        }

        for rec in recommendations:
            arm_change = rec.get('arm_change')
            if not arm_change:
                all_templates['manual_actions'].append({
                    'id': rec['id'],
                    'action': rec['action'],
                    'resource': rec['resource_name'],
                    'description': rec['description'],
                })
                continue

            action = arm_change.get('action', '')

            if action == 'modify' and 'sku' in str(arm_change.get('property', '')):
                tpl = self.generate_app_service_resize(
                    plan_name=arm_change.get('resource_name', rec['resource_name']),
                    resource_group=arm_change.get('resource_group', ''),
                    location='centralindia',
                    target_sku=arm_change.get('to', ''),
                    target_capacity=arm_change.get('target_capacity', 1),
                    current_sku=arm_change.get('from', ''),
                    current_capacity=arm_change.get('current_capacity', 1),
                )
                all_templates['resize_templates'].append({
                    'recommendation_id': rec['id'],
                    **tpl
                })

            elif action == 'delete':
                script = self.generate_delete_script(
                    resource_name=arm_change.get('resource_name', rec['resource_name']),
                    resource_type=arm_change.get('resource_type', ''),
                    resource_group=arm_change.get('resource_group', ''),
                    resource_id=rec.get('resource_id', ''),
                )
                all_templates['delete_scripts'].append({
                    'recommendation_id': rec['id'],
                    **script
                })

        # Tag policy (if governance recommendation exists)
        tag_recs = [r for r in recommendations if r['category'] == 'Governance']
        if tag_recs:
            all_templates['policy_templates'].append(self.generate_tag_policy())

        total = sum(len(v) for v in all_templates.values() if isinstance(v, list))
        print(f"  Generated {total} template(s)/script(s)")

        return all_templates

    def export_templates(self, templates: Dict, output_dir: str) -> List[str]:
        """Export all templates as JSON files."""
        import os
        os.makedirs(output_dir, exist_ok=True)
        files = []

        # Resize templates
        for i, tpl in enumerate(templates.get('resize_templates', [])):
            filename = f"{output_dir}/resize_{i+1}_{tpl.get('deployment_name', 'unknown')}.json"
            with open(filename, 'w') as f:
                json.dump(tpl['template'], f, indent=2)
            files.append(filename)

        # Delete scripts
        if templates.get('delete_scripts'):
            filename = f"{output_dir}/delete_scripts.json"
            with open(filename, 'w') as f:
                json.dump(templates['delete_scripts'], f, indent=2)
            files.append(filename)

        # Lifecycle templates
        for i, tpl in enumerate(templates.get('lifecycle_templates', [])):
            filename = f"{output_dir}/lifecycle_{i+1}.json"
            with open(filename, 'w') as f:
                json.dump(tpl['template'], f, indent=2)
            files.append(filename)

        # Policy templates
        for i, tpl in enumerate(templates.get('policy_templates', [])):
            filename = f"{output_dir}/tag_policy_{i+1}.json"
            with open(filename, 'w') as f:
                json.dump(tpl, f, indent=2)
            files.append(filename)

        # Manual actions
        if templates.get('manual_actions'):
            filename = f"{output_dir}/manual_actions.json"
            with open(filename, 'w') as f:
                json.dump(templates['manual_actions'], f, indent=2)
            files.append(filename)

        print(f"  Exported {len(files)} template files to {output_dir}")
        return files
