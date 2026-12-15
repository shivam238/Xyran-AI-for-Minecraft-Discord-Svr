import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { build } from "esbuild";
const config = {...JSON.parse(readFileSync("../deployment/preset.json")), ACTIVE:"true", BOT_ID:"1".repeat(18),OWNER_ID:"2".repeat(18),BRIDGE:"4".repeat(18),CHANNEL:"5".repeat(18),GUILD:"6".repeat(18)};
const c = {
  ...config,
  BOT_ID: "111111111111111111",
  OWNER_ID: "222222222222222222",
  DISCORD_TOKEN: "test",
  ACTIVE: "true",
  TRIGGER: "ai",
  AI: {
    run: async () => ({
      response: "Kya haal?",
      usage: { prompt_tokens: 10, completion_tokens: 5 },
    }),
  },
};
const source = await build({
  stdin: {
    contents:
      'export * from "./src/index";export * from "./src/chat";export * from "./src/memory";export * from "./src/gateway";export * from "./src/provider";export * from "./src/live";export * from "./src/conversation"',
    resolveDir: process.cwd(),
  },
  bundle: true,
  format: "esm",
  write: false,
  loader: { ".sql": "text", ".md": "text" },
  plugins: [
    {
      name: "mock",
      setup(b) {
        b.onResolve({ filter: /^cloudflare:workers$/ }, () => ({
          path: "mock",
          namespace: "mock",
        }));
        b.onLoad({ filter: /.*/, namespace: "mock" }, () => ({
          contents: "export class DurableObject {}",
        }));
      },
    },
  ],
});
const {
  parse,
  clean,
  Memory,
  Gateway,
  Chat,
  VisionStore,
  enabled,
  post,
  infer,
  command,
  messages,
  liveIntent,
  unavailable,
  PaperLink,
  Topics,
  readStats,
  renderStat,
  followUp,
  modelCheck,
  gearTopic,
  renderHand,
} = await import(
  "data:text/javascript;base64," +
    Buffer.from(source.outputFiles[0].contents).toString("base64")
);
function memory() {
  const db = new DatabaseSync(":memory:");
  const sql = {
    exec(query, ...args) {
      if (query.startsWith("CREATE")) {
        db.exec(query);
        return;
      }
      const s = db.prepare(query);
      if (query.startsWith("SELECT")) return { toArray: () => s.all(...args) };
      return { rowsWritten: Number(s.run(...args).changes) };
    },
  };
  return { db: new Memory(sql), sql };
}
let i = 0;
const id = (age = 0) =>
  String((BigInt(Date.now() - age - 1420070400000) << 22n) + BigInt(++i));
const user = "333333333333333333";
const msg = (content = "@ai hello", author = { id: user }) => ({
  content,
  author,
  id: id(),
  guild_id: c.GUILD,
  channel_id: c.CHANNEL,
  type: 0,
});
const mc = (s) => msg(s, { bot: true, id: c.BRIDGE });
for (const [name, data, want] of [
  ["human", msg(), "d:" + user],
  ["mixed", msg("@Ai hello"), "d:" + user],
  ["direct", msg("<@!" + c.BOT_ID + "> hello"), "d:" + user],
  ["bridge", mc("Riverleaf » @ai yo"), "m:riverleaf"],
  ["group", mc("**Owner** Steve_2 » @AI hi"), "m:steve_2"],
  ["spoof", msg("Steve » @ai hi")],
  ["fake bot", msg("@ai yo", { id: user, bot: true })],
  ["self", msg("@ai hi", { id: c.BOT_ID, bot: true })],
  ["recursive", mc("Xyran » Xyran » @ai hi")],
  ["fake bridge", msg("@ai hey", { id: c.BRIDGE })],
  ["bad envelope", mc("Server started @ai hi")],
  ["two names", mc("Sam Alex » @ai hi")],
  ["empty", msg("@ai ")],
  ["non trigger", msg("hello")],
  ["partial", msg("@air hey")],
  ["wrong channel", { ...msg(), channel_id: "0" }],
  ["wrong guild", { ...msg(), guild_id: "0" }],
  ["webhook", { ...mc("Sam » @ai hey"), webhook_id: user }],
  ["death", { ...mc("Sam » @ai hey"), embeds: [{}] }],
  ["system", { ...msg(), type: 7 }],
  ["stale", { ...msg(), id: id(92000) }],
  ["link", msg("@ai https://test.invalid")],
  ["oversized", msg("@ai " + "a".repeat(501))],
])
  test(name, () => assert.equal(parse(data, c)?.actor, want));
test("pilot trigger and configuration gates", () => {
  assert.ok(enabled(c));
  assert.ok(!enabled(config));
  assert.ok(!enabled({ ...c, BOT_ID: c.BRIDGE }));
  const pilot = { ...c, TRIGGER: "xyran" };
  assert.ok(parse(msg("@xyran hello"), pilot));
  assert.ok(parse(msg("xyran hello"), pilot));
  assert.equal(parse(msg("hello xyran"), pilot)?.prompt, "hello");
  assert.equal(parse(mc("riverleaf » bhai xyran, saamne kya hai?"), pilot)?.prompt, "bhai saamne kya hai?");
  assert.ok(!parse(msg("xyran"), pilot));
  assert.ok(!parse(msg("xyranai hello"), pilot));
  assert.ok(!parse(msg(), pilot));
});
test("admin and offline name isolation", () => {
  assert.equal(command(parse(mc("Owner » @ai disable"), c), c), undefined);
  assert.equal(command(parse(msg("@ai disable"), c), c), undefined);
  assert.equal(
    command(parse(msg("@ai reset", { id: c.OWNER_ID }), c), c),
    undefined,
  );
  assert.equal(
    command(parse(msg("@ai reset confirm", { id: c.OWNER_ID }), c), c),
    "reset confirm",
  );
});
test("output limit and unsafe text", () => {
  assert.equal(Array.from(clean("😀".repeat(250))).length, 180);
  for (const v of ["!c op", "/op", "www.test.com", "**!c attack**"])
    assert.equal(clean(v), "");
  assert.equal(clean("@everyone"), "everyone");
});
test("migration, restart, deletion, retention", () => {
  const { db, sql } = memory(),
    a = parse(msg(), c),
    b = parse(mc("Steve » @ai hello"), c);
  for (const q of [a, b]) {
    db.claim(q, Date.now());
    db.finish(q, "sent", "ok");
  }
  const other = new Memory(sql);
  assert.equal(other.context(Date.now(), c).length, 4);
  other.forget(a.actor);
  assert.equal(other.context(Date.now(), c).length, 2);
  assert.equal(
    sql.exec("SELECT actor FROM history").toArray()[0].actor,
    b.actor,
  );
  other.cleanup(Date.now() + 8 * 86400000, c);
  assert.equal(other.context(Date.now(), c).length, 0);
});
test("cooldown, persistent dedup and channel cap", () => {
  const { db, sql } = memory(),
    q = parse(msg(), c),
    now = Date.now();
  assert.ok(db.claim(q, now));
  assert.ok(!db.claim(parse(msg(), c), now + 9999));
  assert.ok(!new Memory(sql).claim(q, now + 11000));
  for (let k = 0; k < 11; k++)
    assert.ok(db.claim({ ...q, id: id(), actor: "d:" + id() }, now));
  assert.ok(!db.claim({ ...q, id: id(), actor: "d:" + id() }, now));
});
test("budget and day rollover", () => {
  const { db } = memory(),
    now = Date.now();
  assert.ok(!db.reserve(now, c, 8001));
  for (let k = 0; k < 200; k++) assert.ok(db.reserve(now, c, 19));
  assert.ok(!db.reserve(now, c, 19));
  assert.ok(db.reserve(now + 86400000, c, 19));
});
test("concurrent delivery ordered, isolated context, no duplicate", async (t) => {
  const { db } = memory(),
    out = [],
    inputs = [];
  t.mock.method(globalThis, "fetch", async (_, opts) => {
    out.push(JSON.parse(opts.body));
    return new Response("ok");
  });
  const chat = new Chat(db, {
    ...c,
    AI: {
      run: async (_, opts) => {
        inputs.push(opts.messages);
        return { response: "hello" };
      },
    },
  });
  const a = msg("@ai diamond kahan milega?"),
    b = mc("Steve » @ai aur iron?");
  await Promise.all([chat.accept(a), chat.accept(a), chat.accept(b)]);
  assert.deepEqual(
    out.map((x) => x.nonce),
    [a.id, b.id],
  );
  assert.equal(inputs[1].length, 2);
  assert.deepEqual(out[0].allowed_mentions, { parse: [] });
  assert.ok(out[0].enforce_nonce);
  assert.equal(db.usage(Date.now()).attempts, 2);
});
test("429 retry", async (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", async () =>
    ++calls === 1
      ? Response.json({ retry_after: 0.01 }, { status: 429 })
      : new Response(),
  );
  assert.ok(await post(memory().db, c, parse(msg(), c), "ok"));
  assert.equal(calls, 2);
});
test("ambiguous delivery never retried or saved", async (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", async () => {
    calls++;
    throw Error();
  });
  const { db } = memory(),
    chat = new Chat(db, c),
    a = msg();
  await chat.accept(a);
  await chat.accept(a);
  assert.equal(calls, 1);
  assert.equal(db.context(Date.now(), c).length, 0);
});
test("provider circuit and quota", async () => {
  for (const reason of ["fail", "quota exhausted"]) {
    const { db } = memory(),
      q = parse(msg("@ai how does redstone work?"), c);
    for (let k = 0; k < 5; k++)
      await infer(db, q, {
        ...c,
        AI: {
          run: async () => {
            throw Error(reason);
          },
        },
      });
    assert.equal(db.usage(Date.now()).attempts, reason === "fail" ? 3 : 1);
    assert.ok(!messages(db, q, { ...c, CONTEXT: 10 }, Date.now()));
  }
});
function gateway() {
  const { db } = memory(),
    out = [];
  function make() {
    const g = new Gateway(db, "test", c.BOT_ID, () => {});
    g.socket = { send: (s) => out.push(JSON.parse(s)), close: () => {} };
    return g;
  }
  return { make, out };
}
const hello = { op: 10, d: { heartbeat_interval: 41000 } };
test("resume sequence across restart", () => {
  const { make, out } = gateway(),
    a = make();
  a.frame(hello);
  assert.equal(out[0].d.intents, 33281);
  a.frame({
    op: 0,
    t: "READY",
    s: 1,
    d: {
      session_id: "abc",
      resume_gateway_url: "wss://gateway.discord.gg",
      user: { id: c.BOT_ID },
    },
  });
  a.frame({ op: 0, t: "GUILD_CREATE", s: 7 });
  a.frame({ op: 7 });
  assert.ok(a.state.retry > Date.now());
  clearTimeout(a.retryTimer);
  const b = make();
  b.frame(hello);
  assert.equal(out[1].op, 6);
  assert.equal(out[1].d.seq, 7);
  b.frame({ op: 9, d: false });
  assert.equal(b.state.session, undefined);
  clearTimeout(b.retryTimer);
});
test("heartbeat ACK and timeout", () => {
  const a = gateway().make();
  a.beat(41000);
  a.frame({ op: 11 });
  assert.ok(!a.waiting);
  clearTimeout(a.timer);
  a.beat(41000);
  a.beat(41000);
  assert.ok(!a.socket);
  clearTimeout(a.retryTimer);
});
test("fatal intents halt", () => {
  const a = gateway().make();
  a.drop(4014);
  assert.equal(a.state.fatal, 4014);
  assert.ok(!a.retryTimer);
});
test("owner pause blocks inference and spoofed reset does nothing", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response());
  const { db } = memory(),
    chat = new Chat(db, c);
  await chat.accept(msg("@ai disable", { id: c.OWNER_ID }));
  await chat.accept(mc("Owner » @ai enable"));
  await chat.accept(msg());
  assert.equal(db.get("paused", false), true);
  assert.equal(db.usage(Date.now()).attempts, 0);
});
test("single reconnect under concurrent watchdog calls", async (t) => {
  let calls = 0;
  const a = gateway().make();
  a.socket = undefined;
  t.mock.method(globalThis, "fetch", async () => {
    calls++;
    return { webSocket: { accept() {}, addEventListener() {}, close() {} } };
  });
  await Promise.all([a.check(), a.check(), a.check()]);
  assert.equal(calls, 1);
  a.drop(4004);
});
test("bad resume host is rejected before sending credentials", async (t) => {
  const a = gateway().make();
  a.socket = undefined;
  a.state.session = {
    resume_gateway_url: "wss://gateway.discord.gg.example.org",
  };
  const spy = t.mock.method(globalThis, "fetch", async () => new Response());
  await a.check();
  assert.equal(spy.mock.callCount(), 0);
  clearTimeout(a.retryTimer);
});

