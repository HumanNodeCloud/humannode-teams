import os, sys, subprocess, tempfile, time, socket, http.client, uuid, hmac, json, sqlite3, secrets
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable assertions")
sdk = Path(__file__).resolve().parents[1] / "examples"
for name, cmd in [
    ("python", [sys.executable, str(sdk / "receiver.py")]),
    ("node", ["node", str(sdk / "receiver.mjs")]),
]:
    with tempfile.TemporaryDirectory() as d:
        key = secrets.token_urlsafe(32)
        with socket.socket() as test:
            test.bind(("127.0.0.1", 0))
            port = test.getsockname()[1]

        def send(payload, secret=key, delta=0):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
            ts = str(int(time.time()) + delta)
            raw = json.dumps(payload).encode()
            sig = hmac.digest(secret.encode(), ts.encode() + b"." + raw, "sha256").hex()
            c.request(
                "POST",
                "/events",
                raw,
                {
                    "X-HN-Timestamp": ts,
                    "X-HN-Signature": "v1=" + sig,
                    "X-HN-Event": payload["id"],
                },
            )
            r = c.getresponse()
            c.close()
            return r

        def msg(t, **kw):
            return dict(type=t, id=str(uuid.uuid4()), **kw)

        event = msg("teams.delivered", work=str(uuid.uuid4()))
        for i in range(2):
            p = subprocess.Popen(
                cmd,
                cwd=d,
                env={**os.environ, "PORT": str(port), "HN_WEBHOOK_SECRET": key},
            )
            try:
                for _ in range(50):
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                            break
                    except OSError:
                        time.sleep(0.07)
                challenge = send(msg("webhook.challenge", nonce="fixture"))
                assert (
                    challenge.status == 204
                    and challenge.getheader("X-HN-Proof")
                    == hmac.digest(key.encode(), b"fixture", "sha256").hex()
                )
                assert send(msg("webhook.test", synthetic=True)).status == 204
                assert (
                    send(event, "wrong").status == 400
                    and send(event, delta=-650).status == 400
                )
                assert send(event).status == 204 and send(event).status == 204
            finally:
                p.terminate()
                p.wait()
        with sqlite3.connect(Path(d) / f"inbox-{name}.sqlite3") as db:
            assert db.execute("select * from inbox").fetchall() == [
                (event["id"], event["type"], event["work"])
            ]
        print(name, "OK challenge, test, bad signature, stale, dedup restart")
