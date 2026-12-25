# HumanNode Teams

Send the cases your software cannot resolve to a private group of human reviewers.
For example, route an uncertain batch number to a warehouse team, wait for a signed answer and reconcile the result with your original case ID.

[Italiano](docs/it.md) · [Developer portal](https://human-node.cloud/teams/developers/en/) · [Python](python/README.md) · [Node.js](javascript/README.md) · [MCP](docs/mcp.md)

**0.12.0 · Synthetic pilot only.** Use artificial examples and a dedicated group. These clients do not initiate payments. The service verifies operator signatures. Clients check the returned receipt and decision before exposing a delivered answer.

## Install from the public registries

- [Python](https://pypi.org/project/humannode-teams/) · `pip install humannode-teams`
- [Node.js](https://www.npmjs.com/package/@humannode/teams) · `npm install @humannode/teams`
- [MCP server](https://pypi.org/project/humannode-teams-mcp/) · `uvx --python 3.12 humannode-teams-mcp@0.12.0`

Find `io.github.HumanNodeCloud/humannode-teams` in the [official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.HumanNodeCloud%2Fhumannode-teams/versions/latest). For MCP, [configure the private group and catalog](docs/mcp.md#launch-the-registry-server) before launch. The [server manifest](server.json) exposes a single-group integration. Submissions require explicit opt-in and approval for each catalog entry.

## Install from GitHub

Python 3.11+ in a virtual environment

```sh
python -m pip install https://github.com/HumanNodeCloud/humannode-teams/releases/download/v0.12.0/humannode_teams-0.12.0-py3-none-any.whl
```

Node.js 22.13+ in your server project

```sh
npm install https://github.com/HumanNodeCloud/humannode-teams/releases/download/v0.12.0/humannode-teams-0.12.0.tgz
```

The [release](https://github.com/HumanNodeCloud/humannode-teams/releases/tag/v0.12.0) includes SHA-256 checksums. For a source install, follow the Python or Node.js guide above.

## First review

1. In the [dashboard](https://teams.human-node.cloud/dashboard/teams/), choose a test group with available reviewers. Create a request key scoped to that group. Set `HN_TEAMS_KEY` and `HN_TEAMS_GROUP` on your server.
2. Run **one** of the examples in the SDK guides. Save a stable case ID before submission and the returned `work` ID afterwards. A retry must reuse the same ID and body.
3. Wait for a signed webhook or poll after at least five seconds. Query status with the original policy. Use only a delivered answer, as untrusted input.
4. For `UNREADABLE`, ask for better source material. For `REVIEW_REQUIRED`, involve a supervisor. Stop on `EXPIRED` or `REVOKED`.

| Policy | Decision |
| --- | --- |
| `first_valid` | First usable signed answer |
| `majority` | Three distinct reviewers, at least two matching answers |

## Integration reference

- [OpenAPI for requests](api/openapi.json) and [delegated groups](api/groups.openapi.json)
- [Local Python](examples/receiver.py) and [Node.js](examples/receiver.mjs) receivers. Set `HN_WEBHOOK_SECRET`, use a private working directory and POST to `/events`. Place behind HTTPS for external use. Verify raw bytes before parsing, persist each event ID once and fetch the result using the SDK.
- [MCP connectors](docs/mcp.md) for controlled agent access and [security guidance](SECURITY.md).

## Run the synthetic tests

From a clean checkout with a virtual environment activated, use the commands below. Tests use synthetic fixtures and loopback receivers. No account is required.

```sh
python -m pip install './python[mcp]'
npm install --no-save --ignore-scripts --no-audit --no-fund ./javascript
python -m unittest discover -s tests
node --test tests/sdk.test.mjs
python tests/receivers.py
```

[MIT](LICENSE) covers the files in this repository. Access to the hosted service is separate.

## Shared agent limits

Each dispatch delegation starts paused. Enable MFA, then set the cumulative cap under Integrations → Group agents. Read the remaining units with [Python](python/README.md#shared-dispatch-limit) or [Node.js](javascript/README.md#shared-dispatch-limit). See [MCP routing](docs/mcp.md#local-agent-routing) for opt-in dynamic questions, image input and group selection.
