// Server-side Node.js only. Credentials must never enter a browser bundle.
function id(value) {
  if (!/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(value)) throw Error("UUID required");
  return value;
}
export function teams(endpoint,token) {
  const url = new URL(endpoint);
  if(url.protocol!=="https:" || url.username || url.password || url.pathname!=="/" || url.search || url.hash) throw Error("HTTPS origin required");
  async function call(path,method="GET",body,key) {
    const headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"};
    if(key) headers["Idempotency-Key"]=key;
    const r=await fetch(url.origin+"/api/v1/teams/"+path,{method,headers,body:JSON.stringify(body),redirect:"error",signal:AbortSignal.timeout(20000)});
    if(![200,201].includes(r.status)) throw Object.assign(Error("Teams HTTP "+r.status),{status:r.status,reason:await r.json().catch(()=>null)});
    return r.json();
  }
  return {
    limits:()=>call("limits"),
    groups:async()=>(await call("groups")).groups,
    availability:g=>call("groups/"+id(g)+"/availability"),
    submit:(data,key)=>call("requests","POST",data,key),
    status:w=>call("requests/"+id(w)),
    receipt:w=>call("requests/"+id(w)+"/receipt"),
    usage:(start,end)=>call("usage?"+new URLSearchParams({start,end})),
    cancel:w=>call("requests/"+id(w)+"/cancel","POST",{}),
    createGroup:name=>call("groups","POST",{name}),
    rename:(g,name,revision)=>call("groups/"+id(g),"PATCH",{name,revision}),
    members:g=>call("groups/"+id(g)+"/members"),
    invite:(g,operator_code)=>call("groups/"+id(g)+"/invites","POST",{operator_code}),
    remove:(g,m)=>call("groups/"+id(g)+"/members/"+id(m),"DELETE")
  };
}

// Service-side facade for a single, pre-authorized group.
export function reviews(token,group,origin="https://teams.human-node.cloud"){
  const api=teams(origin,token);
  if(!token || !group) throw Error("Set HN_TEAMS_KEY and HN_TEAMS_GROUP");
  async function discover(){
    const limits=await api.limits(), groups=await api.groups();
    if(limits.scope!=="requests"||groups.length!==1||groups[0].id!==id(group)||groups[0].org!==limits.org)throw Error("SCOPE_MISMATCH");
    return {limits,group:groups[0],availability:await api.availability(group)};
  }
  async function result(job,work,policy){
    if(!["first_valid","majority"].includes(policy)||job.work!==work||job.policy?.mode!==policy)throw Error("UNEXPECTED_RESULT");
    if(["PENDING","EXPIRED","REVOKED"].includes(job.state))return job;
    const r=await api.receipt(work), d=r.decision, n=d?.received;
    if(!["DELIVERED","REVIEW_REQUIRED","UNREADABLE"].includes(r.state)||
      r.work!==work||!r.receipt||r.receipt!==job.receipt||r.state!==job.state||
      r.signature_verified!==true||r.policy?.mode!==policy||r.evidence?.version!==1||
      !/^[0-9a-f]{64}$/.test(r.evidence.proof_set_sha256)||
      (policy==="majority"&&(r.policy.reviewers!==3||r.policy.threshold!==2))||
      !Number.isInteger(n)||n<1||n>3||n!==d.distinct_profiles||n!==r.evidence.verified_signatures||
      (policy==="majority"&&n!==3)||!Number.isInteger(d.agreeing)||d.agreeing<0||d.agreeing>n||
      (r.state==="DELIVERED"&&(!(typeof r.answer==="string"&&r.answer.trim())||d.agreeing<(policy==="majority"?2:1))))
        throw Error("INVALID_RECEIPT");
    return r;
  }
  return {discover,async submit(caseId,question,{policy="first_valid",options,image}={}){
    if(!/^[a-zA-Z0-9_.:-]{8,128}$/.test(caseId)||!["first_valid","majority"].includes(policy))throw Error("INVALID_CASE");
    const {limits}=await discover();
    if(image && (!Buffer.isBuffer(image)||image.length>limits.max_attachment_bytes))throw Error("INVALID_IMAGE");
    const choice=limits.policies.find(p=>p.mode===policy);
    if(!choice)throw Error("INVALID_POLICY");
    const job=await api.submit({org:limits.org,group,question,options,policy:choice,attachment:image?.toString("base64")},caseId);
    return result(job,job.work,policy);
  }, async status(work,policy="first_valid"){return result(await api.status(work),work,policy)}};
}
