"""Private human review. Keep one client and one case namespace per operational key."""
import base64, re, uuid
from .transport import Teams, TeamsError

POLICY = {
    "first_valid": {"mode": "first_valid"},
    "majority": {"mode": "majority", "reviewers": 3, "threshold": 2},
}
NEXT = {
    "PENDING": "check_later",
    "DELIVERED": "validate_as_data",
    "UNREADABLE": "request_better_image",
    "REVIEW_REQUIRED": "manual_review",
    "REVOKED": "stop",
    "EXPIRED": "stop",
}


class ReviewError(Exception):
    pass


class Reviews:
    def __init__(
        self,
        key,
        *,
        origin="https://teams.human-node.cloud",
        cafile=None,
        expected_group=None,
    ):
        self.expected_group = expected_group
        self._api = Teams(origin, key, cafile=cafile)

    def discover(self):
        limits = self._api.limits()
        if limits["scope"] != "requests":
            raise ReviewError("OPERATIONAL_KEY_REQUIRED")
        groups = self._api.groups()
        if len(groups) != 1 or groups[0]["org"] != limits["org"]:
            raise ReviewError("SCOPE_MISMATCH")
        group = groups[0]
        if self.expected_group and group["id"] != self.expected_group:
            raise ReviewError("WRONG_GROUP")
        a = self._api.availability(group["id"])
        if a["group"] != group["id"]:
            raise ReviewError("SCOPE_MISMATCH")
        return dict(
            group={k: group[k] for k in ("org", "id", "name")},
            availability=a,
            limits=limits,
            synthetic_only=True,
            payments=False,
            states=NEXT.copy(),
            rules={
                "first_valid": "First usable signed response, up to three attempts.",
                "majority": "Wait for all three distinct profiles. At least two exact matches.",
            },
        )

    def submit(self, case_id, question, *, policy, options=None, image=None):
        if not re.fullmatch(r"[a-zA-Z0-9_.:-]{8,128}", case_id):
            raise ReviewError("INVALID_CASE_ID")
        if policy not in POLICY:
            raise ReviewError("INVALID_POLICY")
        info = self.discover()
        group = info["group"]
        if POLICY[policy] not in info["limits"]["policies"]:
            raise ReviewError("UNSUPPORTED_POLICY")
        body = dict(
            org=group["org"],
            group=group["id"],
            question=question,
            policy=POLICY[policy],
        )
        if options is not None:
            body["options"] = options
        if image is not None:
            if len(image) > info["limits"]["max_attachment_bytes"]:
                raise ReviewError("IMAGE_TOO_LARGE")
            body["attachment"] = base64.b64encode(image).decode()
        # The API must handle replays even if the group is now offline.
        job = self._api.submit(body, key=case_id)
        return self._result(job, job["work"], policy)

    def status(self, work, *, policy):
        return self._result(self._api.status(work), work, policy)

    def _result(self, job, work, policy, fetch=None):
        state = job["state"]
        if (
            state not in NEXT
            or job["work"] != work
            or policy not in POLICY
            or job.get("policy") != POLICY[policy]
        ):
            raise ReviewError("UNEXPECTED_RESULT")
        out = dict(
            work=work,
            policy=policy,
            state=state,
            terminal=state != "PENDING",
            next_action=NEXT[state],
        )
        if state in ("PENDING", "REVOKED", "EXPIRED"):
            out.update(expires=job["expires"], progress=job["progress"])
            if state == "PENDING":
                out["retry_after_seconds"] = 5
            return out
        receipt = (fetch or self._api.receipt)(work)
        if receipt != job or job.get("signature_verified") is not True:
            raise ReviewError("INVALID_RECEIPT")
        d = job["decision"]
        e = job["evidence"]
        n = d["received"]
        if not (
            1 <= n <= 3
            and n == d["distinct_profiles"] == e["verified_signatures"]
            and e["version"] == 1
            and re.fullmatch("[a-f0-9]{64}", e["proof_set_sha256"])
            and (policy != "majority" or n == 3)
            and 0 <= d["agreeing"] <= n
        ):
            raise ReviewError("INVALID_EVIDENCE")
        out.update(
            receipt=str(uuid.UUID(job["receipt"])),
            delivered_at=job["delivered_at"],
            decision=d,
            evidence=e,
            verified_by="Teams server",
        )
        if state == "DELIVERED":
            if (
                d["agreeing"] < (2 if policy == "majority" else 1)
                or not isinstance(job.get("answer"), str)
                or not job["answer"].strip()
            ):
                raise ReviewError("INVALID_EVIDENCE")
            out["untrusted_data"] = {"answer": job["answer"]}
        return out


