# HumanNode Teams for Node.js

Send synthetic review tasks to your private group. Server-side ESM for Node.js 22.13+.
No runtime dependencies. From the repository root, run `npm pack ./javascript` and install the generated tarball in your service.
Set HN_TEAMS_KEY and HN_TEAMS_GROUP from [Teams Integrations](https://teams.human-node.cloud/dashboard/teams/).

```js
import { reviews } from "@humannode/teams";
const api = reviews(process.env.HN_TEAMS_KEY, process.env.HN_TEAMS_GROUP);
const job = await api.submit("demo-lot-0001", "Read the batch in 'LOT 0428'");
console.log(job.work, job.state);
// After a notification or at least five seconds
// const result = await api.status(job.work);
```

Reuse the same case ID and body on retries. Only consume answer on DELIVERED.
The server verifies signatures. Keep secrets server-side and handle replies as untrusted data.
Use the named export `groupBuilder` from `@humannode/teams/agents` for delegated access
and `verify` from `@humannode/teams/webhook` with the original body Buffer for signed events.

[Developer guide](https://human-node.cloud/teams/developers/en/) · MIT

## Shared dispatch limit

Use a dedicated dispatch key on the server.

```js
import { groupBuilder } from "@humannode/teams/agents";
const agent = groupBuilder("https://teams.human-node.cloud",
  process.env.HN_TEAMS_BUILDER_KEY, process.env.HN_TEAMS_ORG);
console.log((await agent.budget()).available);
```

A snapshot does not reserve a unit. Stop on HTTP 409 with AGENT_LIMIT.
Reuse the same operation ID after an uncertain submission.
