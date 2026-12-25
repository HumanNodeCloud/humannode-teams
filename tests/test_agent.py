import unittest, tempfile, uuid, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock
from humannode_teams.agent import Agent, build, ReviewError


class AgentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "db"
        self.b = Mock(org=str(uuid.uuid4()))
        self.a, self.z = str(uuid.uuid4()), str(uuid.uuid4())
        self.b.directory.return_value = dict(
            can_dispatch=True,
            groups=[
                dict(id=self.a, modifiable=True, source_members=["d", "c", "b"]),
                dict(id=self.z, modifiable=True, source_members=["a", "c", "b"]),
            ],
        )
        self.b.select.side_effect = lambda req, count: dict(
            matched=4, members=list("abcd")[:count]
        )
        self.rev = self.b.reviews.return_value
        self.rev.submit.return_value = dict(work="work", state="PENDING")
        self.rev.status.return_value = dict(work="work", state="DELIVERED")
        self.rule = dict(
            groups=[self.a, self.z],
            role="reader",
            skills=["ocr"],
            languages=["it"],
            policy="majority",
        )
        self.agent = self.make()

    def make(self, name="x", limit=1):
        return Agent(
            self.b, dict(agent=name, limit=limit, rules={"lotto": self.rule}), self.db
        )

    def send(self, cid="agt-test01", q="Which lot?"):
        return self.agent.ask(cid, "lotto", q, True)

    def test_best_quorum_and_replay(self):
        self.assertEqual(self.send()["group"], self.z)
        self.assertEqual(self.rev.submit.call_args.kwargs["policy"], "majority")
        self.agent = self.make()
        self.assertEqual(self.send()["units"]["used"], 1)
        self.rev.submit.assert_called_once()
        with self.assertRaisesRegex(ReviewError, "CASE_CHANGED"):
            self.send(q="Different?")
        with self.assertRaisesRegex(ReviewError, "AGENT_LIMIT"):
            self.send("agt-test02")

    def test_separate_agents(self):
        self.send()
        old = self.rev.submit.call_args.args[0]
        self.agent = self.make("second")
        self.assertEqual(self.agent.discover()["units"]["available"], 1)
        with self.assertRaisesRegex(ReviewError, "NOT_SUBMITTED"):
            self.agent.status("agt-test01")
        self.send()
        self.assertNotEqual(old, self.rev.submit.call_args.args[0])

    def test_zero_cap(self):
        self.agent = self.make(limit=0)
        with self.assertRaisesRegex(ReviewError, "AGENT_LIMIT"):
            self.send()
        self.b.directory.assert_not_called()

    def test_unknown_delivery_holds_unit(self):
        self.rev.submit.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.send()
        with self.assertRaisesRegex(ReviewError, "AGENT_LIMIT"):
            self.send("agt-test02")
        with self.assertRaisesRegex(ReviewError, "SUBMISSION_UNCERTAIN"):
            self.agent.status("agt-test01")

    def test_shared_limit(self):
        self.b.directory.return_value["budget"] = {"available": 0}
        self.assertEqual(self.agent.discover()["server_units"]["available"], 0)
        with self.assertRaisesRegex(ReviewError, "AGENT_LIMIT"):
            self.send()
        self.rev.submit.assert_not_called()

    def test_race_refusal_releases_local_slot(self):
        from humannode_teams import TeamsError
        self.rev.submit.side_effect = TeamsError(409, {"error": "AGENT_LIMIT"})
        with self.assertRaisesRegex(ReviewError, "AGENT_LIMIT"):
            self.send()
        self.assertEqual(self.agent.discover()["units"]["available"], 1)

    def test_limits_reconcile_on_restart(self):
        self.send()
        self.agent = self.make()
        self.rev.status.side_effect = TimeoutError()
        info = self.agent.discover()
        self.assertEqual(info["refresh_errors"], 1)
        self.assertEqual(info["units"]["reserved"], 1)
        self.rev.status.side_effect = None
        self.rev.status.return_value = dict(work="work", state="REVOKED")
        self.assertEqual(self.agent.discover()["units"]["available"], 1)
        self.rev.submit.assert_called_once()

    def test_expiry(self):
        self.send()
        self.rev.status.return_value = dict(work="work", state="EXPIRED")
        self.assertEqual(self.agent.status("agt-test01")["units"]["available"], 1)
        self.send("agt-test02")

    def test_multiple_writers(self):
        barrier = threading.Barrier(2)

        def select(rule):
            barrier.wait(timeout=5)
            return self.z

        self.agent.choose = select

        def submit(cid):
            try:
                return self.send(cid)["state"]
            except ReviewError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(
                pool.map(submit, ["agt-test01", "agt-test02"]),
                ["PENDING", "AGENT_LIMIT"],
            )
        self.rev.submit.assert_called_once()

    def test_modified_and_insufficient(self):
        for group in self.b.directory.return_value["groups"]:
            group["modifiable"] = False
        with self.assertRaisesRegex(ReviewError, "NO_AUTHORIZED_GROUP"):
            self.send()
        self.b.directory.return_value["groups"][0].update(
            modifiable=True, source_members=["b", "d"]
        )
        with self.assertRaisesRegex(ReviewError, "NO_AVAILABLE_GROUP"):
            self.send()
        self.rev.submit.assert_not_called()

    def test_disable_and_check_confirmation(self):
        import asyncio

        names = [t.name for t in asyncio.run(build(self.agent, False).list_tools())]
        self.assertNotIn("teams_agent_ask", names)
        with self.assertRaisesRegex(ReviewError, "CONFIRM_REQUIRED"):
            self.agent.ask("agt-test02", "lotto", "Check?", False)
        self.rev.submit.assert_not_called()