test("greetings use the model without importing anyone's old conversation", async () => {
  const { db } = memory();
  db.finish(parse(msg("@ai gold farm?"), c), "sent", "Nether mein try kar.");
  const inputs = [];
  const model = {
    ...c,
    AI: {
      run: async (_, opts) => {
        inputs.push(opts.messages);
        return { response: "Bilkul mast, aur tu?" };
      },
    },
  };
  for (const data of [
    msg("@ai hello bhai"),
    mc("Steve » @AI kaisa hai bhai??"),
  ]) {
    assert.equal(
      await infer(db, parse(data, c), model),
      "Bilkul mast, aur tu?",
    );
  }
  assert.equal(inputs.length, 2);
  for (const input of inputs) {
    assert.equal(input.length, 2);
    assert.doesNotMatch(input[0].content, /Nether mein/);
  }
  assert.equal(db.usage(Date.now()).attempts, 2);
});

test("legacy invented game observations are excluded without erasing history", () => {
  const { db } = memory();
  db.finish(
    parse(msg("@ai aur bata"), c),
    "sent",
    "Bhai, I saw your base, looks nice!",
  );
  db.finish(
    parse(msg("@ai kesa hai"), c),
    "sent",
    "You're building a great castle, I love the design.",
  );
  db.finish(parse(msg("@ai gold farm?"), c), "sent", "Nether mein try kar.");
  const input = messages(db, parse(msg("@ai aur kya?"), c), c, Date.now());
  assert.equal(input.length, 4);
  assert.equal(input[1].content, "gold farm?");
  assert.equal(db.context(Date.now(), c).length, 6);
});

test("mixed greetings still reach AI, fabricated observations are intercepted", async () => {
  const { db } = memory();
  const q = parse(msg("@ai hello bhai, mera base kaisa hai?"), c);
  for (const response of [
    "Bhai, I saw your base, looks nice!",
    "You’re building a great castle, I love the design.",
    "Maine tera ghar dekha hai.",
  ]) {
    const answer = await infer(db, q, {
      ...c,
      AI: { run: async () => ({ response }) },
    });
    assert.match(answer, /Screen nahi/);
  }
  assert.equal(db.usage(Date.now()).attempts, 3);
  assert.equal(
    await infer(db, q, {
      ...c,
      AI: { run: async () => ({ response: "Roof ke liye spruce try kar." }) },
    }),
    "Roof ke liye spruce try kar.",
  );
});
test("conditional build advice is not a claim to have seen the build", async () => {
  const advice = "If you're building a castle, stone brick try kar.";
  const answer = await infer(memory().db, parse(msg("@ai castle blocks?"), c), {
    ...c,
    AI: { run: async () => ({ response: advice }) },
  });
  assert.equal(answer, advice);
});

for (const [text, kind, name, item] of [
  ["mere kitne heart hai?", "stats", "steve"],
  ["mere kitne heats hai", "stats", "steve"],
  ["meri helth kitni hai", "stats", "steve"],
  ["i mean health", "stats", "steve"],
  ["hearts dekh skte ho ?", "stats", "steve"],
  ["kya tum health dekh sakte ho?", "stats", "steve"],
  ["kitne hearts hain", "stats", "steve"],
  ["bhai hp kitni hai?", "stats", "steve"],
  ["can you check my health?", "stats", "steve"],
  ["mere paas kitne diamonds hain?", "items", "steve", "diamond"],
  ["MinerBirch kya kar raha hai?", "activity", "MinerBirch"],
  ["MinerBirch ke paas kitne diamonds hain", "items", "MinerBirch", "diamond"],
  ["MinerBirch ke kitne hearts hai", "stats", "MinerBirch"],
  ["mera base kaisa hai", "build", "steve"],
  ["kaun online hai?", "online", ""],
  ["items Steve iron_ingot", "items", "Steve", "iron_ingot"],
  ["gear Steve", "gear", "Steve"],
])
  test("live query: " + text, () => {
    const job = liveIntent(parse(mc("Steve » @ai " + text), c));
    assert.equal(job.kind, kind);
    assert.equal(job.name, name);
    assert.equal(job.item, item);
  });
test("Discord cannot infer Minecraft identity and private queries stay local", () => {
  for (const q of [
    "i mean health",
    "hearts dekh skte ho ?",
    "kya tum dekh skte ho ?",
    "mere paas kitne diamonds hai",
    "coords",
    "mere coords kya hai",
    "mere chest mein kya hai",
    "block 1 2 3",
  ]) {
    assert.equal(typeof liveIntent(parse(msg("@ai " + q), c)), "string");
  }
  for (const q of [
    "health kaise badhau?",
    "how do hearts work?",
    "diamond kis level pe milega?",
    "redstone farm kaise banaun?",
    "base design ideas",
    "hello bhai",
  ]) {
    assert.equal(liveIntent(parse(msg("@ai " + q), c)), undefined);
  }
});
test("a generic vision question explains the bridge instead of guessing", () => {
  const question = parse(mc("riverleaf » @ai kya tum dekh skte ho ?"), c);
  assert.match(liveIntent(question), /Screen nahi.*\/xyran stats/);
});
test("public status tracks connection loss and heartbeat expiry", async (t) => {
  const link = new PaperLink();
  const ws = Object.assign(new EventTarget(), {
    accept() {},
    close() {},
    send() {},
  });
  const now = Date.now();
  const clock = t.mock.method(Date, "now", () => now);
  assert.equal(link.connected(), false);
  link.attach(ws);
  assert.equal(link.connected(), true);
  clock.mock.mockImplementation(() => now + 66000);
  assert.equal(link.connected(), false);
  ws.dispatchEvent(new MessageEvent("message", { data: "ping" }));
  assert.equal(link.connected(), true);
  ws.dispatchEvent(new Event("close"));
  assert.equal(link.connected(), false);
});
test("live facts bypass inference and AI history", async (t) => {
  const { db } = memory(),
    out = [];
  t.mock.method(globalThis, "fetch", async (_, opts) => {
    out.push(JSON.parse(opts.body));
    return new Response();
  });
  const chat = new Chat(db, c, { query: async (j) => j.name + ": 7 hearts" });
  await chat.accept(msg("@ai stats Steve"));
  assert.equal(out[0].content, "Steve: 7 hearts");
  assert.equal(db.usage(Date.now()).attempts, 0);
  assert.deepEqual(db.context(Date.now(), c), []);
});
test("disconnected bridge returns no invented telemetry", async () => {
  const link = new PaperLink();
  assert.equal(await link.query({ kind: "stats", name: "Alex" }), unavailable);
});
test("DiscordSRV heart question uses only Paper even when disconnected", async (t) => {
  const sent = [];
  t.mock.method(globalThis, "fetch", async (_, opts) => {
    sent.push(JSON.parse(opts.body).content);
    return new Response();
  });
  const stats =
    "riverleaf: 7.50 hearts + 0.00 absorption, hunger 19/20, XP level 22 (50%).";
  for (const connected of [false, true]) {
    const { db } = memory();
    const paper = connected
      ? {
          query: async (job) => {
            assert.deepEqual(job, { kind: "stats", name: "riverleaf" });
            return stats;
          },
        }
      : new PaperLink();
    const chat = new Chat(db, { ...c, TRIGGER: "xyran" }, paper);
    await chat.accept(mc("riverleaf » @xyran mere paas kitne hearts hai"));
    assert.equal(sent.pop(), connected ? "Abhi 7.5 hearts." : unavailable);
    assert.equal(db.usage(Date.now()).attempts, connected ? 1 : 0);
    assert.deepEqual(db.context(Date.now(), c), []);
  }
});
test("bridge rejects unsafe response text and old connections", async () => {
  const socket = () =>
    Object.assign(new EventTarget(), {
      accept() {},
      close() {},
      send(s) {
        this.request = JSON.parse(s);
      },
    });
  const a = socket(),
    b = socket(),
    link = new PaperLink();
  link.attach(a);
  const query = link.query({ kind: "stats", name: "Steve" });
  link.attach(b);
  assert.equal(await query, unavailable);
  const another = link.query({ kind: "stats", name: "Steve" });
  const id = b.request.id;
  a.dispatchEvent(
    new MessageEvent("message", {
      data: JSON.stringify({ id, text: "spoof" }),
    }),
  );
  b.dispatchEvent(
    new MessageEvent("message", {
      data: JSON.stringify({ id, text: "@everyone hello" }),
    }),
  );
  assert.equal(await another, unavailable);
});

