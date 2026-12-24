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
      "args": ["--python", "3.12", "humannode-teams-mcp@0.11.0"]
    }
  }
}
```

This example assumes the host forwards the environment. If it filters variables, set them in the host's private configuration. The package pins the SDK with its MCP extra. Some uv versions print a warning on stderr because the command comes from the underlying SDK. The stdio protocol uses stdout. See the [package guide](../mcp/README.md).
