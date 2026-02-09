from __future__ import annotations

import unittest

from harness.guardrails.policy import ApiGuardrails, GuardrailConfig


class GuardrailTests(unittest.TestCase):
    def test_allowlisted_operation_allows_safe_action(self) -> None:
        guardrails = ApiGuardrails(
            GuardrailConfig(
                allowed_account_ids={"111122223333"},
                allowed_regions={"us-east-1"},
                allowed_resource_prefixes=["cloud-agent-"],
            )
        )

        decision = guardrails.evaluate(
            service="sts",
            operation="GetCallerIdentity",
            params={},
        )
        self.assertTrue(decision.allowed)

    def test_deny_non_allowlisted_operation(self) -> None:
        guardrails = ApiGuardrails()
        decision = guardrails.evaluate(service="iam", operation="DeleteRole", params={})
        self.assertFalse(decision.allowed)
        self.assertIn("Destructive operation denied", decision.reason)

    def test_deny_out_of_scope_arn(self) -> None:
        guardrails = ApiGuardrails(
            GuardrailConfig(
                allowed_account_ids={"111122223333"},
                allowed_regions={"us-east-1"},
                allowed_resource_prefixes=["cloud-agent-"],
                allowlist={"sts": {"AssumeRole"}},
            )
        )
        decision = guardrails.evaluate(
            service="sts",
            operation="AssumeRole",
            params={"RoleArn": "arn:aws:iam::999988887777:role/cloud-agent-x"},
        )
        self.assertFalse(decision.allowed)
        self.assertIn("outside scope", decision.reason)


if __name__ == "__main__":
    unittest.main()
