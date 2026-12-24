import {createHmac,timingSafeEqual} from "node:crypto";
export function verify(raw,headers,secret){
  const ts=headers["x-hn-timestamp"]??"";
  if(!secret||!Buffer.isBuffer(raw)||!/^\d{1,12}$/.test(ts)||Math.abs(Date.now()/1000-Number(ts))>300)throw Error("timestamp or secret");
  const expected=Buffer.from("v1="+createHmac("sha256",secret).update(ts+".").update(raw).digest("hex"));
  const actual=Buffer.from(headers["x-hn-signature"]??"");
  if(actual.length!==expected.length||!timingSafeEqual(expected,actual))throw Error("signature");
  const event=JSON.parse(raw.toString("utf8"));
  if(!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(event.id)||event.id!==headers["x-hn-event"])throw Error("event");
  if(event.type==="webhook.challenge"){
    if(!event.nonce||typeof event.nonce!=="string")throw Error("nonce");
    return {event,headers:{"X-HN-Proof":createHmac("sha256",secret).update(event.nonce).digest("hex")}};
  }
  if(event.type!=="webhook.test"&&!event.type?.startsWith("teams."))throw Error("event type");
  return {event,headers:{}};
}
