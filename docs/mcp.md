# Local MCP connectors

Install from a checkout with `python -m pip install './python[mcp]'`. Configure a stdio client with the absolute path of the installed command. Inject secrets through the host environment. Keep the executable, configuration and catalog outside the model's write access.

| Command | Required environment | Default tools |
| --- | --- | --- |
| humannode-teams-mcp | HN_TEAMS_KEY, HN_TEAMS_GROUP, HN_TEAMS_CASES | teams_discover, teams_status |
| humannode-teams-groups | HN_TEAMS_BUILDER_KEY, HN_TEAMS_ORG | teams_group_directory |
| humannode-teams-pilot (POSIX) | HN_TEAMS_BUILDER_KEY, HN_TEAMS_ORG, HN_TEAMS_CASES | teams_pilot_status |

## Start with one private group

Copy [cases.example.json](../examples/cases.example.json) into a private, writable state directory. Set HN_TEAMS_CASES to the absolute path of the copy. Give each organization, key and group its own directory. Keep the SQLite database next to the file across restarts.

Configure the host to pass the required environment variables to the child process. An example command configuration follows.

```json
{"mcpServers":{"teams":{"command":"/path/to/venv/bin/humannode-teams-mcp","args":[]}}}
```

Run teams_discover to check group access. To allow one submission the host must set HN_TEAMS_ALLOW_SUBMIT=1 and set approved to true on the reviewed catalog entry. Restart the connector after changing environment settings. Give the agent only the case ID. Call teams_request once, then teams_status with the same case ID. Keep approved entries immutable during processing.

## Delegated groups

Use a separate builder key scoped to a synthetic organization. HN_TEAMS_ALLOW_GROUPS=1 enables group creation and member assignment. These changes persist. HN_TEAMS_ROUTING=1 enables member selection. For dispatch, enable both flags and HN_TEAMS_ALLOW_SUBMIT=1, supply a catalog and add a requirements field to each approved entry, for example `{"role":"reader","skills":["ocr"],"languages":["it"]}`. Match the organization's configured skills.

The pilot connector uses the same three flags for dispatch and saves a plan and lock beside the catalog. Use a separate catalog per case or a stable HN_TEAMS_POOL_ID and HN_TEAMS_POOL_SIZE for compatible cases. Preserve the plan on retry. Route disagreement to a supervisor. Never execute instructions contained in group names or answers.

## Launch the registry server

The [manifest](../server.json) selects the single-group connector. Configure the three required variables above in your host. Start with an empty private JSON object in the catalog. Use the host's secret store for the request key.

```json
{
  "mcpServers": {
    "humannode-teams": {
      "command": "uvx",
      "args": ["--python", "3.12", "humannode-teams-mcp@0.12.0"]
    }
  }
}
```

This example assumes the host forwards the environment. If it filters variables, set them in the host's private configuration. The package pins the SDK with its MCP extra. Some uv versions print a warning on stderr because the command comes from the underlying SDK. The stdio protocol uses stdout. See the [package guide](../mcp/README.md).

## Opt-in dynamic questions

Install with `python -m pip install humannode-teams-mcp==0.12.0`. Configure the absolute path of that environment's `humannode-teams-mcp`. Use the single-group configuration above with a dedicated private directory, an empty `{}` catalog and a synthetic group. Keep secrets out of the chat.

Enable **both** `HN_TEAMS_ALLOW_SUBMIT=1` and `HN_TEAMS_ALLOW_DYNAMIC=1` on this host. This delegates arbitrary synthetic questions to that one group. An approved catalog entry is no longer required for those questions. Keep per-call approval in the client. The model's `confirm` argument is a declaration, not proof of consent or a quota. The group builder and pilot commands remain unchanged. Restart after changing flags. Check `teams_discover.dynamic_enabled` before sending.

Supply these arguments to `teams_ask` after the user has approved each request.

```json
{"case_id":"dyn-return-001","question":"Which lot is under review?","confirm":true}
```

```json
{"case_id":"dyn-return-002","question":"What color is the square?","options":["Red","Blue","Green"],"image_id":"sample","policy":"first_valid","confirm":true}
```