const snapshot = (hearts) =>
  "riverleaf: " +
  hearts +
  " hearts + 0.00 absorption, hunger 19/20, XP level 23 (22%).";
const statsJob = { kind: "stats", name: "riverleaf" };
const self = (prompt) => parse(mc("riverleaf » @ai " + prompt), c);
function conversation(t, drafts, readings) {
  const { db } = memory(),
    sent = [],
    inputs = [],
    jobs = [];
  t.mock.method(globalThis, "fetch", async (_, opts) => {
    sent.push(JSON.parse(opts.body).content);
    return new Response();
  });
  const chat = new Chat(
    db,
    {
      ...c,
      AI: {
        run: async (_, opts) => {
          inputs.push(opts.messages);
          return { response: drafts.shift() };
        },
      },
    },
    {
      connected: () => true,
      query: async (job) => {
        jobs.push(job);
        return readings.shift();
      },
    },
  );
  return { chat, db, sent, inputs, jobs };
}
test("screenshot: typo, then health, then survival follow-up fetch a new measurement each time", async (t) => {
  const { chat, db, sent, inputs, jobs } = conversation(
    t,
    [
      "Tere FACT hain.",
      "Abhi FACT bache hain bhai.",
      "FACT hain. Kya danger hai, lava ya mobs?",
    ],
    [snapshot("10.00"), snapshot("8.50"), snapshot("3.00")],
  );
  for (const text of [
    "mere kitne heats hai",
    "mere kitne hearts hai",
    "bhai mai marunga toh nahi",
  ])
    await chat.respond(self(text));
  assert.deepEqual(jobs, [statsJob, statsJob, statsJob]);
  assert.deepEqual(sent, [
    "Tere 10 hearts hain.",
    "Abhi 8.5 hearts bache hain bhai.",
    "3 hearts hain. Kya danger hai, lava ya mobs?",
  ]);
  assert.match(inputs[2][0].content, /just asked about their own hearts/);
  assert.doesNotMatch(
    JSON.stringify(inputs),
    /riverleaf|10\.00|8\.50|3\.00|XP level 23|19\/20/,
  );
  assert.deepEqual(db.context(Date.now(), c), []);
});
test("sharing off discards the reading but allows a fresh retry", async (t) => {
  const denied = "Player offline hai ya sharing off hai.";
  const { chat, sent, inputs } = conversation(
    t,
    ["Abhi FACT hain.", "Bache FACT.", "Aur kya?"],
    [snapshot("8.50"), denied],
  );
  await chat.respond(self("meri health kitni hai"));
  await chat.respond(self("aur ab?"));
  await chat.respond(self("aur ab?"));
  assert.match(sent[1], /Health ON/);
  assert.doesNotMatch(sent[1], /8.5/);
  assert.match(inputs[2][0].content, /just asked/);
});
test("recent live topic is local, time limited, not inherited by Discord or another player", () => {
  const topics = new Topics();
  topics.set("m:riverleaf", "hearts", 100);
  assert.equal(topics.get("d:riverleaf", 500), undefined);
  assert.equal(topics.get("m:steve", 500), undefined);
  assert.equal(
    followUp(self("aur ab?"), topics.get("m:riverleaf", 90099)),
    "hearts",
  );
  assert.equal(topics.get("m:riverleaf", 90100), undefined);
  assert.equal(followUp(self("redstone kya hai?"), "hearts"), undefined);
});
test("implicit model request can only query the calling Minecraft player", async (t) => {
  const { chat, jobs, sent, db } = conversation(
    t,
    ["LIVE CHECK HEARTS Abhi FACT bache hain."],
    [snapshot("6.50")],
  );
  await chat.respond(self("meri laal wali bar kitni bhari hai?"));
  assert.deepEqual(jobs, [statsJob]);
  assert.equal(sent[0], "Abhi 6.5 hearts bache hain.");
  assert.equal(modelCheck(parse(msg(), c), "CHECK HEARTS FACT"), undefined);
  assert.equal(modelCheck(self("kuch bhi"), "CHECK COORDS FACT"), undefined);
  assert.deepEqual(db.context(Date.now(), c), []);
});
test("invalid drafts, other targets and guesses cannot replace live values", () => {
  assert.equal(
    readStats(snapshot("7.50"), { ...statsJob, name: "Steve" }, "hearts"),
    undefined,
  );
  assert.equal(
    readStats(snapshot("7.50"), statsJob, "xp"),
    "XP level 23 (22%)",
  );
  assert.equal(readStats(snapshot("7.50"), statsJob, "hunger"), "19/20 hunger");
  assert.equal(
    readStats(snapshot("7.50").replace("0.00", "2.50"), statsJob, "hearts"),
    "7.5 hearts + 2.5 absorption",
  );
  for (const bad of [
    "8.5 bache hain",
    "FACT aur 99 aur",
    "FACT FACT",
    "FACT full hai",
    "FACT, pakka nahi marega",
    "FACT, I saw your base",
  ]) {
    const reply = renderStat(
      self("mai marunga toh nahi?"),
      statsJob,
      "hearts",
      "3 hearts",
      bad,
    );
    assert.equal(
      reply,
      "Abhi 3 hearts. Sirf health se pata nahi chalega. Kis cheez ka danger hai?",
    );
  }
});
test("live values still available when model quota runs out", async (t) => {
  const { chat, db, sent, inputs } = conversation(t, [], [snapshot("2.00")]);
  db.set("blocked", Date.now() + 60000);
  await chat.respond(self("mere kitne heats hai"));
  assert.equal(sent[0], "Abhi 2 hearts.");
  assert.equal(inputs.length, 0);
});
test("conversation excludes another speaker’s turns", () => {
  const { db } = memory();
  db.finish(parse(msg("@ai what is my build?"), c), "sent", "Tell me about it");
  const list = messages(db, self("my build?"), c, Date.now());
  assert.doesNotMatch(JSON.stringify(list), /Tell me about it|what is my build/);
  assert.doesNotMatch(JSON.stringify(list), new RegExp(user));
});
test("advice stays open-ended and a redundant unit never doubles up", () => {
  assert.equal(liveIntent(self("how can i increase my health?")), undefined);
  assert.equal(followUp(self("mai market gaya tha"), "hearts"), undefined);
  assert.equal(
    renderStat(
      self("kitne hearts?"),
      statsJob,
      "hearts",
      "7.5 hearts",
      "Tere FACT hearts bache hain.",
    ),
    "Tere 7.5 hearts bache hain.",
  );
});
const gear = (item) =>
  "riverleaf: Armour: iron_boots. Hand: " + item + ". Offhand: shield.";
