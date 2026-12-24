"""HumanNode Teams reference client. Python 3.11+, server side only."""

import http.client
import json
import ssl
import time
import uuid
from urllib.parse import urlsplit


class TeamsError(Exception):
    def __init__(self, status, reason):
        self.status = status
        self.reason = reason
        super().__init__(f"Teams HTTP {status}")


class Teams:
    def __init__(self, origin, key, *, cafile=None):
        url = urlsplit(origin)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username
            or url.path not in ("", "/")
            or url.query
            or url.fragment
        ):
            raise ValueError("HTTPS origin required")
        self.url = url
        self.key = key
        self.context = ssl.create_default_context(cafile=cafile)

    def _call(self, path, method="GET", body=None, key=None):
        # Only replay reads or operations protected by a stable idempotency key.
        replayable = method == "GET" or (
            method == "POST" and (bool(key) or path == "agent/select")
        )
        payload = json.dumps(body).encode() if body is not None else None
        for attempt in range(4):
            try:
                return self._once(path, method, payload, key)
            except ssl.SSLError:
                raise
            except (TeamsError, OSError, http.client.IncompleteRead) as exc:
                if (
                    not replayable
                    or attempt == 3
                    or (
                        isinstance(exc, TeamsError)
                        and exc.status not in (502, 503, 504)
                    )
                ):
                    raise
                time.sleep(2 ** (attempt + 1))

    def _once(self, path, method, payload, key):
        headers = {
            "Authorization": "Bearer " + self.key,
            "Content-Type": "application/json",
        }
        if key is not None:
            headers["Idempotency-Key"] = key
        conn = http.client.HTTPSConnection(
            self.url.hostname, self.url.port, timeout=20, context=self.context
        )
        try:
            conn.request(
                method,
                "/api/v1/teams/" + path,
                payload,
                headers,
            )
            res = conn.getresponse()
            raw = res.read()
            if res.status not in (200, 201):
                try:
                    reason = json.loads(raw)
                except ValueError:
                    reason = None
                raise TeamsError(res.status, reason)
            return json.loads(raw)
        finally:
            conn.close()

    def groups(self):
        return self._call("groups")["groups"]

    def limits(self):
        return self._call("limits")

    def availability(self, group):
        return self._call(f"groups/{uuid.UUID(group)}/availability")

    def submit(self, request, *, key):
        return self._call("requests", "POST", request, key)

    def status(self, work):
        return self._call(f"requests/{uuid.UUID(work)}")

    def cancel(self, work):
        return self._call(f"requests/{uuid.UUID(work)}/cancel", "POST", {})

    def create_group(self, name):
        return self._call("groups", "POST", dict(name=name))

    def rename(self, group, name, revision):
        return self._call(
            f"groups/{uuid.UUID(group)}", "PATCH", dict(name=name, revision=revision)
        )

    def members(self, group):
        return self._call(f"groups/{uuid.UUID(group)}/members")

    def invite(self, group, code):
        return self._call(
            f"groups/{uuid.UUID(group)}/invites", "POST", dict(operator_code=code)
        )

    def remove(self, group, member):
        return self._call(
            f"groups/{uuid.UUID(group)}/members/{uuid.UUID(member)}", "DELETE"
        )

    def receipt(self, work):
        return self._call(f"requests/{uuid.UUID(work)}/receipt")

    def usage(self, start, end):
        from urllib.parse import urlencode

        return self._call("usage?" + urlencode({"start": start, "end": end}))
