import worker, { Xyran, frameKey } from "../src/index";
import { Memory } from "../src/memory";
import { Chat, post } from "../src/index";
import { Gateway } from "../src/gateway";
const key = "a".repeat(64);
const cfg = {
  INSTALL_ID:"a".repeat(32), MONITOR_KEY:"e".repeat(64),
  PAPER_KEY: key,
  VISION_KEY: key,
  ACTIVE: "true",
  DISCORD_TOKEN: "mock",
  BOT_ID: "111111111111111111",
  BRIDGE: "222222222222222222",
  OWNER_ID: "333333333333333333",
  GUILD: "444444444444444444",
  CHANNEL: "555555555555555555",
  TRIGGER: "xyran",
  MODEL: "@cf/meta/llama-3.1-8b-instruct-fp8-fast",
  CONTEXT: 3000,
  OUTPUT: 128,
  DAILY: 200,
  DAYS: 7,
  BUDGET: 7800,
};
export class Probe extends Xyran {
  constructor(ctx, env) {
    super(ctx, { ...env, ...cfg });
  }
  async requestFrame() {
    const frame = await this.chat.getVision("Alex", Date.now(), "debug this");
    return frame?.state;
  }
  simulateRestart() {
    // Clear in-memory grant cache and VisionStore while keeping SQLite storage intact.
    this.usedGrants.clear();
    this.db = new Memory(this.ctx.storage.sql);
  }
  async readStats() {
    return this.paper.query({ kind: "stats", name: "Alex" });
  }

  async probe() {
    const db = new Memory(this.ctx.storage.sql);
    const now = Date.now();
    const q = { id: "one", actor: "m:steve", time: now, prompt: "hello" };
    if (!db.claim(q, now) || db.claim(q, now + 11000)) throw Error("dedup");
    db.finish(q, "sent", "hi");
    const restored = new Memory(this.ctx.storage.sql);
    if (restored.context(now, { DAYS: 7 }).length !== 2)
      throw Error("persistence");
    restored.cleanup(now + 86400000 * 8, { DAYS: 7 });
    if (restored.context(now, { DAYS: 7 }).length) throw Error("cleanup");
    if (new Chat(restored, {}).pending !== 0) throw Error("queue");
    const config = { CHANNEL: "123", DISCORD_TOKEN: "fake" };
    if (!(await post(db, config, q, "hi"))) throw Error("Discord delivery");
    const [a, b] = Object.values(new WebSocketPair());
    a.accept();
    b.accept();
    const gateway = new Gateway(db, "fake", "123", () => {});
    gateway.socket = a;
    const result = new Promise((resolve) =>
      b.addEventListener("message", (e) => resolve(JSON.parse(e.data).op)),
    );
    gateway.frame({ op: 10, d: { heartbeat_interval: 41000 } });
    if ((await result) !== 2) throw Error("identify");
    const closed = new Promise((resolve) =>
      a.addEventListener("close", resolve),
    );
    b.addEventListener("close", () => b.close());
    gateway.drop(4004);
    await closed;
    return true;
  }
}
export default {
  async test(_, env) {
    const connect = (auth) =>
      worker.fetch(
        new Request("https://test.invalid/paper/v1", {
          headers: { Upgrade: "websocket", Authorization: "Bearer " + auth },
        }),
        { ...env, ...cfg },
      );
    if ((await connect("b".repeat(64))).status !== 404)
      throw Error("wrong key accepted");
    const response = await connect(key);
    if (response.status !== 101) throw Error("handshake failed");
    const ws = response.webSocket;
    ws.accept();
    ws.addEventListener("message", (e) => {
      const job = JSON.parse(e.data);
      if (job.kind !== "stats" || job.name !== "Alex" || job.prompt)
        throw Error("bad job");
      ws.send(JSON.stringify({ id: "stale", text: "wrong reply" }));
      ws.send(
        JSON.stringify({
          id: job.id,
          text: "Alex: 8.50 hearts + 0.00 absorption, hunger 18/20, XP level 4 (50%).",
        }),
      );
    });
    const data = await env.SMP.getByName(cfg.INSTALL_ID).readStats();
    if (!data.startsWith("Alex: 8.50")) throw Error("RPC failed: " + data);
    const probe = await frameKey("debug this");
    const sk = await crypto.subtle.importKey("raw",new TextEncoder().encode(key),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
    async function grant() {
      const payload = "Alex."+ (Math.floor(Date.now()/1000)+90)+"."+crypto.randomUUID().replaceAll("-","");
      const mac = new Uint8Array(await crypto.subtle.sign("HMAC",sk,new TextEncoder().encode(payload)));
      return "v1."+payload+"."+Array.from(mac,n=>n.toString(16).padStart(2,"0")).join("");
    }
    let token = await grant();
    const send = (fields, auth = token) => {
      const body = JSON.stringify({player:"Alex",probe,...fields});
      return worker.fetch(new Request("https://test.invalid/client/v1/vision", {
        method:"POST",headers:{Authorization:"Bearer "+auth,"Content-Length":String(body.length)},body
      }),{...env,...cfg});
    };
    if ((await send({}, "b".repeat(64))).status !== 404) throw Error("invalid vision key");
    const image = "A".repeat(140);
    if ((await send({image})).status !== 409) throw Error("unsolicited upload");
    const result = env.SMP.getByName(cfg.INSTALL_ID).requestFrame();
    if ((await send({})).status !== 202) throw Error("frame request");
    const state = "Block{minecraft:repeater}[delay=3,powered=false]";
    if ((await send({image,state})).status !== 204) throw Error("frame upload");
    if ((await result) !== state) throw Error("missing frame metadata");
    if ((await send({image})).status !== 409) throw Error("replay");
    // Simulate Durable Object restart (in-memory grant map cleared, SQLite preserved).
    await env.SMP.getByName(cfg.INSTALL_ID).simulateRestart();
    const afterRestart = env.SMP.getByName(cfg.INSTALL_ID).requestFrame();
    if ((await send({image,state})).status !== 409) throw Error("replay after DO restart");
    // Fresh grant succeeds after restart, old grant stays rejected.
    token = await grant();
    if ((await send({})).status !== 202) throw Error("frame request after restart");
    if ((await send({image,state})).status !== 204 || (await afterRestart) !== state)
      throw Error("fresh grant after restart");
    // Fabric usually sends the probe before the routing model has decided.
    token = await grant();
    const waiting = send({});
    await new Promise(resolve => setTimeout(resolve, 30));
    const second = env.SMP.getByName(cfg.INSTALL_ID).requestFrame();
    if ((await waiting).status !== 202) throw Error("early client probe");
    if ((await send({image,state})).status !== 204 || await second !== state)
      throw Error("delayed request");
    const status = (auth,options=cfg) => worker.fetch(new Request("https://test.invalid/community/v1/status",{headers:{Authorization:"Bearer "+auth}}),{...env,...options});
    if ((await status(key)).status !== 404 || (await status(cfg.MONITOR_KEY,{...cfg,MONITOR_KEY:undefined})).status !== 404) throw Error("monitor permission");
    const health = await (await status(cfg.MONITOR_KEY)).json();
    if (Object.keys(health).sort().join() !== "bridge,checked_at,discord,install_id,protocol,version" || health.install_id !== cfg.INSTALL_ID) throw Error("status fields");
    ws.close();
    if (!(await env.SMP.getByName(crypto.randomUUID()).probe())) throw Error();
  },
};