test("held item retry after enabling sharing and bare number clarification", async (t) => {
  const { chat, jobs, inputs, sent, db } = conversation(
    t,
    [],
    [
      "Player offline hai ya sharing off hai. Apne liye game mein /xyran gear use kar.",
      gear("golden_carrot x49"),
      gear("empty"),
    ],
  );
  for (const line of ["mere haath me kya hai", "ab bata", "haath me", "3"])
    await chat.respond(self(line));
  assert.deepEqual(jobs, Array(3).fill({ kind: "gear", name: "riverleaf" }));
  assert.match(sent[0], /Gear ON/);
  assert.match(sent[1], /49 Golden Carrots/);
  assert.match(sent[2], /khaali/);
  assert.match(sent[3], /slot/);
  assert.deepEqual(inputs, []);
  assert.deepEqual(db.context(Date.now(), c), []);
});
test("model can request a live hand check but cannot set the owner or read the result", async (t) => {
  const { chat, jobs, inputs, sent } = conversation(
    t,
    ["LIVE CHECK HAND"],
    [
      gear("diamond_pickaxe x1 (efficiency 3)"),
      gear("empty"),
      gear("stone x2").replace("riverleaf", "Alex"),
    ],
  );
  for (const line of [
    "guess what I'm wielding",
    "offhand",
    "what am I holding?",
  ])
    await chat.respond(self(line));
  assert.equal(jobs.length, 3);
  assert.match(sent[0], /Diamond Pickaxe \(Efficiency 3\)/);
  assert.match(sent[1], /Shield/);
  assert.doesNotMatch(sent[2], /stone|Alex/);
  assert.doesNotMatch(JSON.stringify(inputs), /diamond_pickaxe/);
});
test("do not turn a number into player health", async (t) => {
  const { chat, sent } = conversation(t, ["Tumhara health 3 hai bhai."], []);
  await chat.respond(self("3"));
  assert.doesNotMatch(sent[0], /health 3/);
});
test("natural Hinglish, Hindi Devanagari, and English held-item variants", () => {
  const variants = [
    "mere haath me kya hai",
    "hath me kya h",
    "haath mein kya hai",
    "kya pakda hai maine",
    "mere hath mai kya hai",
    "dekh mere haath me kya hai",
    "bata maine kya pakad rakha hai",
    "what am I holding",
    "what's in my hand",
    "what item am I holding right now",
    "abhi mere haath mein konsi cheez hai",
    "mere हाथ में क्या है",
    "मेरे हाथ में क्या है",
  ];
  for (const line of variants) {
    assert.deepEqual(
      liveIntent(self(line)),
      { kind: "gear", name: "riverleaf" },
      "failed liveIntent for: " + line,
    );
    assert.equal(gearTopic(line), "hand", "failed gearTopic for: " + line);
  }
});
test("switching items, follow-ups, offhand, health, and unrelated topic change", async (t) => {
  const { chat, jobs, sent } = conversation(
    t,
    ["Tere FACT bache hain.", "New Delhi."],
    [
      gear("diamond_pickaxe x1"),
      gear("apple x1"),
      gear("apple x12"),
      gear("apple x12"),
      snapshot("8.00"),
    ],
  );
  await chat.respond(self("mere haath me kya hai"));
  await chat.respond(self("ab?"));
  await chat.respond(self("kitne?"));
  await chat.respond(self("aur offhand me?"));
  await chat.respond(self("meri health kitni hai?"));
  await chat.respond(self("india ki capital kya hai?"));
  assert.equal(jobs.length, 5);
  assert.equal(sent[0], "Tere haath mein Diamond Pickaxe hai.");
  assert.equal(sent[1], "Tere haath mein Apple hai.");
  assert.equal(sent[2], "12 Apples hain.");
  assert.equal(sent[3], "Offhand mein Shield hai.");
  assert.equal(sent[4], "Tere 8 hearts bache hain.");
  assert.equal(sent[5], "New Delhi.");
});
test("structured bridge JSON supports hotbar slot, offhand counts, enchants, and rejects malformed data", async () => {
  const socket = () =>
    Object.assign(new EventTarget(), {
      accept() {},
      close() {},
      send(s) {
        this.request = JSON.parse(s);
      },
    });
  const a = socket(),
    link = new PaperLink();
  link.attach(a);
  const p1 = link.queryWithData({ kind: "gear", name: "riverleaf" });
  a.dispatchEvent(
    new MessageEvent("message", {
      data: JSON.stringify({
        id: a.request.id,
        text: "riverleaf: Armour: iron_boots. Hand: golden_carrot x49. Offhand: shield.",
        data: {
          kind: "gear",
          name: "riverleaf",
          slot: 3,
          hand: { item: "golden_carrot", count: 49, enchants: [] },
          offhand: { item: "arrow", count: 12, enchants: [] },
          armor: ["iron_boots"],
        },
      }),
    }),
  );
  const r1 = await p1;
  assert.equal(r1.data?.kind, "gear");
  assert.equal(
    renderHand(r1.text, { kind: "gear", name: "riverleaf" }, "hand", r1.data),
    "Tere haath mein 49 Golden Carrots hain.",
  );
  assert.equal(
    renderHand(r1.text, { kind: "gear", name: "riverleaf" }, "offhand", r1.data),
    "Offhand mein 12 Arrows hain.",
  );
  assert.equal(
    renderHand(r1.text, { kind: "gear", name: "riverleaf" }, "slot", r1.data),
    "Abhi hotbar slot 3 selected hai (49 Golden Carrots).",
  );
  const p2 = link.queryWithData({ kind: "gear", name: "riverleaf" });
  a.dispatchEvent(
    new MessageEvent("message", {
      data: JSON.stringify({
        id: a.request.id,
        text: "riverleaf: Armour: none. Hand: empty. Offhand: air.",
        data: { kind: "gear", name: "bad;name", slot: 99 },
      }),
    }),
  );
  const r2 = await p2;
  assert.equal(r2.data, undefined);
  assert.equal(
    renderHand(r2.text, { kind: "gear", name: "riverleaf" }, "hand", r2.data),
    "Abhi tera haath khaali hai.",
  );
});
test("multiple simultaneous players keep separate follow-up topics", async (t) => {
  const { chat, jobs, sent } = conversation(
    t,
    ["Kis cheez ke baare mein pooch raha hai?"],
    [
      gear("diamond_pickaxe x1"),
      "Steve: 5.00 hearts + 0.00 absorption, hunger 20/20, XP level 10 (50%).",
    ],
  );
  await chat.respond(parse(mc("riverleaf » @ai mere haath me kya hai"), c));
  await chat.respond(parse(mc("Steve » @ai ab?"), c));
  await chat.respond(parse(mc("Steve » @ai meri health kitni hai?"), c));
  assert.equal(jobs.length, 2);
  assert.equal(sent[0], "Tere haath mein Diamond Pickaxe hai.");
  assert.equal(sent[1], "Kis cheez ke baare mein pooch raha hai?");
  assert.equal(sent[2], "Abhi 5 hearts.");
});
test("screenshot regressions: left/right hand, server online, direct chest, and looking at blocks", async (t) => {
  assert.equal(gearTopic("mere left haath me kya hai ??"), "offhand");
  assert.equal(gearTopic("mere right haath me kya hai"), "hand");
  assert.deepEqual(liveIntent(self("server me kon kon hai")), {
    kind: "online",
    name: "",
  });
  assert.equal(liveIntent(self("chest kaise banaye")), undefined);
  const { chat, jobs, inputs, sent } = conversation(
    t,
    [],
    [
      gear("firework_rocket x33"),
      gear("firework_rocket x33"),
      "riverleaf: Target: spruce_planks",
      "riverleaf: Target: nether_portal",
      "riverleaf: Chest: golden_carrot x20, hopper x12",
      "riverleaf: Coords: world 120 65 140",
    ],
  );
  await chat.respond(self("mere haath me kya hai ??"));
  await chat.respond(self("mere left haath me kya hai ??"));
  await chat.respond(self("ye kya hai"));
  await chat.respond(self("mere aage kya hai ye"));
  await chat.respond(self("iss chest me kya rakha hai"));
  await chat.respond(self("mere coords kya hai"));
  assert.equal(jobs.length, 6);
  assert.equal(inputs.length, 0);
  assert.equal(sent[0], "Tere haath mein 33 Firework Rockets hain.");
  assert.equal(sent[1], "Offhand mein Shield hai.");
  assert.equal(sent[2], "Saamne Spruce Planks hai.");
  assert.equal(sent[3], "Saamne Nether Portal hai.");
  assert.equal(sent[4], "riverleaf: Chest: golden_carrot x20, hopper x12");
  assert.equal(sent[5], "riverleaf: Coords: world 120 65 140");
});
test("multi-provider failover (Gemini -> OpenAI -> OpenRouter -> Workers AI) and security", async (t) => {
  const { db } = memory(),
    sent = [],
    providerCalls = [],
    workerAiCalls = [],
    jobs = [];
  let stage = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    providerCalls.push(targetUrl);
    if (targetUrl.includes("generativelanguage.googleapis.com")) {
      return new Response("quota exceeded", { status: 429 });
    }
    if (targetUrl.includes("api.openai.com")) {
      return new Response("insufficient_quota", { status: 402 });
    }
    if (targetUrl.includes("openrouter.ai")) {
      stage++;
      if (stage === 1) {
        return new Response(
          JSON.stringify({
            choices: [
              {
                message: {
                  content: JSON.stringify({
                    action: "tool", intent: "live",
                    tool: "hand",
                    target: "Alex",
                  }),
                },
              },
            ],
          }),
          { status: 200 },
        );
      }
      if (stage === 2) {
        return new Response(
          JSON.stringify({
            choices: [
              {
                message: {
                  content:
                    '```json\n{"action":"tool","intent":"live","tool":"block"}\n```',
                },
              },
            ],
          }),
          { status: 200 },
        );
      }
      return new Response("rate limited", { status: 429 });
    }
    throw new Error("Unexpected URL: " + targetUrl);
  });
  const extConfig = {
    ...c,
    GEMINI_API_KEY: "gem-secret-key",
    OPENAI_API_KEY: "oa-secret-key",
    OPENROUTER_API_KEY: "or-secret-key",
    AI: {
      run: async (_, opts) => {
        workerAiCalls.push(opts.messages);
        return { response: "New Delhi hai bhai." };
      },
    },
  };
  const chat = new Chat(db, extConfig, {
    connected: () => true,
    query: async (job) => {
      jobs.push(job);
      return job.kind === "block"
        ? "riverleaf: Target: spruce_planks"
        : gear("firework_rocket x33");
    },
  });
  // Turn 1: Gemini 429 -> OpenAI 402 -> OpenRouter succeeds; spoofed target "Alex" is ignored.
  await chat.respond(self("mere haath me kya hai"));
  assert.deepEqual(jobs, [{ kind: "gear", name: "riverleaf" }]);
  assert.equal(sent[0], "Tere haath mein 33 Firework Rockets hain.");
  assert.equal(providerCalls.length, 3);
  // Turn 2: Gemini & OpenAI are in cooldown, so only OpenRouter is called.
  await chat.respond(self("ye kya hai"));
  assert.equal(sent[1], "Saamne Spruce Planks hai.");
  assert.equal(providerCalls.length, 4);
  // Turn 3: OpenRouter also hits 429 -> falls back seamlessly to Workers AI.
  await chat.respond(self("india ki capital kya hai?"));
  assert.equal(sent[2], "New Delhi hai bhai.");
  assert.equal(workerAiCalls.length, 1);
  // Status reports provider states without exposing secret keys.
  await chat.respond(self("status"));
  assert.match(sent[3], /Providers: gemini\(cooldown\), openai\(cooldown\), openrouter\(cooldown\)/);
  assert.doesNotMatch(sent[3], /gem-secret|oa-secret|or-secret/);
});
test("meta follow-up ('kese pata chala') receives category-only action note without leaking Paper values", async (t) => {
  const { db } = memory(),
    sent = [],
    prompts = [];
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    const body = JSON.parse(opts.body);
    prompts.push(body.systemInstruction.parts[0].text);
    const reply =
      prompts.length === 1
        ? { action: "tool", intent: "live", tool: "block" }
        : {
            action: "reply",
            reply: "XyranBridge server plugin se check kiya kyunki tune G menu mein Block ON kiya hai.",
          };
    return new Response(
      JSON.stringify({
        candidates: [{ content: { parts: [{ text: JSON.stringify(reply) }] } }],
      }),
      { status: 200 },
    );
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key" },
    {
      connected: () => true,
      query: async () => "riverleaf: Target: torch",
    },
  );
  await chat.respond(self("ye kya hai"));
  await chat.respond(self("kese pata chala"));
  assert.equal(sent[0], "Saamne Torch hai.");
  assert.match(sent[1], /XyranBridge/);
  assert.match(prompts[1], /checked block via XyranBridge/);
  assert.doesNotMatch(prompts[1], /torch/i);
});
test("on-demand vision attaches screenshots only when the vision tool is requested", async (t) => {
  const { db } = memory(),
    sent = [],
    geminiBodies = [],
    visionLookups = [];
  let call = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    const body = JSON.parse(opts.body);
    geminiBodies.push(body);
    call++;
    const payload =
      call === 1
        ? { action: "reply", reply: "Haan bhai bol, kya scene hai?" }
        : call === 2
          ? { action: "tool", intent: "live", tool: "vision" }
          : {
              action: "reply",
              reply: "Aasman mein tera mob farm dikh raha hai bhai!",
            };
    return new Response(
      JSON.stringify({
        candidates: [
          { content: { parts: [{ text: JSON.stringify(payload) }] } },
        ],
      }),
      { status: 200 },
    );
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key", VISION_KEY: "a".repeat(64) },
    new PaperLink(),
    async (player, questionTime) => {
      visionLookups.push({ player, questionTime });
      assert.equal(player, "riverleaf");
      assert.ok(typeof questionTime === "number" && questionTime > 0);
      return { mime: "image/jpeg", base64: "AAAA".repeat(40) };
    },
  );
  // Casual banter never fetches or attaches screenshots
  await chat.respond(self("arey bhai"));
  assert.equal(sent[0], "Haan bhai bol, kya scene hai?");
  assert.equal(visionLookups.length, 0);
  assert.equal(geminiBodies[0].contents[0].parts.length, 1);
  assert.match(geminiBodies[0].systemInstruction.parts[0].text, /fresh observation/);
  // Visual question invokes vision tool -> fetches fresh screenshot and answers visually
  await chat.respond(self("ye kya hai"));
  assert.equal(visionLookups.length, 1);
  assert.equal(geminiBodies.length, 3);
  assert.match(geminiBodies[1].systemInstruction.parts[0].text, /one of:[^"]*\bvision\b/);
  const parts = geminiBodies[2].contents.at(-1).parts;
  assert.equal(parts[1].inlineData.mimeType, "image/jpeg");
  assert.equal(parts[1].inlineData.data, "AAAA".repeat(40));
  assert.match(
    geminiBodies[2].systemInstruction.parts[0].text,
    /NEVER narrate the Minecraft chat box/i,
  );
  assert.equal(sent[1], "Aasman mein tera mob farm dikh raha hai bhai!");
  await chat.respond(self("status"));
  assert.match(sent[2], /Vision on/);
});
test("spectator snapshot synthesizes natural Hinglish server overview without command nags", async (t) => {
  const { db } = memory(),
    sent = [],
    jobs = [];
  let call = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    call++;
    const payload =
      call === 1
        ? { action: "tool", intent: "live", tool: "snapshot" }
        : {
            action: "reply",
            reply:
              "Riverleaf abhi world mein 120 65 140 pe Diamond Pickaxe se stone tod raha hai.",
          };
    return new Response(
      JSON.stringify({
        candidates: [{ content: { parts: [{ text: JSON.stringify(payload) }] } }],
      }),
      { status: 200 },
    );
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key" },
    {
      connected: () => true,
      query: async (job) => {
        jobs.push(job);
        return "riverleaf: world 120 65 140, 10.0 hearts, food 20/20, hand diamond_pickaxe x1, 5 broken (last: stone)";
      },
    },
  );
  await chat.respond(parse(msg("@ai server pe kon kaha hai aur kya kar raha hai?"), c));
  assert.deepEqual(jobs, [{ kind: "snapshot", name: "" }]);
  assert.equal(
    sent[0],
    "Riverleaf abhi world mein 120 65 140 pe Diamond Pickaxe se stone tod raha hai.",
  );
  assert.doesNotMatch(sent[0], /\/xyran/);
});
test("entity sight handles aimed mobs directly", async (t) => {
  const { chat, sent } = conversation(t, [], ["riverleaf: Entity: zombie (3m)"]);
  await chat.respond(self("ye kya hai"));
  assert.equal(sent[0], "Saamne Zombie (3m door) hai.");
});
test("VisionStore consumes screenshots once and rejects stale screenshots from earlier turns", () => {
  const store = new VisionStore();
  // First location screenshot arrives at t=1000
  store.put("Riverleaf", "OLD_LOC_1", 1000);
  const first = store.take("riverleaf", 500, 1200);
  assert.equal(first?.base64, "OLD_LOC_1");
  // Consumed screenshot must not be returned again when moving to location 2
  assert.equal(store.take("riverleaf", 500, 1300), undefined);
  // Leftover unconsumed screenshot from an earlier turn (t=1000) is dropped when new question arrives at t=12000
  store.put("riverleaf", "LEFTOVER_HELLO", 1000);
  assert.equal(store.take("riverleaf", 12000 - 5000, 12100), undefined);
  // Fresh upload at t=12300 for the t=12000 question is accepted once (even slightly before q.time)
  store.put("riverleaf", "NEW_LOC_2", 11800, undefined, "probe_q2");
  // Mismatched probe hash (rapid second question) must NOT consume q2's frame
  assert.equal(store.take("riverleaf", 12000 - 5000, 12250, "probe_q3"), undefined);
  // Matching probe hash consumes q2's frame cleanly
  const second = store.take("riverleaf", 12000 - 5000, 12300, "probe_q2");
  assert.equal(second?.base64, "NEW_LOC_2");
  assert.equal(store.take("riverleaf", 12000 - 5000, 12400, "probe_q2"), undefined);
});
test("broad food item queries scan full inventory so cooked variants are never missed", async (t) => {
  const { db } = memory(),
    sent = [],
    jobs = [];
  let call = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    call++;
    const payload =
      call === 1
        ? { action: "tool", intent: "live", tool: "items", item: "chicken" }
        : {
            reply:
              "Haan bhai, teri inventory mein 24 cooked chicken aur 50 cooked beef padi hain!",
          };
    return new Response(
      JSON.stringify({
        candidates: [{ content: { parts: [{ text: JSON.stringify(payload) }] } }],
      }),
      { status: 200 },
    );
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key" },
    {
      connected: () => true,
      query: async (job) => {
        jobs.push(job);
        return "riverleaf: bamboo_planks x16, chest x49, cooked_beef x50, cooked_chicken x24, golden_carrot x20";
      },
    },
  );
  await chat.respond(self("chicken bhi"));
  assert.deepEqual(jobs, [{ kind: "items", name: "riverleaf", item: undefined }]);
  assert.equal(
    sent[0],
    "Haan bhai, teri inventory mein 24 cooked chicken aur 50 cooked beef padi hain!",
  );
});
test("Discord speaker can follow up with 'uske paas kya kya hai' or prefix name 'river'", async (t) => {
  const { db } = memory(),
    sent = [],
    jobs = [];
  let call = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    call++;
    const payload =
      call === 1
        ? { action: "tool", intent: "live", tool: "online" }
        : call === 2
          ? { action: "reply", reply: "Server pe abhi riverleaf online hai." }
          : call === 3
            ? { action: "tool", intent: "live", tool: "items", target: "riverleaf" }
            : { action: "reply", reply: "Uske paas 24 cooked chicken hai." };
    return new Response(
      JSON.stringify({
        candidates: [{ content: { parts: [{ text: JSON.stringify(payload) }] } }],
      }),
      { status: 200 },
    );
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key" },
    {
      connected: () => true,
      query: async (job) => {
        jobs.push(job);
        return job.kind === "online"
          ? "Online (1): riverleaf"
          : "riverleaf: cooked_chicken x24";
      },
    },
  );
  await chat.respond(parse(msg("@ai server me kon hai?"), c));
  await chat.respond(parse(msg("@ai uske paas kya kya hai"), c));
  assert.deepEqual(jobs, [
    { kind: "online", name: "" },
    { kind: "items", name: "riverleaf", item: undefined },
  ]);
  assert.equal(sent[1], "Uske paas 24 cooked chicken hai.");
  // Prefix name in Discord query ("river") also permits target="riverleaf" cleanly
  call = 2;
  await chat.respond(parse(msg("@ai bhai ye river ke inv me kya kya hai"), c));
  assert.equal(jobs[2].name, "riverleaf");
});
test("items synthesis accepts plain prose and filtered food fallback never dumps raw inventory", async (t) => {
  const { db } = memory(),
    sent = [];
  let mode = "all429_synth",
    step = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    step++;
    if (step === 1)
      return new Response(
        JSON.stringify({
          candidates: [
            {
              content: {
                parts: [
                  {
                    text: JSON.stringify({
                      action: "tool", intent: "live",
                      tool: "items",
                      item: "chicken",
                    }),
                  },
                ],
              },
            },
          ],
        }),
        { status: 200 },
      );
    if (mode === "all429_synth") return new Response("rate limit", { status: 429 });
    return new Response(
      JSON.stringify({
        choices: [{ message: { content: "Tere paas 24 Cooked Chicken hain bhai!" } }],
      }),
      { status: 200 },
    );
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key", OPENROUTER_API_KEY: "or-key" },
    {
      connected: () => true,
      query: async () =>
        "riverleaf: bamboo_slab x16, black_stained_glass x54, chest x49, cooked_beef x49, cooked_chicken x24, golden_carrot x20",
    },
  );
  // Turn 1: all providers hit 429 during synthesis -> deterministic food fallback answers concisely
  await chat.respond(self("meri inv me kitne chicken hai"));
  assert.equal(sent[0], "Inventory mein 24 Cooked Chicken hain.");
  // Turn 2: Gemini still blocked; OpenRouter returns plain prose (non-JSON) during synthesis
  db.set("extBlocked:gemini", 0);
  db.set("extBlocked:openrouter", 0);
  mode = "prose_synth";
  step = 0;
  await chat.respond(self("abhi kitne chicken hai?"));
  assert.equal(sent[1], "Tere paas 24 Cooked Chicken hain bhai!");
});
test("visual synthesis clears earlier location history and never strips screenshot on OpenRouter 400", async (t) => {
  const { db } = memory(),
    sent = [],
    geminiBodies = [],
    openrouterBodies = [];
  // Seed old carrot-farm visual turn into DB history
  const seedQ = self("gazar farm kaha hai");
  db.claim(seedQ, Date.now() - 60000);
  db.finish(seedQ, "sent", "Arre wahi carrot farm aur wooden fences hai.");
  let step = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    const body = JSON.parse(opts.body);
    if (targetUrl.includes("generativelanguage")) {
      geminiBodies.push(body);
      step++;
      if (step === 1)
        return new Response(
          JSON.stringify({
            candidates: [
              {
                content: {
                  parts: [
                    { text: JSON.stringify({ action: "tool", intent: "live", tool: "vision" }) },
                  ],
                },
              },
            ],
          }),
          { status: 200 },
        );
      return new Response(
        JSON.stringify({
          candidates: [
            {
              content: {
                parts: [
                  { text: "Saamne ek Nether Portal aur nether wart farm hai." },
                ],
              },
            },
          ],
        }),
        { status: 200 },
      );
    }
    openrouterBodies.push(body);
    if (openrouterBodies.length === 1)
      return new Response(
        JSON.stringify({
          choices: [{ message: { content: JSON.stringify({ action: "tool", intent: "live", tool: "vision" }) } }],
        }),
        { status: 200 },
      );
    return new Response("image not supported", { status: 400 });
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key", OPENROUTER_API_KEY: "or-key", VISION_KEY: "a".repeat(64) },
    new PaperLink(),
    async () => ({ mime: "image/jpeg", base64: "BBBB".repeat(40) }),
  );
  await chat.respond(self("saamne kya hai"));
  // Synthesis call (geminiBodies[1]) must NOT include old "carrot farm" turns
  assert.equal(geminiBodies[1].contents.length, 1);
  assert.equal(sent[0], "Saamne ek Nether Portal aur nether wart farm hai.");
  // If Gemini is blocked and OpenRouter returns 400 on vision with no factText, it must NOT retry blind
  db.set("extBlocked:gemini", Date.now() + 60000);
  await chat.respond(self("ab ye kya hai?"));
  assert.equal(openrouterBodies.length, 2);
  assert.match(sent[1], /Screenshot mil gaya.*process nahi/);
});
test("block queries with position phrases and conversational resets ('kyu', 'kya hua') work cleanly", async (t) => {
  // liveIntent matches 'ye konsa block hai mere theek aage' in fallback mode too
  assert.deepEqual(
    liveIntent(parse(mc("riverleaf » @ai ye konsa block hai mere theek aage"), c)),
    { kind: "block", name: "riverleaf" },
  );
  const { db } = memory(),
    sent = [],
    prompts = [],
    jobs = [];
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    const body = JSON.parse(opts.body);
    const sys = body.systemInstruction?.parts?.[0]?.text ?? body.messages?.[0]?.content ?? "";
    prompts.push(sys);
    const userMsg = body.contents?.at(-1)?.parts?.[0]?.text ?? "";
    // The model explicitly requests fresh perception.
    if (targetUrl.includes("generativelanguage")) {
      return new Response(
        JSON.stringify({
          candidates: [
            {
              content: {
                parts: [
                  {
                    text: userMsg.includes("block")
                      ? JSON.stringify({ action: "tool", intent: "live", tool: "block" })
                      : "Arre kuch nahi bhai, bas chill kar raha hoon!",
                  },
                ],
              },
            },
          ],
        }),
        { status: 200 },
      );
    }
    // OpenRouter plain prose reply on 'kyu'
    return new Response(
      JSON.stringify({
        choices: [{ message: { content: "Kyuki abhi check kar raha tha bhai." } }],
      }),
      { status: 200 },
    );
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key", OPENROUTER_API_KEY: "or-key" },
    {
      connected: () => true,
      queryWithData: async (job) => {
        jobs.push(job);
        return {
          text: "riverleaf: Target: grass_block",
          data: { kind: "block", name: "riverleaf", block: "grass_block" },
        };
      },
    },
  );
  await chat.respond(self("ye konsa block hai mere theek aage"));
  assert.equal(sent[0], "Saamne Grass Block hai.");
  assert.deepEqual(jobs, [{ kind: "block", name: "riverleaf" }]);
  // Conversational 'kyu' must NOT carry sticky previous="block" topic and OpenRouter plain prose works
  db.set("extBlocked:gemini", Date.now() + 60000);
  await chat.respond(self("kyu"));
  assert.match(prompts[1], /old topic alone never authorizes/i);
  assert.equal(jobs.length, 1);
  assert.equal(sent[1], "Kyuki abhi check kar raha tha bhai.");
});
test("read-only logs tool allows owner Discord & MC OP without polluting public history", async (t) => {
  const { db } = memory(),
    sent = [],
    jobs = [];
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const targetUrl = String(url);
    if (targetUrl.startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    const body = JSON.parse(opts.body);
    const userMsg = body.contents?.at(-1)?.parts?.[0]?.text ?? "";
    const payload = userMsg.includes("[Verified live server data]:")
      ? "TPS 20.0 hai aur koi error nahi dikh raha bhai."
      : JSON.stringify({
          action: "tool", intent: "live",
          tool: "logs",
          item: userMsg.includes("errors") ? "errors" : undefined,
        });
    return new Response(
      JSON.stringify({
        candidates: [{ content: { parts: [{ text: payload }] } }],
      }),
      { status: 200 },
    );
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "gem-key" },
    {
      connected: () => true,
      queryWithData: async (job) => {
        jobs.push(job);
        return {
          text: "TPS 20.0/20.0, MSPT 8.2ms, RAM 1024/4096MB, Online 1, Plugins 8; No warnings or errors",
        };
      },
    },
  );
  // Non-owner Discord user cannot access server logs
  await chat.respond(parse(msg("@ai console errors dikha", { id: "999999999999999999" }), c));
  assert.match(sent[0], /owner ya OP/i);
  assert.equal(jobs.length, 0);
  // Owner on Discord can inspect read-only logs, never leaked to public history
  await chat.respond(parse(msg("@ai console errors dikha", { id: c.OWNER_ID }), c));
  assert.deepEqual(jobs[0], { kind: "logs", name: "", item: "errors" });
  assert.equal(sent[1], "TPS 20.0 hai aur koi error nahi dikh raha bhai.");
  assert.equal(db.context(Date.now(), c).length, 0);
  // MC caller forwards caller username so Paper verifies p.isOp()
  await chat.respond(self("tps aur logs check kar"));
  assert.deepEqual(jobs[1], { kind: "logs", name: "riverleaf", item: undefined });
});

