import test from 'node:test';
import assert from 'node:assert/strict';
import { reviews } from '@humannode/teams';
import { groupBuilder } from '@humannode/teams/agents';
import { randomUUID } from 'node:crypto';

test('require TLS and a separate group delegation', () => {
  assert.throws(() => reviews('synthetic',randomUUID(),'http://example.invalid'));
  assert.throws(() => groupBuilder('https://example.invalid','synthetic',randomUUID()));
});

test('accept two matching answers from three distinct profiles', async t => {
  const work = randomUUID();
  const api = reviews('synthetic',randomUUID(),'https://example.invalid');
  const job = {work, receipt:randomUUID(), state:'DELIVERED', answer:'0428',
    signature_verified:true, policy:{mode:'majority',reviewers:3,threshold:2},
    evidence:{version:1,verified_signatures:3,proof_set_sha256:'a'.repeat(64)},
    decision:{received:3,distinct_profiles:3,agreeing:2}};
  t.mock.method(globalThis,'fetch',async () => Response.json(job));
  assert.equal((await api.status(work,'majority')).answer,'0428');
  job.decision.distinct_profiles = 2;
  await assert.rejects(api.status(work,'majority'),/INVALID_RECEIPT/);
});

test('reject an unknown decision policy', async t => {
  const work = randomUUID();
  const api = reviews('synthetic',randomUUID(),'https://example.invalid');
  t.mock.method(globalThis,'fetch',async () => Response.json({work,state:'PENDING',policy:{mode:'other'}}));
  await assert.rejects(api.status(work,'other'),/UNEXPECTED_RESULT/);
});

test('shared delegation quota, paused and malformed responses', async t=>{
  const org=randomUUID(), builder=groupBuilder('https://example.invalid','hnb_'+'a'.repeat(43),org);
  const data={org,can_dispatch:true,budget:{limit:3,used:1,reserved:1,available:1,revision:1}};
  t.mock.method(globalThis,'fetch',async()=>Response.json(data));
  assert.equal((await builder.budget()).available,1);
  data.budget.limit=0;
  await assert.rejects(builder.budget(),/INVALID_BUDGET/);
  data.budget.available=0;
  assert.equal((await builder.budget()).available,0);
  data.can_dispatch=false;
  await assert.rejects(builder.budget(),/BUDGET_UNAVAILABLE/);
});