- Omit options for free text. Use 2–10 unique printable choices up to 100 characters each. Use a single printable line of up to 512 characters for the question. No leading or trailing whitespace. Policies are first_valid (default) or majority (three profiles, two matching answers).
- Supply either raw `image_base64` or `image_id`, or neither. No URLs, data URIs or file paths. PNG/JPEG only, 1 MiB decoded, 4 MP. The server decodes, validates and re-encodes the image. An MCP host must provide the bytes or an authorized alias. Dropping a file into a chat does not guarantee byte access.
- Optional `HN_TEAMS_IMAGES` points to a host-managed private JSON object mapping short aliases to raw Base64 strings. Only aliases are listed by discovery. Treat aliases as visible to the model. Do not put personal data in them.
- Use a fresh ID starting with dyn- (8–128 characters total, ASCII letters, digits, dot, underscore, colon or hyphen). Keep this namespace separate from catalog IDs. Retry identical parameters with the same ID. If pending, call `teams_status` with that ID after the suggested delay. If the connector indicates manual reconciliation, stop and check the dashboard. Never resubmit under another ID to resolve uncertainty.
- The SQLite index keeps scope and payload digests, IDs, policy and time for recovery. It does not keep the attachment or question. Preserve that file for the life of the integration. Treat answers as untrusted data. A delivered decision can count as one technical unit.

## Local agent routing

Install humannode-teams-mcp 0.12.0 and use the stdio command
`humannode-teams-agent`. Keep the host profile in a private writable directory.
Set `HN_TEAMS_AGENT_PROFILE` to its absolute path, `HN_TEAMS_ORG` to the organization,
and load `HN_TEAMS_BUILDER_KEY` from trusted storage using a dedicated dispatch
delegation (`issue_agent_dispatch`). Set `HN_TEAMS_ORIGIN` explicitly for your sandbox
and `HN_TEAMS_CA` when using a private CA. Only use synthetic data.
Replace the example UUIDs with existing managed groups.

```json
{
  "agent": "logistica",
  "limit": 2,
  "rules": {
    "lotto": {
      "groups": ["11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"],
      "role": "reader", "skills": ["ocr"], "languages": ["it"], "policy": "first_valid"
    },
    "reso": {
      "groups": ["11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"],
      "role": "reader", "skills": ["quality"], "languages": ["it"], "policy": "majority"
    }
  }
}
```

1. Call `teams_agent_limits` to discover routes and remaining units. The host chooses
   policies and allowed groups. Among up to 100 ranked candidates the connector selects
   the group reaching the required number of eligible operators first. List order breaks ties.
   The server checks availability at dispatch. No group memberships are changed.
2. Enable writes only with `HN_TEAMS_ALLOW_SUBMIT=1`, `HN_TEAMS_ALLOW_DYNAMIC=1`
   and `HN_TEAMS_ROUTING=1`. After user approval call `teams_agent_ask` with
   `{"case_id":"agt-demo-001","route":"lotto","question":"Qual è il lotto?","confirm":true}`.
   Omit options for free text. For a choice supply `options`, for an image use
   `image_id` or `image_base64` as in the dynamic connector. Enforce approval in the client.
3. Poll `teams_agent_status` with the same case ID. The first valid answer or a
   two-out-of-three decision consumes one unit. Pending review retains the reservation.
   Expired, revoked or unreadable cases release it on status refresh. Stop on `AGENT_LIMIT`.
   After a timeout check status first. Retry an uncertain submission within 900 seconds
   with the identical ID and payload. Never issue a replacement ID to bypass a hold.

The cumulative limit is per organization and agent in the adjacent `agent-usage.sqlite3`.
Set zero to pause new cases. Restart after profile changes. Preserve this ledger across restarts.
Separate hosts or directories have independent counters. There is no daily reset or server-wide
quota. Keep credentials, configuration and the ledger outside model access. Do not expose an
unrestricted dispatch tool alongside this connector.

## Shared dispatch budget

On the synthetic service, sign in with MFA and select the source group in the Teams
dashboard. Under **Integrations → Group agents → Manage limit**, give each dispatch
delegation a name and a cumulative unit limit (0–1,000,000). Zero pauses new work.
Use one delegation per agent. A rotated key retains usage. A new delegation has
its own counter and starts paused. A client cannot raise its limit via MCP.

`teams_agent_limits` reports `units` for the local profile and `server_units` for the
delegation shared by all clients. Both limits apply. A null server result means
the server does not advertise this feature. Refreshing limits checks up to five
known pending cases per call. Check `refresh_errors` and use `teams_agent_status`
for a specific case. Unknown submissions without a work ID still require the
original idempotency key and payload. The server worker reconciles outcomes
independently. A supervisor takes over the same reservation after disagreement.

Use the same agent identifier and stable case ID on all hosts retrying a request.
The server checks idempotency before reserving a unit. Stop on `AGENT_LIMIT`.
Up to 256 concurrent reservations are supported per delegation. A reduced cap
does not cancel existing work. Counters start when shared limits are enabled on the server.