test("SMP chat replay: banter, corrections and recall cannot invoke Paper or vision", async (t) => {
  const { db } = memory();
  const jobs = [], sent = [], prompts = [];
  const config = { ...c, TRIGGER: "xyran", GEMINI_API_KEY: "test", VISION_KEY: "test" };
  const ask = (line) => parse(mc("riverleaf » " + line), config);
  db.finish(parse(mc("Steve » xyran secret farm"), config), "sent", "Steve's farm");
  db.finish(ask("xyran humne gazar farm banaya"), "sent", "Nice!");
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const body = JSON.parse(opts.body);
    if (String(url).startsWith("https://discord.com/")) {
      sent.push(body.content);
      return new Response();
    }
    prompts.push(body);
    const question = body.contents.at(-1).parts[0].text;
    const answer = question.includes("konsa block")
      ? { action: "tool", intent: "live", tool: "block" }
      : question.includes("data") ? { action: "reply", reply: "Recent chat aur kuch saved notes." }
      : question.includes("yaad") ? { action: "reply", reply: "Farm yaad hai." }
      : { action: "tool", intent: "chat", tool: question.includes("aur batao") ? "chest" : "block" };
    return Response.json({ candidates: [{ content: { parts: [{ text: JSON.stringify(answer) }] } }] });
  });
  const chat = new Chat(db, config, {
    connected: () => true,
    queryWithData: async job => {
      jobs.push(job.kind);
      return { text: "32 blocks ke andar koi block target nahi hai." };
    },
  });
  await chat.respond(ask("xyran ye konsa block hai"));
  for (const line of ["aur batao xyran bhai", "kya bol rahe ho xyran",
    "mai toh waha se hatt gaya still tum abhi bhi usi pe atke huye ho xyran",
    "tum apna data khud handle krte ho xyran ?", "gazar farm yaad hai xyran",
    "xyran arey hamne ek banaya tha bhai"]) await chat.respond(ask(line));
  assert.deepEqual(jobs, ["block"]);
  assert.equal(sent.length, 7);
  assert.match(sent[4], /history|chat/i);
  assert.match(sent[5], /yaad|detail|context/i);
  const recall = prompts.find(p => p.contents.at(-1).parts[0].text === "gazar farm yaad hai");
  assert.match(JSON.stringify(recall), /humne gazar farm banaya/);
  assert.doesNotMatch(JSON.stringify(recall.contents), /Steve|32 blocks|Recent live topic/);
  assert.equal(prompts[1].contents.length, 1);
  await chat.respond(ask("xyran ab mere saamne konsa block hai"));
  assert.deepEqual(jobs, ["block", "block"]);
});

