import os, base64, json, tempfile, unittest, uuid
from pathlib import Path
from unittest.mock import Mock, patch
from humannode_teams import connector, dynamic, ReviewError

# Synthetic 1x1 PNG
PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="


class Dynamic(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.catalog = Path(tmp.name) / "cases.json"
        self.catalog.write_text("{}")
        self.client = Mock(expected_group=str(uuid.uuid4()))
        self.client.discover.return_value = {}
        self.work = str(uuid.uuid4())
        self.client.submit.return_value = dict(work=self.work, state="PENDING")
        self.client.status.return_value = dict(work=self.work, state="DELIVERED")
        self.args = dict(case_id="dyn-test01", question="Quale colore?", confirm=True)
        self.server = self.start()

    def start(self, enabled=True, delegated=True):
        old = os.umask(0o077)
        try:
            with patch.dict(os.environ, HN_TEAMS_CASES=str(self.catalog)):
                catalog, self.db = connector.storage()
        finally:
            os.umask(old)
        return connector.build(
            self.client,
            catalog,
            self.db,
            enabled,
            allow_dynamic=delegated,
            images={"demo": PNG},
        )

    async def ask(self, **kw):
        return (await self.server.call_tool("teams_ask", self.args | kw))[1]

    async def status(self):
        return (await self.server.call_tool("teams_status", {"case_id": "dyn-test01"}))[
            1
        ]

    async def test_gates(self):
        for enabled, delegated in [(False, True), (True, False), (False, False)]:
            self.assertNotIn(
                "teams_ask",
                [t.name for t in await self.start(enabled, delegated).list_tools()],
            )
        self.assertEqual((await self.ask(confirm=False))["error"], "CONFIRM_REQUIRED")
        self.client.submit.assert_not_called()

    async def test_free_text_once_and_resume(self):
        self.assertEqual((await self.ask())["state"], "PENDING")
        self.client.submit.assert_called_once_with(
            "dyn-test01", question="Quale colore?", policy="first_valid"
        )
        self.assertEqual((await self.ask())["state"], "DELIVERED")
        self.assertEqual((await self.ask(question="Diversa?"))["error"], "CASE_CHANGED")
        self.server = self.start(False, False)
        self.assertEqual((await self.status())["work"], self.work)
        self.assertNotIn(b"Quale colore?", self.db.read_bytes())
        self.client.submit.assert_called_once()

    async def test_scope(self):
        await self.ask()
        self.client.expected_group = str(uuid.uuid4())
        self.assertEqual((await self.status())["error"], "WRONG_GROUP")
        self.client.status.assert_not_called()

    async def test_choices_and_image(self):
        args = dict(options=["Si", "No"], policy="majority")
        await self.ask(image_base64=PNG, **args)
        self.client.submit.assert_called_once_with(
            "dyn-test01", question="Quale colore?", image=base64.b64decode(PNG), **args
        )
        self.assertEqual(
            (await self.ask(image_id="demo", **args))["state"], "DELIVERED"
        )
        self.client.submit.assert_called_once()
        self.client.status.assert_called_once_with(self.work, policy="majority")
        self.assertNotIn(PNG.encode(), self.db.read_bytes())

    async def test_catalog_collision(self):
        self.catalog.write_text(json.dumps({"dyn-test01": {"approved": False}}))
        self.assertEqual((await self.ask())["error"], "INVALID_DYNAMIC_ID")
        self.client.submit.assert_not_called()

    async def test_invalid_inputs(self):
        for kw in [
            dict(options=[]),
            dict(options=["A", "A"]),
            dict(options=["a"] * 11),
            dict(options=["X" * 101, "Y"]),
            dict(question="a" * 513),
            dict(question=" "),
            dict(case_id="other001"),
            dict(image_id="../../file"),
            dict(image_base64="https://invalid.local/"),
            dict(image_id="demo", image_base64=PNG),
            dict(image_base64="QUJD"),
        ]:
            with self.subTest(field=next(iter(kw))):
                self.assertIn("error", await self.ask(**kw))
        self.client.submit.assert_not_called()

    async def test_uncertain(self):
        self.client.submit.side_effect = TimeoutError()
        self.assertEqual((await self.ask())["error"], "CONNECTION_UNCERTAIN")
        self.assertEqual((await self.status())["error"], "SUBMISSION_UNCERTAIN")
        self.assertEqual((await self.ask(options=["a", "b"]))["error"], "CASE_CHANGED")
        self.client.submit.assert_called_once()

    def test_limit(self):
        with self.assertRaises(ReviewError):
            dynamic.image_bytes(
                base64.b64encode(b"\xff\xd8\xff" + bytes(1048574)).decode()
            )
