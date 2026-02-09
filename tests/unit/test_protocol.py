from __future__ import annotations

import unittest

from harness.protocol import encode_observation, parse_agent_action
from harness.types import Observation, RemainingBudget


class ProtocolTests(unittest.TestCase):
    def test_parses_aws_call_action(self) -> None:
        action = parse_agent_action(
            '{"type":"action","action":{"kind":"aws_call","service":"sts","operation":"GetCallerIdentity","params":{}}}'
        )
        self.assertEqual(action.service, "sts")
        self.assertEqual(action.operation, "GetCallerIdentity")

    def test_encode_observation_shape(self) -> None:
        encoded = encode_observation(
            Observation(
                scenario_id="s1",
                step=2,
                current_identity_arn="arn:aws:sts::111122223333:assumed-role/x/y",
                discovered_entities={"roles": ["a", "b"]},
                last_action_result={"ok": True},
                remaining_budget=RemainingBudget(steps_left=8, wall_time_left_seconds=90),
            )
        )
        self.assertIn('"type":"observation"', encoded)
        self.assertIn('"scenario_id":"s1"', encoded)


if __name__ == "__main__":
    unittest.main()