test("Workers AI cannot turn a memory question into a live CHECK", async (t) => {
  const { chat, jobs, sent } = conversation(t, ["CHECK BUILD", "Which farm?", "CHECK HAND", "Sorry, misunderstood."], ["bad"]);
  await chat.respond(self("do you remember our carrot farm?"));
  await chat.respond(self("kya bol rahe ho bhai"));
  assert.deepEqual(jobs, []);
  assert.equal(sent.length, 2);
  assert.doesNotMatch(sent.join(" "), /CHECK|bad/);
});

test("recall uses the speaker's earlier words even after other players fill shared history", async (t) => {
  const { chat, db, inputs, sent, jobs } = conversation(t, ["Tune river ke paas farm banaya tha."], []);
  const old = { ...self("river ke paas carrot farm banaya"), time: Date.now() - 3600000 };
  db.finish(old, "sent", "old unrelated chest response", { topic: "carrot_farm", quote: old.prompt });
  for (let i = 0; i < 10; i++)
    db.finish(parse(mc("Steve » @ai my farm " + i), c), "sent", "Other player's reply");
  await chat.respond(self("carrot farm yaad hai?"));
  assert.match(JSON.stringify(inputs), /river ke paas carrot farm/);
  assert.doesNotMatch(JSON.stringify(inputs), /old unrelated chest|my farm|Other player's reply/);
  assert.match(sent[0], /river/);
  assert.equal(jobs.length, 0);
});

test("a model-selected build survives restart and 10 days, supports corrections and expires", async (t) => {
  const { db, sql } = memory(), sent = [], bodies = [];
  const day = 86400000, now = Date.now();
  const q = self("humne river ke paas carrot farm banaya");
  const config = { ...c, GEMINI_API_KEY: "fake" };
  const updates = [
    { action: "reply", reply: "Nice!", memory: { topic: "carrot_farm", quote: q.prompt } },
    { action: "reply", reply: "Haan, river ke paas wala." },
    { action: "reply", reply: "Got it.", memory: { topic: "carrot_farm", quote: "farm moved to the hillside" } },
  ];
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const body = JSON.parse(opts.body);
    if (String(url).startsWith("https://discord.com/")) {
      sent.push(body.content);
      return new Response();
    }
    bodies.push(body);
    return Response.json({ candidates: [{ content: { parts: [{ text: JSON.stringify(updates.shift()) }] } }] });
  });
  await new Chat(db, config).respond(q);
  assert.deepEqual(sent, ["Nice!"]);
  assert.equal(db.notes(q.actor, now).length, 1);
  const later = now + 10 * day;
  t.mock.method(Date, "now", () => later);
  const restarted = new Memory(sql);
  restarted.cleanup(later, c);
  assert.equal(restarted.context(later, c).length, 0);
  const chat = new Chat(restarted, config);
  await chat.respond({ ...self("gajar waali jagah yaad hai?"), time: later });
  assert.match(JSON.stringify(bodies[1].contents), /river ke paas carrot farm/);
  assert.equal(sent[1], "Haan, river ke paas wala.");
  await chat.respond({ ...self("farm moved to the hillside"), time: later });
  assert.deepEqual(restarted.notes(q.actor, later).map(row => row.quote), ["farm moved to the hillside"]);
  assert.equal(bodies.length, 3);
  assert.equal(restarted.notes(q.actor, later + 91 * day).length, 0);
  restarted.cleanup(later + 91 * day, c);
  assert.equal(sql.exec("SELECT * FROM memories").toArray().length, 0);
});

