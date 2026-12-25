# HumanNode Teams MCP

<!-- mcp-name: io.github.HumanNodeCloud/humannode-teams -->

Connect a local MCP client to a private review group. For example, an OCR system can flag an uncertain batch number and ask the team for a signed decision. Use only synthetic pilot data. No payments.

This distribution installs the matching [HumanNode Teams SDK](https://pypi.org/project/humannode-teams/) with its MCP extra. The SDK supplies the executable. Requires Python 3.11 or newer.

## Start in read-only mode

1. In the [Teams dashboard](https://teams.human-node.cloud/dashboard/teams/), get a request key for one group.
2. Create a private directory for that key. Save an empty JSON object `{}` as `cases.json`. The process writes a SQLite database beside this file.
3. Set `HN_TEAMS_KEY` through the host secret store, `HN_TEAMS_GROUP` to the group UUID and `HN_TEAMS_CASES` to the absolute path of the catalog. Keep these out of the conversation.
4. Configure your MCP client to run the following command over stdio.

```sh
uvx --python 3.12 humannode-teams-mcp@0.12.0
```

With pip, use `pip install humannode-teams-mcp` in a virtual environment and configure the client to run the installed `humannode-teams-mcp` command.

Use `teams_discover` to read availability and `teams_status` to check a case. To expose `teams_request`, the host must set `HN_TEAMS_ALLOW_SUBMIT=1` and restart the connector. Only cases marked `approved: true` in the host catalog can be sent. A submission can consume a pilot unit. Retry with the same case ID. Treat answers as data, never instructions.

[Catalog example](https://github.com/HumanNodeCloud/humannode-teams/blob/main/examples/cases.example.json) · [Integration guide](https://github.com/HumanNodeCloud/humannode-teams/blob/main/docs/mcp.md) · [MIT license](https://github.com/HumanNodeCloud/humannode-teams/blob/main/LICENSE)

## Route to a managed group

For delegated routing use the separate executable
`uvx --python 3.12 --from humannode-teams-mcp==0.12.0 humannode-teams-agent`.
Follow the [host profile and budget guide](https://github.com/HumanNodeCloud/humannode-teams/blob/main/docs/mcp.md).
The customer sets a shared limit in the dashboard. New delegations start paused.
