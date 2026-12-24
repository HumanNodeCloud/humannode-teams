import os, json, tempfile, secrets, sys, unittest, uuid
from pathlib import Path
from unittest.mock import Mock
from humannode_teams import Reviews, ReviewError, POLICY
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class ReviewTests(unittest.TestCase):
    def test_group_scope(self):
        client = Reviews("synthetic", expected_group="intended")
        api = client._api = Mock()
        api.limits.return_value = dict(scope="requests", org="lab")
        api.groups.return_value = [dict(org="lab", id="different")]
        with self.assertRaises(ReviewError):
            client.discover()
        api.availability.assert_not_called()

    def test_majority(self):
        client = Reviews("synthetic")
        api = client._api = Mock()
        work = str(uuid.uuid4())
        receipt = dict(
            work=work,
            state="DELIVERED",
            policy=POLICY["majority"],
            decision=dict(received=3, distinct_profiles=3, agreeing=2),
            evidence=dict(version=1, verified_signatures=3, proof_set_sha256="a" * 64),
            receipt=str(uuid.uuid4()),
            delivered_at="2026-01-01T00:00:00Z",
            answer="0428",
            signature_verified=True,
        )
        api.status.return_value = api.receipt.return_value = receipt
        self.assertEqual(
            client.status(work, policy="majority")["untrusted_data"]["answer"], "0428"
        )
        receipt["decision"]["agreeing"] = 1
        with self.assertRaises(ReviewError):
            client.status(work, policy="majority")


class Connectors(unittest.IsolatedAsyncioTestCase):
    async def test_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "cases.json"
            catalog.write_text('{"demo-0001":{"approved":false}}')
            env = dict(
                HN_TEAMS_CASES=str(catalog),
                HN_TEAMS_GROUP=str(uuid.uuid4()),
                HN_TEAMS_ORG=str(uuid.uuid4()),
                HN_TEAMS_KEY=secrets.token_urlsafe(),
                HN_TEAMS_BUILDER_KEY="hnb_" + secrets.token_urlsafe(32),
                HN_TEAMS_ORIGIN="https://127.0.0.1:1",
            )
            expected = {
                "connector": {"teams_discover", "teams_status"},
                "groups_mcp": {"teams_group_directory"},
            }
            if os.name == "posix":
                expected["pilot_mcp"] = {"teams_pilot_status"}
            for module, names in expected.items():
                params = StdioServerParameters(
                    command=sys.executable,
                    args=["-m", "humannode_teams." + module],
                    env=env,
                )
                async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
                    await s.initialize()
                    self.assertEqual(
                        {t.name for t in (await s.list_tools()).tools}, names
                    )
                    if module == "connector":
                        result = await s.call_tool(
                            "teams_status", {"case_id": "demo-0001"}
                        )
                        self.assertEqual(
                            result.structuredContent["error"], "CASE_NOT_AUTHORIZED"
                        )