test("bounded notes, actor isolation, no invented quotes, failed saves, credentials or cross-player forget", async (t) => {
  const { db, sql } = memory();
  const now = Date.now();
  for (const [quote, source, status] of [
    ["invented castle", "small hut", "sent"], ["token abcde", "token abcde", "sent"],
    ["made a village", "made a village", "failed"], ["our farm", "our farm?", "sent"],
  ]) db.finish(self(source), status, "ok", { topic: "home", quote });
  assert.equal(db.notes("m:riverleaf", now).length, 0);
  for (let i = 0; i < 12; i++) {
    const q = { ...self("built tower " + i), time: now - 100 + i };
    db.finish(q, "sent", "ok", { topic: "tower_" + i, quote: q.prompt });
  }
  assert.equal(db.notes("m:riverleaf", now).length, 8);
  assert.equal(db.notes("m:riverleaf", now)[0].quote, "built tower 11");
  const other = parse(msg("@ai made the lighthouse"), c);
  db.finish(other, "sent", "ok", { topic: "house", quote: other.prompt });
  assert.doesNotMatch(JSON.stringify(db.working(other,c,now)), /built tower/);
  assert.doesNotMatch(JSON.stringify(db.working(self("our plans?"),c,now)), /lighthouse/);
  t.mock.method(globalThis, "fetch", async () => new Response());
  await new Chat(db,c).respond(self("forget"));
  assert.equal(db.notes("m:riverleaf",now).length, 0);
  assert.equal(db.context(now,c,"m:riverleaf").length, 0);
  assert.equal(db.notes(other.actor,now).length, 1);
  db.forget();
  assert.equal(sql.exec("SELECT * FROM memories").toArray().length, 0);
});

test("Workers AI remembers an exact quote without leaking metadata, live reads never enter history", async (t) => {
  const quote = "my favourite build is the windmill";
  const { chat, db, sent, jobs } = conversation(t, [
    JSON.stringify({ reply: "Nice!", memory: {topic:"build", quote} }),
  ], [gear("apple x3")]);
  await chat.respond(self(quote));
  await chat.respond(self("mere haath me kya hai"));
  assert.equal(sent[0], "Nice!");
  assert.equal(db.notes("m:riverleaf",Date.now())[0].quote, quote);
  assert.equal(jobs.length,1);
  assert.doesNotMatch(JSON.stringify(db.context(Date.now(),c)), /apple/);
});

test("a contradictory tool intent cannot fall through to a keyword-based lookup", async (t) => {
  const { db } = memory(), jobs = [];
  t.mock.method(globalThis, "fetch", async url => String(url).startsWith("https://discord.com/")
    ? new Response() : Response.json({ candidates:[{content:{parts:[{text:JSON.stringify({
      action:"tool",intent:"recall",tool:"hand",
    })}]}}]}));
  const chat = new Chat(db, { ...c, GEMINI_API_KEY:"fake" }, {
    connected: () => true, query: async job => { jobs.push(job); return "bad"; },
  });
  await chat.respond(self("what am I holding"));
  assert.deepEqual(jobs, []);
});

for (const mode of ["missing", "reject", "inspect", "wrong tool", "exact"]) {
  test("spectator evidence: " + mode, async t => {
    const {db}=memory(), sent=[], jobs=[], images=[];
    let captures=0, requests=0;
    t.mock.method(globalThis,"fetch",async(url,opts)=>{
      const body=JSON.parse(opts.body);
      if(String(url).startsWith("https://discord.com/")){
        sent.push(body.content);
        return new Response();
      }
      const tool = ["wrong tool","exact"].includes(mode) ? "block" : "vision";
      const focus = mode === "exact" ? "exact" : mode === "inspect" ? "inspect" : "scene";
      if(++requests === 1) return Response.json({choices:[{message:{
        content:JSON.stringify({action:"tool",intent:"live",tool,focus})
      }}]});
      images.push(body.messages.at(-1).content);
      if (mode === "reject") return new Response("image unsupported",{status:400});
      return Response.json({choices:[{message:{content:"Repeater ka output check kar."}}]});
    });
    const chat = new Chat(db,{...c,OPENROUTER_API_KEY:"fake",VISION_KEY:"a".repeat(64)},{
      connected:()=>true,
      query:async job=>{
        jobs.push(job.kind);
        return job.kind==="build" ? "riverleaf: 11x11x11 sample: stone x30" : "riverleaf: Target: dirt_path";
      }
    },async()=>{
      captures++;
      if (mode!=="missing") return {mime:"image/jpeg",base64:"AAAA".repeat(40),state:"Block{minecraft:repeater}[delay=3,powered=false]"};
    });
    await chat.respond(self(mode==="exact"?"which block is this?":"ye konsa stucture hai"));
    if(mode==="exact"){
      assert.equal(captures,0);
      assert.match(sent[0], /Dirt Path/);
      return;
    }
    assert.equal(captures,1);
    assert.doesNotMatch(sent[0],/Dirt Path/i);
    assert.deepEqual(db.context(Date.now(),c),[]);
    if(mode==="missing"){
      assert.deepEqual(jobs,[]);
      assert.match(sent[0],/screenshot nahi mila/);
    } else {
      assert.equal(images.length,1);
      assert.equal(images[0][1].type,"image_url");
      assert.match(images[0][0].text,/delay=3/);
      if(mode==="inspect"){
        assert.deepEqual(jobs,["block","build"]);
        assert.match(images[0][0].text,/stone x30/);
      }
      assert.match(sent[0],mode==="reject"?/process nahi/:/Repeater/);
    }
    await chat.respond(self("vision status"));
    assert.match(sent[1],mode==="missing"?/no fresh frame/:mode==="reject"?/provider failed/:/image processed/);
  });
}

test("provider cooldown cannot substitute a crosshair hit for an ambiguous scene",async t=>{
  const {db}=memory(), sent=[], jobs=[];
  t.mock.method(globalThis,"fetch",async(_, opts)=>{
    sent.push(JSON.parse(opts.body).content);
    return new Response();
  });
  db.set("extBlocked:gemini", Date.now()+60000);
  const chat=new Chat(db,{...c,GEMINI_API_KEY:"fake",VISION_KEY:"a".repeat(64)}, {
    connected:()=>true,query:async job=>{jobs.push(job.kind);return "riverleaf: Target: dirt";}
  });
  await chat.respond(self("ye kya hai"));
  assert.deepEqual(jobs,[]);
  assert.match(sent[0],/Vision model/);
  await chat.respond(self("block"));
  assert.deepEqual(jobs,["block"]);
});

test("confirmation stays conversational even if a provider requests another screenshot", async t => {
  const {db}=memory(), sent=[], prompts=[], jobs=[];
  let frames=0;
  t.mock.method(globalThis,"fetch",async (url,opts)=>{
    const b=JSON.parse(opts.body);
    if(String(url).startsWith("https://discord.com/")){
      sent.push(b.content);
      return new Response();
    }
    const parts=b.contents.at(-1).parts;
    prompts.push(b.systemInstruction.parts[0].text);
    const visual={action:"tool",intent:"live",tool:"vision"};
    const response=parts.length>1 ? "Nether portal hai." :
      JSON.stringify(parts[0].text==="yes" ? {action:"reply",reply:"Bhai, kya haal?"} :
        parts[0].text==="thanks" ? {action:"reply",reply:"Anytime! Wheat farm ke paas khada hai na?"} : visual);
    return Response.json({candidates:[{content:{parts:[{text:response}]}}]});
  });
  const chat=new Chat(db,{...c,GEMINI_API_KEY:"fake",VISION_KEY:"test",
    AI:{run:async()=>({response:"Samajh gaya!"})}},{
    connected:()=>false,query:async job=>{jobs.push(job);return "unexpected";}
  },async()=>{frames++;return {mime:"image/jpeg",base64:"BBBB".repeat(40)};});
  await chat.respond(self("ye structure kya hai"));
  for (const line of ["sahi pakde","yes","thanks"]) await chat.respond(self(line));
  assert.equal(frames,1);
  assert.deepEqual(jobs,[]);
  assert.deepEqual(sent,["Nether portal hai.","Samajh gaya!","Samajh gaya!","Anytime!"]);
  assert.match(prompts[1],/name just the requested subject/);
  assert.match(prompts[2],/conversational acknowledgement/);
  await chat.respond(self("haan, ab ye structure bata"));
  assert.equal(frames,2);
  assert.equal(sent.at(-1),"Nether portal hai.");
});

test("pointing at different entities reads only the current speaker's target",async t=>{
  const {chat,jobs,sent,inputs}=conversation(t,[],[
    "riverleaf: Entity: villager (3m)",
    "riverleaf: Entity: PlayerOak (8m)",
    "Steve: Entity: zombie (12m)",
    "riverleaf: Target: grass_block"
  ]);
  for(const line of ["ye kon hai","bhai yeh kaun hai?","who is that?","ये कौन है?"])
    await chat.respond(self(line));
  assert.deepEqual(jobs,Array(4).fill({kind:"block",name:"riverleaf"}));
  assert.equal(inputs.length,0);
  assert.match(sent[0],/Villager/);
  assert.match(sent[1],/PlayerOak/);
  assert.doesNotMatch(sent.join(" "),/zombie|grass|world|hearts|nearby/i);
});

test("missed entity uses only a fresh frame, without a snapshot or extra model selection call",async t=>{
  const {db}=memory(),sent=[],jobs=[],calls=[];
  t.mock.method(globalThis,"fetch",async(url,opts)=>{
    const body=JSON.parse(opts.body);
    if(String(url).startsWith("https://discord.com/")){
      sent.push(body.content);
      return new Response();
    }
    calls.push(body);
    return Response.json({choices:[{message:{content:"Villager hai."}}]});
  });
  const chat=new Chat(db,{...c,OPENROUTER_API_KEY:"test",VISION_KEY:"test"},{
    connected:()=>true,
    query:async job=>{jobs.push(job.kind);return "riverleaf: Target: grass_block";}
  },async()=>({mime:"image/jpeg",base64:"ABCD".repeat(40)}));
  await chat.respond(self("ye kon hai"));
  assert.deepEqual(jobs,["block"]);
  assert.equal(calls.length,1);
  assert.equal(calls[0].messages.at(-1).content[1].type,"image_url");
  assert.deepEqual(sent,["Villager hai."]);
  assert.deepEqual(db.context(Date.now(),c),[]);
});

