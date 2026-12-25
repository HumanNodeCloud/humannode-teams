# HumanNode Teams for Python

Send uncertain cases to your own reviewers. Python 3.11+, synthetic pilot data only.
The SDK has no required runtime dependencies. The optional MCP extra installs the local stdio connectors.

From the repository root, install with `python -m pip install ./python` or
`python -m pip install './python[mcp]'`. Get a request key and group ID from
[Teams Integrations](https://teams.human-node.cloud/dashboard/teams/).
Supply them through your service environment.

```python
import os
from humannode_teams import Reviews

api = Reviews(os.environ["HN_TEAMS_KEY"], expected_group=os.environ["HN_TEAMS_GROUP"])
job = api.submit("demo-lot-0001", "Read the batch in 'LOT 0428'", policy="first_valid")
print(job["work"], job["state"])
# After a webhook or at least five seconds
# result = api.status(job["work"], policy="first_valid")
```

Persist the case ID before submitting. Use the same ID and body on retries.
Only use `untrusted_data.answer` on DELIVERED. Teams verifies the signatures on the server.
Treat all human responses as untrusted data.

For MCP stdio, set HN_TEAMS_CASES to the absolute path of a protected JSON catalog.
Run `humannode-teams-mcp`. Read-only by default. A host must both approve a case
and explicitly enable submissions. For delegated groups use `humannode-teams-groups`.
The advanced `humannode-teams-pilot` connector uses POSIX file locking.

[Developer guide](https://human-node.cloud/teams/developers/en/) · MIT

## Shared dispatch limit

Use a dedicated dispatch key and keep it on your server.

```python
import os
from humannode_teams import GroupBuilder
agent = GroupBuilder(os.environ["HN_TEAMS_BUILDER_KEY"], org=os.environ["HN_TEAMS_ORG"])
print(agent.budget()["available"])
```

A snapshot does not reserve a unit. Stop on HTTP 409 with AGENT_LIMIT.
Reuse the same operation ID after an uncertain submission.
