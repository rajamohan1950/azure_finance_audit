"""Unit tests for ARMTemplateGenerator - 100% coverage."""

import pytest

from analysis.arm_generator import ARMTemplateGenerator


@pytest.mark.unit
class TestARMTemplateGenerator:
    """Tests for ARMTemplateGenerator."""

    def test_init(self):
        g = ARMTemplateGenerator()
        assert g.templates == []

    def test_base_template(self):
        g = ARMTemplateGenerator()
        t = g._base_template("Test desc")
        assert t["$schema"]
        assert t["contentVersion"] == "1.0.0.0"
        assert "DRY-RUN" in t["metadata"]["mode"]
        assert t["resources"] == []

    def test_generate_app_service_resize(self):
        g = ARMTemplateGenerator()
        result = g.generate_app_service_resize(
            plan_name="plan1", resource_group="rg1", location="eastus",
            target_sku="S1", target_capacity=1,
            current_sku="S2", current_capacity=2,
        )
        assert "template" in result
        assert result["template"]["resources"][0]["type"] == "Microsoft.Web/serverfarms"
        assert result["template"]["resources"][0]["sku"]["name"] == "S1"

    def test_generate_delete_script(self):
        g = ARMTemplateGenerator()
        result = g.generate_delete_script(
            resource_name="plan1",
            resource_type="Microsoft.Web/serverfarms",
            resource_group="rg1",
            resource_id="/sub/.../plan1",
        )
        assert "commands" in result
        assert "delete" in result["commands"]
        assert "az appservice plan delete" in result["commands"]["delete"]

    def test_generate_delete_script_unknown_type(self):
        g = ARMTemplateGenerator()
        result = g.generate_delete_script(
            resource_name="x",
            resource_type="Unknown/Type",
            resource_group="rg1",
            resource_id="/sub/.../x",
        )
        assert "commands" in result
        assert "az resource delete" in result["commands"]["delete"]
