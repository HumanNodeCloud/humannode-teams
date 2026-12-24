import os, sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from humannode_teams.webhook import verify

os.umask(0o077)
secret = os.environ["HN_WEBHOOK_SECRET"]
db = sqlite3.connect("inbox-python.sqlite3")
db.execute("CREATE TABLE IF NOT EXISTS inbox(id TEXT PRIMARY KEY,kind TEXT,work TEXT)")


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        if self.path != "/events":
            return self.send_error(404)
        self.connection.settimeout(5)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 131072:
                return self.send_error(413)
            event, headers = verify(self.rfile.read(n), self.headers, secret)
        except (ValueError, TypeError, KeyError):
            return self.send_error(400)
        if event["type"].startswith("teams."):
            with db:
                db.execute(
                    "INSERT OR IGNORE INTO inbox VALUES (?,?,?)",
                    (event["id"], event["type"], event["work"]),
                )
        self.send_response(204)
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()


HTTPServer(("127.0.0.1", int(os.getenv("PORT", "8765"))), Receiver).serve_forever()