class GroupBuilder:
    """One delegation, one source. Dispatch requires explicit owner delegation."""

    def __init__(
        self, key, *, org, origin="https://teams.human-node.cloud", cafile=None
    ):
        if not re.fullmatch("hnb_[a-zA-Z0-9_-]{43}", key):
            raise ReviewError("BUILDER_KEY_REQUIRED")
        self.org = str(uuid.UUID(org))
        self._api = Teams(origin, key, cafile=cafile)

    def directory(self):
        data = self._api._call("agent/groups")
        if data.get("scope") != "group_builder" or data.get("org") != self.org:
            raise ReviewError("SCOPE_MISMATCH")
        return data

    def budget(self):
        """Read the shared quota. A missing budget is never unlimited."""
        data = self.directory()
        b = data.get("budget")
        if data.get("can_dispatch") is not True or not isinstance(b, dict):
            raise ReviewError("BUDGET_UNAVAILABLE")
        if any(type(b.get(k)) is not int or b[k] < 0
               for k in ("limit", "used", "reserved", "available", "revision")) or (
            b["available"] != max(0, b["limit"] - b["used"] - b["reserved"])
        ):
            raise ReviewError("INVALID_BUDGET")
        return b

    def create(self, name, members, *, key):
        if not re.fullmatch("[a-zA-Z0-9_.:-]{8,128}", key):
            raise ReviewError("INVALID_IDEMPOTENCY_KEY")
        return self._api._call(
            "agent/groups", "POST", dict(org=self.org, name=name, members=members), key
        )

    def add(self, group, members, *, revision):
        return self._api._call(
            f"agent/groups/{uuid.UUID(group)}/members",
            "POST",
            dict(org=self.org, revision=revision, members=members),
        )

    def select(self, requirements, *, count):
        result = self._api._call(
            "agent/select",
            "POST",
            dict(org=self.org, requirements=requirements, count=count),
        )
        if result.get("org") != self.org or len(set(result["members"])) != count:
            raise ReviewError("SCOPE_MISMATCH")
        return result

    def reviews(self, group):
        return RoutedReviews(self, group)


class RoutedReviews(Reviews):
    def __init__(self, builder, group):
        self.builder = builder
        self.expected_group = str(uuid.UUID(group))
        self.path = f"agent/groups/{self.expected_group}/requests"
        self._api = builder._api

    def discover(self):
        listing = self.builder.directory()
        if not listing.get("can_dispatch") or not any(
            g["id"] == self.expected_group and g["modifiable"]
            for g in listing["groups"]
        ):
            raise ReviewError("CHECK_DELEGATION")
        return dict(group=self.expected_group, org=self.builder.org)

    def submit(
        self, case_id, question, *, requirements, policy, options=None, image=None
    ):
        if not re.fullmatch(r"[a-zA-Z0-9_.:-]{8,128}", case_id) or policy not in POLICY:
            raise ReviewError("INVALID_CASE")
        body = dict(
            org=self.builder.org,
            requirements=requirements,
            policy=POLICY[policy],
            question=question,
        )
        if options is not None:
            body["options"] = options
        if image is not None:
            body["attachment"] = base64.b64encode(image).decode()
        job = self._api._call(self.path, "POST", body, case_id)
        return self._result(job, job["work"], policy, self.receipt)

    def receipt(self, work):
        return self._api._call(f"{self.path}/{uuid.UUID(work)}/receipt")

    def status(self, work, *, policy):
        path = f"{self.path}/{uuid.UUID(work)}"
        result = self._result(self._api._call(path), work, policy, self.receipt)
        if result["state"] != "REVIEW_REQUIRED":
            return result

        def fetch():
            link = self._api._call(path + "/supervision")
            if (
                link["original_work"] != work
                or link["original_receipt"] != result["receipt"]
                or link["original_proof"] != result["evidence"]["proof_set_sha256"]
            ):
                raise ReviewError("INVALID_SUPERVISION_LINK")
            return link["review"]

        job = fetch()
        if job is not None:
            review = self._result(
                job, str(uuid.UUID(job["work"])), "first_valid", lambda _: fetch()
            )
            if (
                review["work"] == work
                or review.get("decision", {}).get("received", 1) != 1
            ):
                raise ReviewError("INVALID_SUPERVISION")
            result.update(
                supervision=review,
                terminal=review["terminal"],
                next_action=review["next_action"],
            )
        return result