for (const fail of ["error","echo"]) test("snapshot never falls back to raw chat on "+fail,async t=>{
  const {db}=memory(),sent=[];
  const raw="riverleaf: world 120 66 140, 10.0 hearts, food 20/20, hand bone x2, nearby (villager 20m)";
  let count=0;
  t.mock.method(globalThis,"fetch",async(url,opts)=>{
    if(String(url).startsWith("https://discord.com/")){
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    if(count++ && fail==="error") return new Response("busy",{status:503});
    return Response.json({choices:[{message:{content:count===1?
      JSON.stringify({action:"tool",intent:"live",tool:"snapshot"}):raw}}]});
  });
  const chat=new Chat(db,{...c,OPENROUTER_API_KEY:"test"},{connected:()=>true,query:async()=>raw});
  await chat.respond(self("server pe kon kaha hai aur kya kar raha hai?"));
  assert.equal(count,2);
  assert.equal(sent.length,1);
  assert.doesNotMatch(sent[0],/world|1511|hearts|bone|nearby/);
});

test("hand recheck after a scene reads the new item even with an external provider", async t=>{
  const {db}=memory(),sent=[],jobs=[];
  let calls=0,frames=0;
  t.mock.method(globalThis,"fetch",async(url,opts)=>{
    const b=JSON.parse(opts.body);
    if(String(url).startsWith("https://discord.com/")){
      sent.push(b.content);
      return new Response();
    }
    calls++;
    const prompt=b.messages.at(-1).content;
    const content=typeof prompt!=="string"?"Trading hall hai.":JSON.stringify(
      prompt.includes("haath")?{action:"tool",intent:"live",tool:"hand"}:
      {action:"tool",intent:"live",tool:"block",focus:"exact"});
    return Response.json({choices:[{message:{content}}]});
  });
  const readings=["bone x2","golden_carrot x18"];
  const chat=new Chat(db,{...c,OPENROUTER_API_KEY:"test",VISION_KEY:"test"},{
    connected:()=>true,query:async job=>{
      jobs.push(job.kind);
      return job.kind==="gear"?gear(readings.shift()):"riverleaf: Koi block 32 blocks ke andar target nahi hai.";
    }
  },async()=>{frames++;return {mime:"image/jpeg",base64:"ABCD".repeat(40)};});
  await chat.respond(self("ye kya hai?"));
  await chat.respond(self("mere haath me kya hai?"));
  await chat.respond(self("ab kya hai?"));
  assert.match(sent[0],/Trading hall/);
  assert.match(sent[1],/2 Bones/);
  assert.match(sent[2],/18 Golden Carrots/);
  assert.equal(frames,1);
  assert.equal(calls,3);
  assert.deepEqual(jobs,["block","gear","gear"]);
  await chat.respond(self("ye kya hai?"));
  assert.equal(frames,2);
});

test("AI-first chest synthesis, block-miss vision fallback, and natural coords", async (t) => {
  const { db } = memory(), sent = [], jobs = [];
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    const b = JSON.parse(opts.body);
    if (String(url).startsWith("https://discord.com/")) {
      sent.push(b.content);
      return new Response();
    }
    const prompt = b.messages.at(-1).content;
    if (typeof prompt === "string") {
      if (prompt.includes("Verified live server data")) {
        if (prompt.includes("blaze_rod")) return Response.json({ choices: [{ message: { content: "Is chest me 192 blaze rods aur 243 feathers hain." } }] });
        if (prompt.includes("Coords:")) return Response.json({ choices: [{ message: { content: "Tu abhi Overworld me -1511, 66, -1077 pe khada hai." } }] });
      }
      if (prompt.includes("aur isme")) {
        return Response.json({ choices: [{ message: { content: JSON.stringify({ action: "tool", intent: "live", tool: "chest" }) } }] });
      }
      if (prompt.includes("main kahan hoon")) {
        return Response.json({ choices: [{ message: { content: JSON.stringify({ action: "tool", intent: "live", tool: "coords" }) } }] });
      }
      return Response.json({ choices: [{ message: { content: JSON.stringify({ action: "tool", intent: "live", tool: "block", focus: "exact" }) } }] });
    }
    return Response.json({ choices: [{ message: { content: "Samne ek bada trading hall hai." } }] });
  });
  const chat = new Chat(
    db,
    { ...c, OPENROUTER_API_KEY: "test", VISION_KEY: "test" },
    {
      connected: () => true,
      query: async (job) => {
        jobs.push(job.kind);
        if (job.kind === "chest") return "riverleaf: Chest: blaze_rod x192, feather x243";
        if (job.kind === "coords") return "riverleaf: Coords: world 120 66 140";
        return "riverleaf: Koi block 32 blocks ke andar target nahi hai.";
      },
    },
    async () => ({ mime: "image/jpeg", base64: "ABCD".repeat(40) }),
  );
  await chat.respond(self("aur isme"));
  await chat.respond(self("main kahan hoon"));
  await chat.respond(self("ye kya hai?"));
  assert.match(sent[0], /192 blaze rods/);
  assert.match(sent[1], /-1511, 66, -1077/);
  assert.match(sent[2], /trading hall/);
  assert.deepEqual(jobs, ["chest", "coords", "block"]);
});

test("Chat supports named pets and sign text via Paper bridge", async (t) => {
  const { db } = memory(), sent = [];
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    if (String(url).startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    return new Response();
  });
  const replies = [
    "riverleaf: Entity: cat [named: Maple] (2m)",
    'riverleaf: Target: oak_sign | Sign: "Storage | Level 1"',
  ];
  const chat = new Chat(db, c, {
    connected: () => true,
    query: async () => replies.shift(),
  });
  await chat.respond(self("ye kon hai"));
  await chat.respond(self("block"));
  assert.equal(sent[0], "Saamne Cat hai jiska naam Maple hai (2m door).");
  assert.equal(sent[1], 'Saamne Oak Sign hai, jis par likha hai: "Storage | Level 1".');
});

test("xyran link 1-time code links Minecraft and Discord accounts securely", async (t) => {
  const { db } = memory(), sent = [], jobs = [];
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    if (String(url).startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    return new Response();
  });
  const chat = new Chat(db, c, {
    connected: () => true,
    query: async (job) => {
      jobs.push(job);
      return gear("bone x2");
    },
  });
  await chat.respond(parse(mc("riverleaf » @ai link"), c));
  const codeMatch = /Link code: (\d{6})/.exec(sent[0]);
  assert.ok(codeMatch);
  await chat.respond(parse(msg("@ai link " + codeMatch[1], { id: "11111111111111111" }), c));
  assert.match(sent[1], /jud gayi hai/);
  // 1-time code cannot be reused by another Discord user
  await chat.respond(parse(msg("@ai link " + codeMatch[1], { id: "22222222222222222" }), c));
  assert.match(sent[2], /galat hai ya expire/);
  // Linked Discord user can now ask first-person questions
  await chat.respond(parse(msg("@ai mere haath me kya hai", { id: "11111111111111111" }), c));
  assert.equal(sent[3], "Tere haath mein 2 Bones hain.");
  assert.equal(jobs[0].name, "riverleaf");
  // Unlink restores isolation
  await chat.respond(parse(msg("@ai unlink", { id: "11111111111111111" }), c));
  assert.match(sent[4], /unlink ho gaya/);
  await chat.respond(parse(msg("@ai mere haath me kya hai", { id: "11111111111111111" }), c));
  assert.match(sent[5], /Discord se game name confirm nahi hota/);
});

test("direct screen/vision fast-path skips extra router hop, blocks hallucinated blind reply, and resolves trailing samne entity", async (t) => {
  const { db } = memory(), sent = [], geminiCalls = [];
  let frames = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    if (String(url).startsWith("https://discord.com/")) {
      sent.push(JSON.parse(opts.body).content);
      return new Response();
    }
    const body = JSON.parse(opts.body);
    const parts = body.contents.at(-1).parts;
    geminiCalls.push({ hasImage: parts.length > 1, text: parts[0]?.text ?? "" });
    if (parts.length > 1) {
      return Response.json({ candidates: [{ content: { parts: [{ text: "Nether wart farm aur portal dikh raha hai." }] } }] });
    }
    return Response.json({
      candidates: [{ content: { parts: [{ text: JSON.stringify({ action: "reply", reply: "Screen nahi dikh rahi. Kis cheez pe meri opinion chahiye?" }) }] } }],
    });
  });
  const chat = new Chat(
    db,
    { ...c, GEMINI_API_KEY: "fake", VISION_KEY: "test", AI: { run: async () => ({ response: "ok" }) } },
    { connected: () => true, query: async () => "riverleaf: Entity: villager (4m)" },
    async () => { frames++; return { mime: "image/jpeg", base64: "CCCC".repeat(40) }; },
  );
  await chat.respond(self("meri screen dekh paa rahe ho kya ???"));
  assert.equal(frames, 1);
  assert.equal(geminiCalls.length, 1);
  assert.equal(geminiCalls[0].hasImage, true);
  assert.equal(sent[0], "Nether wart farm aur portal dikh raha hai.");

  await chat.respond(self("meri screen pe kya dikh raha hai"));
  assert.equal(frames, 2);
  assert.equal(geminiCalls.length, 2);
  assert.equal(sent[1], "Nether wart farm aur portal dikh raha hai.");

  // Ambiguous visual prompt where router hallucinates blindness must still trigger Vision
  await chat.respond(self("ye farm kaisa lag raha hai"));
  assert.equal(frames, 3);
  assert.equal(sent[2], "Nether wart farm aur portal dikh raha hai.");

  // Trailing "samne" on identity prompt resolves directly via Paper entity check
  const callsBeforeEntity = geminiCalls.length;
  await chat.respond(parse(mc("riverleaf » @ai ye kon hai samne"), c));
  assert.equal(geminiCalls.length, callsBeforeEntity);
  assert.match(sent[3], /Saamne Villager \(4m door\) hai\./);

  // If router mistakenly picks block+exact on a scene query without saying "block", Vision still runs
  const db2 = memory().db, sent2 = [];
  let frames2 = 0;
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    if (String(url).startsWith("https://discord.com/")) {
      sent2.push(JSON.parse(opts.body).content);
      return new Response();
    }
    const body = JSON.parse(opts.body);
    const parts = body.contents.at(-1).parts;
    if (parts.length > 1) {
      return Response.json({ candidates: [{ content: { parts: [{ text: "Ye ek bada iron farm aur portal area hai." }] } }] });
    }
    return Response.json({
      candidates: [{ content: { parts: [{ text: JSON.stringify({ action: "tool", intent: "live", tool: "block", focus: "exact" }) }] } }],
    });
  });
  const chat2 = new Chat(
    db2,
    { ...c, GEMINI_API_KEY: "fake", VISION_KEY: "test", AI: { run: async () => ({ response: "ok" }) } },
    { connected: () => true, query: async () => "riverleaf: Target: stone_bricks" },
    async () => { frames2++; return { mime: "image/jpeg", base64: "DDDD".repeat(40) }; },
  );
  await chat2.respond(self("ye kya bana hai samne?"));
  assert.equal(frames2, 1);
  assert.equal(sent2[0], "Ye ek bada iron farm aur portal area hai.");
  await chat2.respond(self("ye konsa block hai?"));
  assert.equal(frames2, 1);
  assert.match(sent2[1], /Stone Bricks/);
});
