// Server-side only. Dedicated delegated key. Never send it to the model.
export function groupBuilder(origin, key, org) {
  const url = new URL(origin);
  if (url.protocol !== 'https:' || url.origin + '/' !== url.href || !/^hnb_[\w-]{43}$/.test(key))
    throw Error('Expected HTTPS origin and a delegated group key');
  const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
  if (!uuid.test(org)) throw Error('Invalid organization');
  async function call(path, data, operation) {
    const headers = {Authorization: 'Bearer '+key, 'Content-Type':'application/json'};
    if (operation !== undefined) headers['Idempotency-Key'] = operation;
    const r = await fetch(url.origin + '/api/v1/teams/agent' + (path==='/select'?path:'/groups'+path), {
      method:data?'POST':'GET', headers, body:data?JSON.stringify({...data,org}):undefined,
      redirect:'error', signal:AbortSignal.timeout(20000)
    });
    if(!r.ok) throw Object.assign(Error('Teams HTTP '+r.status),{status:r.status,reason:await r.json().catch(()=>null)});
    const result = await r.json();
    if (!path.includes('/requests') && (path==='/select'||!data ? result.org : result.group.org) !== org) throw Error('Unexpected organization');
    return result;
  }
  return {
    select(requirements,count) {return call('/select',{requirements,count})},
    submit(group,body,operation) {
      if(!uuid.test(group)||typeof operation !== 'string'||!/^[-a-zA-Z0-9_.:]{8,128}$/.test(operation)) throw Error('Invalid group or operation ID');
      return call('/'+group+'/requests',body,operation);
    },
    status(group,work) {
      if(!uuid.test(group)||!uuid.test(work)) throw Error('Invalid IDs');
      return call('/'+group+'/requests/'+work);
    },
    receipt(group,work) {
      if(!uuid.test(group)||!uuid.test(work)) throw Error('Invalid IDs');
      return call('/'+group+'/requests/'+work+'/receipt');
    },
    async budget() {
      const {can_dispatch, budget:b} = await call('');
      if(can_dispatch !== true || !b || typeof b !== 'object') throw Error('BUDGET_UNAVAILABLE');
      if(['limit','used','reserved','available','revision'].some(k=>!Number.isSafeInteger(b[k])||b[k]<0)
        || b.available!==Math.max(0,b.limit-b.used-b.reserved)) throw Error('INVALID_BUDGET');
      return b;
    },
    directory:()=>call(''),
    create(name,members,operation) {
      if(typeof operation !== 'string'||!/^[-a-zA-Z0-9_.:]{8,128}$/.test(operation)) throw Error('Invalid operation ID');
      return call('',{name,members},operation);
    },
    add(group,members,revision) {
      if(!uuid.test(group)) throw Error('Invalid group');
      return call('/'+group+'/members',{members,revision});
    }
  };
}
