import {createServer} from "node:http";
import {DatabaseSync} from "node:sqlite";
import {verify} from "@humannode/teams/webhook";
process.umask(0o077);
const secret=process.env.HN_WEBHOOK_SECRET;
if(!secret)throw Error("Set HN_WEBHOOK_SECRET");
const db=new DatabaseSync("inbox-node.sqlite3");
db.exec("CREATE TABLE IF NOT EXISTS inbox(id TEXT PRIMARY KEY,kind TEXT,work TEXT)");
const save=db.prepare("INSERT OR IGNORE INTO inbox VALUES (?,?,?)");
createServer({requestTimeout:5000}, async(req,res)=>{
  if(req.method!=="POST"||req.url!=="/events")return res.writeHead(404).end();
  const parts=[];let size=0;
  try{
    for await(const part of req){size+=part.length;if(size>131072)return res.writeHead(413).end();parts.push(part)}
    const {event,headers}=verify(Buffer.concat(parts),req.headers,secret);
    if(event.type.startsWith("teams."))save.run(event.id,event.type,event.work);
    res.writeHead(204,headers).end();
  }catch{res.writeHead(400).end()}
}).listen(Number(process.env.PORT||8766),"127.0.0.1");
