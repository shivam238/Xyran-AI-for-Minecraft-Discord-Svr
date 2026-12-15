import { editionInstallId, visionPlayer } from "./edition";
import { acknowledgementReply, isAcknowledgement } from "./grounding";
import type { Note } from "./recall";
import {
  Topics,
  metric,
  followUp,
  renderStat,
  readStats,
  isSelf,
  conversationalStat,
  modelCheck,
  type Topic,
  queryFor,
  gearTopic,
  renderHand,
  renderBlock,
  asksTargetIdentity,
  asksDirectScreenVision,
  renderEntity,
} from "./conversation";
import {
  liveIntent,
  explicitIntent,
  normalizeIntentText,
  PaperLink,
  authorized,
  authorizedBearer,
  unavailable,
  noPlayer,
  type Query,
} from "./live";
import { DurableObject } from "cloudflare:workers";
import { clean, parse, command, snow, type Config, type Question } from "./chat";
import {
  availableProviders,
  inferExternal,
  synthesizeExternal,
  providerSummary,
  type ExternalDecision,
  type VisionImage,
} from "./external";
import { Gateway } from "./gateway";
import { Memory } from "./memory";
import { infer, models } from "./provider";

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
export async function post(
  db: Memory,
  c: Config,
  q: Question,
  content: string,
) {
  for (let i = 0; i < 2; i++) {
    const delay = db.get("discordUntil", 0) - Date.now();
    if (delay > 5000) return false;
    if (delay > 0) await sleep(delay);
    if (Date.now() - q.time > 90000) return false;
    const r = await fetch(
      "https://discord.com/api/v10/channels/" + c.CHANNEL + "/messages",
      {
        method: "POST",
        redirect: "manual",
        signal: AbortSignal.timeout(8000),
        headers: {
          Authorization: "Bot " + c.DISCORD_TOKEN,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          content,
          allowed_mentions: { parse: [] },
          flags: 4,
          nonce: q.id,
          enforce_nonce: true,
        }),
      },
    );
    if (r.status === 429) {
      const data = (await r.json().catch(() => ({}))) as {
        retry_after?: number;
      };
      const seconds =
        Number(data.retry_after ?? r.headers.get("retry-after")) || 5;
      db.set("discordUntil", Date.now() + Math.ceil(seconds * 1000) + 100);
      continue;
    }
    if (r.headers.get("x-ratelimit-remaining") === "0")
      db.set(
        "discordUntil",
        Date.now() +
          100 +
          1000 * Number(r.headers.get("x-ratelimit-reset-after")),
      );
    if (r.status === 401 || r.status === 403)
      db.set("discordUntil", Date.now() + 300000);
    await r.body?.cancel();
    return r.ok;
  }
  return false;
}
const foodVariants: Record<string, string[]> = {
  chicken: ["chicken", "cooked_chicken"],
  beef: ["beef", "cooked_beef"],
  steak: ["beef", "cooked_beef"],
  pork: ["porkchop", "cooked_porkchop"],
  porkchop: ["porkchop", "cooked_porkchop"],
  mutton: ["mutton", "cooked_mutton"],
  rabbit: ["rabbit", "cooked_rabbit"],
  cod: ["cod", "cooked_cod"],
  salmon: ["salmon", "cooked_salmon"],
  fish: ["cod", "cooked_cod", "salmon", "cooked_salmon"],
  potato: ["potato", "baked_potato"],
};

function labelItem(id: string) {
  return id
    .split("_")
    .map((w) => (w ? w[0].toUpperCase() + w.slice(1) : ""))
    .join(" ");
}

function formatItemsFallback(
  raw: string,
  playerName: string,
  requestedItem?: string,
) {
  const prefix = playerName + ": ";
  const body = raw.startsWith(prefix) ? raw.slice(prefix.length) : raw;
  if (!requestedItem) return clean(body, false) || body;
  const targets = foodVariants[requestedItem] ?? [requestedItem];
  const hits: string[] = [];
  for (const part of body.split(",")) {
    const m = /^\s*([a-z0-9_]+)\s+x(\d+)\s*$/i.exec(part);
    if (!m) continue;
    const id = m[1].toLowerCase();
    const count = Number(m[2]);
    if (targets.includes(id) && count > 0)
      hits.push(`${count} ${labelItem(id)}`);
  }
  if (hits.length) return `Inventory mein ${hits.join(" aur ")} hain.`;
  if (requestedItem === "food" || requestedItem === "khana" || requestedItem === "meat") {
    for (const part of body.split(",")) {
      const m = /^\s*([a-z0-9_]+)\s+x(\d+)\s*$/i.exec(part);
      if (
        m &&
        Number(m[2]) > 0 &&
        /cooked_|bread|golden_carrot|apple|baked_potato|melon_slice|pumpkin_pie/i.test(
          m[1],
        )
      ) {
        hits.push(`${Number(m[2])} ${labelItem(m[1])}`);
      }
    }
    return hits.length
      ? `Inventory mein ${hits.slice(0, 4).join(", ")} hain.`
      : "Inventory mein abhi koi khana nahi dikh raha.";
  }
  return `Inventory mein 0 ${labelItem(requestedItem)} hain.`;
}

function resolveTool(
  q: Question,
  decision: Extract<ExternalDecision, { kind: "tool" }>,
  historyText = "",
  ownerId = "",
  linkedPlayer = "",
): {
  live: Query | string;
  selection?: Topic;
  field?: "hearts" | "hunger" | "xp";
  countOnly?: boolean;
  draft?: string;
  requestedItem?: string;
} {
  if (decision.tool === "online") return { live: { kind: "online", name: "" } };
  if (decision.tool === "logs") {
    const filter =
      decision.item && /^(?:errors?|warn|warnings?)$/i.test(decision.item)
        ? "errors"
        : undefined;
    if (q.actor.startsWith("m:"))
      return { live: { kind: "logs", name: q.actor.slice(2), item: filter } };
    if (q.actor === "d:" + ownerId && snow(ownerId))
      return { live: { kind: "logs", name: "", item: filter } };
    return {
      live: "Server console aur logs sirf server owner ya OP hi dekh sakta hai.",
    };
  }
  if (decision.tool === "snapshot" && !decision.target) {
    const self = q.actor.startsWith("m:") ? q.actor.slice(2) : linkedPlayer;
    const serverWide =
      /\b(?:server|sab|sablog|everyone|all|kaun|kon|players?|kahan|kaha)\b/i.test(
        q.prompt,
      ) && !/\b(?:mera|meri|mere|my|me|i)\b/i.test(q.prompt);
    return {
      live: { kind: "snapshot", name: serverWide ? "" : self },
    };
  }

  const self = q.actor.startsWith("m:") ? q.actor.slice(2) : linkedPlayer;
  let target = self;
  if (
    decision.target &&
    decision.target.toLowerCase() !== self.toLowerCase() &&
    !/^(?:me|my|self|mera|meri|mere|player|user)$/i.test(decision.target)
  ) {
    const escaped = decision.target.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const lowerTarget = decision.target.toLowerCase();
    const promptTokens = q.prompt.match(/[a-zA-Z0-9_]{4,16}/g) ?? [];
    const prefixNamed = promptTokens.some(
      (tok) =>
        lowerTarget.startsWith(tok.toLowerCase()) &&
        !/^(?:mera|meri|mere|mein|main|hain|bhai|paas|uske|uska|uski|kaun|game|hand|item|food|khana|what|show|tell|check)$/i.test(
          tok,
        ),
    );
    const firstPerson = /\b(?:i|me|my|mera|meri|mere|maine|mujhe)\b/i.test(
      q.prompt,
    );
    const recentNamed =
      !firstPerson &&
      !!historyText &&
      new RegExp("\\b" + escaped + "\\b", "i").test(historyText);
    if (
      new RegExp("\\b" + escaped + "\\b", "i").test(q.prompt) ||
      prefixNamed ||
      recentNamed
    )
      target = decision.target;
  }
  if (!target) return { live: noPlayer };

  switch (decision.tool) {
    case "hand":
    case "offhand":
    case "armor":
    case "gear":
    case "slot":
    case "enchants":
      return {
        live: { kind: "gear", name: target },
        selection: decision.tool,
        countOnly: decision.countOnly,
      };
    case "stats_hearts":
      return {
        live: { kind: "stats", name: target },
        selection: "hearts",
        field: "hearts",
        draft: decision.draft,
      };
    case "stats_hunger":
      return {
        live: { kind: "stats", name: target },
        selection: "hunger",
        field: "hunger",
        draft: decision.draft,
      };
    case "stats_xp":
      return {
        live: { kind: "stats", name: target },
        selection: "xp",
        field: "xp",
        draft: decision.draft,
      };
    case "items": {
      const broadFood = new Set([
        "food",
        "khana",
        "meat",
        "chicken",
        "beef",
        "steak",
        "pork",
        "porkchop",
        "mutton",
        "rabbit",
        "fish",
        "cod",
        "salmon",
        "potato",
      ]);
      const item =
        decision.item && !broadFood.has(decision.item)
          ? decision.item
          : undefined;
      return {
        live: { kind: "items", name: target, item },
        selection: item ? undefined : "items",
        requestedItem: decision.item,
      };
    }
    case "activity":
      return {
        live: { kind: "activity", name: target },
        selection: "activity",
      };
    case "build":
      return { live: { kind: "build", name: target }, selection: "build" };
    case "block":
      return { live: { kind: "block", name: target }, selection: "block" };
    case "coords":
      return { live: { kind: "coords", name: target } };
    case "chest":
      return { live: { kind: "chest", name: target } };
    case "snapshot":
      return { live: { kind: "snapshot", name: target } };
    case "vision":
      return { live: "Vision requires a fresh player screenshot." };
  }
}

export class Chat {
  private topics = new Topics();
  private visual = new Map<string, { time: number; task?: string; status: string }>();
  private onlineNames = new Map<string, { names: string; expires: number }>();
  pending = 0;
  tail = Promise.resolve();
  constructor(
    private db: Memory,
    private c: Config,
    private paper?: PaperLink,
    private getVision?: (
      player: string,
      questionTime?: number,
      prompt?: string,
    ) => Promise<VisionImage | undefined>,
  ) {}
  accept(data: unknown) {
    const q = parse(data, this.c);
    if (!q || this.pending >= 5 || !this.db.claim(q, Date.now())) return;
    this.pending++;
    this.tail = this.tail
      .then(() => this.respond(q))
      .catch(() => this.db.finish(q, "error"))
      .finally(() => {
        this.pending--;
      });
    return this.tail;
  }
  async respond(q: Question) {
    const db = this.db,
      c = this.c,
      now = Date.now(),
      cmd = command(q, c);
    let text: string | undefined;
    let note: Note | undefined;
    const previous = this.topics.get(q.actor, now);
    const lastNote = this.topics.getNote(q.actor, now);
    let live: Query | string | undefined;
    let follow: Topic | undefined;
    let topic: Topic | undefined;
    let topicNote: string | undefined;
    let selection: Topic | undefined;
    let synthesized = false;
    let handledExternal = false;
    let onlineNames = "";
    for (const [actor, entry] of this.visual)
      if (entry.time + 180000 < now) this.visual.delete(actor);
    const prior = this.visual.get(q.actor);
    const previousTask = prior && prior.time + 90000 > now ? prior.task : undefined;
    let visualTurn = false;
    for (const [actor, row] of this.onlineNames)
      if (row.expires <= now) this.onlineNames.delete(actor);
    if (now - q.time > 90000) return db.finish(q, "stale");
    const linkCmd = /^link(?:\s+(\d{6}))?$/i.exec(q.prompt.trim());
    const unlinkCmd = /^unlink$/i.test(q.prompt.trim());
    const linkedPlayer = q.actor.startsWith("m:")
      ? q.actor.slice(2)
      : db.get<string>("mcLink:" + q.actor, "");
    if (linkCmd) {
      const codeArg = linkCmd[1];
      if (!codeArg) {
        if (q.actor.startsWith("m:")) {
          const code = String(100000 + (crypto.getRandomValues(new Uint32Array(1))[0] % 900000));
          db.set("linkCode:" + code, { player: q.actor.slice(2), expires: now + 300000 });
          text = `Link code: ${code} (5 min valid). Ab Discord pe likho: xyran link ${code}`;
        } else {
          text = linkedPlayer
            ? `Tumhara Discord pehle se ${linkedPlayer} se linked hai. Unlink karne ke liye 'xyran unlink' likho.`
            : "Pehle Minecraft game me 'xyran link' likho, phir jo 6-digit code mile wo yahan 'xyran link <code>' likho.";
        }
      } else if (q.actor.startsWith("d:")) {
        const entry = db.get<{ player: string; expires: number }>("linkCode:" + codeArg, { player: "", expires: 0 });
        if (!entry.player || entry.expires < now) {
          text = "Ye link code galat hai ya expire ho gaya. Game me 'xyran link' se naya code lo.";
        } else {
          db.set("mcLink:" + q.actor, entry.player);
          db.set("linkCode:" + codeArg, { player: "", expires: 0 });
          text = `Linked! Ab Discord pe tumhari identity Minecraft player ${entry.player} se jud gayi hai.`;
        }
      } else {
        text = `Ye code Discord pe likho: xyran link ${codeArg}`;
      }
    } else if (unlinkCmd) {
      if (q.actor.startsWith("d:")) {
        db.set("mcLink:" + q.actor, "");
        text = "Discord aur Minecraft account unlink ho gaya.";
      } else {
        text = "Account unlink karne ke liye Discord pe 'xyran unlink' likho.";
      }
    } else if (cmd === "forget") {
      this.topics.clear(q.actor);
      this.onlineNames.delete(q.actor);
      this.visual.delete(q.actor);
      db.forget(q.actor);
      text = "Your chat history and saved memories were cleared. Discord messages remain.";
    } else if (cmd === "reset confirm") {
      this.topics.clear();
      this.onlineNames.clear();
      this.visual.clear();
      db.forget();
      text = "All chat history and saved memories cleared.";
    } else if (cmd === "enable" || cmd === "disable") {
      this.topics.clear();
      this.onlineNames.clear();
      this.visual.clear();
      db.set("paused", cmd === "disable");
      text = "AI " + cmd + "d.";
    } else if (
      /^(enable|disable|reset|reset confirm|forget)$/i.test(q.prompt)
    ) {
      return db.finish(q, "denied");
    } else if (cmd === "help")
      text =
        "Public chat • Workers AI • " +
        c.DAYS +
        "-day history, up to 8 memories for 90 days per speaker. No secrets. @" +
        c.TRIGGER +
        " forget clears your turns. Try live, status or usage.";
    else if (cmd === "vision status") {
      text = "Vision " + (c.VISION_KEY ? "configured" : "disabled") +
        (prior ? " | Last check " + Math.floor((now-prior.time)/1000) + "s ago: " + prior.status : " | No recent visual check for this speaker");
    } else if (cmd === "status" || cmd === "usage") {
      const u = db.usage(now);
      text =
        "AI " +
        (db.get("paused", false)
          ? "paused"
          : db.get("blocked", 0) > now
            ? "cooling down"
            : "active") +
        " | Paper " +
        (this.paper?.connected() ? "connected" : "offline") +
        (c.VISION_KEY ? " | Vision on" : "") +
        " | Providers: " +
        providerSummary(db, c, now) +
        " | " +
        u.attempts +
        "/" +
        c.DAILY +
        " attempts, " +
        u.reserved +
        " neurons reserved today UTC. Gateway logins " +
        db.get("gateway", { opens: 0 }).opens +
        ". Sent " +
        u.delivered +
        ", failed " +
        u.failed +
        ".";
    } else if (
      !db.get("paused", false) &&
      db.get("discordUntil", 0) <= now + 5000
    ) {
      let draft: string | undefined;
      let countOnly: boolean | undefined;
      let requestedItem: string | undefined;
      let field: "hearts" | "hunger" | "xp" = metric(q.prompt);


      // Resolve a short self recheck before the model can revive an older scene.
      const gearFollow = previous === "hand" || previous === "offhand"
        ? followUp(q, previous) : undefined;
      if (gearFollow) {
        selection = gearFollow;
        live = queryFor(gearFollow, q.actor, linkedPlayer);
      } else if (asksTargetIdentity(q)) {
        handledExternal = true;
        visualTurn = true;
        const player = q.actor.slice(2);
        const job: Query = {kind:"block", name:player};
        const raw = this.paper?.connected?.() ? await this.paper.query(job).catch(() => "") : "";
        text = renderEntity(raw, job);
        let status = text ? "entity identified by Paper" : "no aimed entity";
        if (!text && c.VISION_KEY && this.getVision && availableProviders(db,c,now).length) {
          const frame = await this.getVision(player,q.time,q.prompt).catch(() => undefined);
          if (frame) {
            text = await synthesizeExternal(db,q,c,"",frame);
            status = text ? "image processed" : "image received, provider failed";
          } else status = "no fresh frame";
        }
        this.visual.set(q.actor,{time:Date.now(),status,task:q.prompt});
        text ??= "Target clear nahi hai. Mob ya player par crosshair rakh ke dobara pooch.";
      } else if (isAcknowledgement(q.prompt)) {
        // No live read or stored fact on a standalone social turn, even if a
        // provider incorrectly requests a tool. Retain the prior topic for follow-ups.
        handledExternal = true;
        const decision = await inferExternal(db, q, c);
        const reply = decision?.kind === "reply" ? decision.text : undefined;
        text = acknowledgementReply(reply);
        if (!text) text = acknowledgementReply(await infer(db, q, c, {dialogueOnly:true}));
      } else if (availableProviders(db, c, now).length > 0) {
        live = explicitIntent(q, linkedPlayer);
        if (!live) {
          const canUseVision =
            q.actor.startsWith("m:") && !!this.getVision && !!c.VISION_KEY && c.VISION_ENABLED !== "false";
          let decision: ExternalDecision | undefined =
            canUseVision && asksDirectScreenVision(q)
              ? { kind: "tool", provider: availableProviders(db, c, now)[0]!, tool: "vision", focus: "scene" }
              : await inferExternal(
                  db,
                  q,
                  c,
                  previous,
                  lastNote,
                  canUseVision,
                  this.paper?.connected?.() ?? false,
                  this.onlineNames.get(q.actor)?.names,
                  previousTask,
                  linkedPlayer,
                );
          if (
            canUseVision &&
            ((decision?.kind === "reply" &&
              /(?:screen nahi|nahi dikh|dekh nahi|screenshot nahi|cannot see|can't see|unable to see)/i.test(decision.text) &&
              /(?:screen|samne|saamne|dekh|dikh|kya hai|konsa|farm|build)/i.test(q.prompt)) ||
             (!decision &&
              availableProviders(db, c, now).length > 0 &&
              /^(?:yeh?|woh?|voh?) kya(?: hai| h)?$/i.test(normalizeIntentText(q.prompt).replace(/[?!.,]+$/g, "").trim())))
          ) {
            decision = { kind: "tool", provider: decision?.provider ?? availableProviders(db, c, now)[0]!, tool: "vision", focus: "scene" };
          }
          if (decision?.kind === "clarify") {
            handledExternal = true;
            text = await infer(db, q, c, { dialogueOnly: true });
          } else if (decision?.kind === "reply") {
            text = decision.text;
            note = decision.note;
            handledExternal = true;
          } else if (decision?.kind === "tool") {
            handledExternal = true;
            const own = !decision.target || decision.target.toLowerCase() === q.actor.slice(2) ||
              /^(me|my|self)$/i.test(decision.target);
            const inspect = decision.focus === "inspect" || decision.tool === "build";
            const explicitBlock = /\bblocks?\b|ब्लॉक|repeater|comparator|delay|ticks?/i.test(q.prompt);
            // An unqualified pointing/scene question needs scene evidence even if the
            // model picked "exact". Explicit block/redstone queries retain their fast path.
            const pointing = canUseVision && own && decision.tool !== "chest" && !explicitBlock &&
              (decision.tool === "block" ||
               /^(?:yeh? kya hai|woh? kya hai|what(?: is|['’]s) (?:this|that))$/i.test(normalizeIntentText(q.prompt)));
            const scene = pointing || decision.tool === "vision" || (q.actor.startsWith("m:") && own &&
              (canUseVision || decision.focus === "inspect" || decision.focus === "scene") &&
              ((decision.tool === "block" && decision.focus !== "exact") ||
               decision.tool === "build" || (decision.tool === "snapshot" && inspect)));
            if (scene) {
              visualTurn = true;
              const player = q.actor.slice(2);
              const frame = canUseVision && own && this.getVision
                ? await this.getVision(player, q.time, q.prompt).catch(() => undefined) : undefined;
              let status = "no fresh frame";
              if (!canUseVision || !own) {
                status = "capture unavailable";
                text = "Live screen ke liye Minecraft client aur Vision connection chahiye.";
              } else if (!frame) {
                text = "Is message ka fresh screenshot nahi mila. Client mein Xyran Sharing ka upload log check kar.";
              } else {
                const hints: string[] = [];
                if (this.paper?.connected?.()) {
                  // PaperLink permits one pending request. Never fetch an inventory or coordinates here.
                  for (const kind of (inspect ? ["block", "build"] : ["block"]) as ("block" | "build")[]) {
                    const raw = await this.paper.query({kind, name:player}).catch(() => "");
                    if (kind === "block" && (/: Entity: .+\[named: /i.test(raw) || / \| Sign: "/i.test(raw))) {
                      hints.push("Verified label: " + raw);
                    } else if (inspect) {
                      if (kind === "block" && /: (Target|Entity): /i.test(raw)) hints.push("Pointer only: " + raw);
                      if (kind === "build" && /^[a-z0-9_]+: 11x11x11 sample:/i.test(raw))
                        hints.push("Partial local material sample: " + raw);
                    }
                  }
                }
                text = await synthesizeExternal(db, q, c, hints.join("\n"), frame, previousTask);
                status = text ? "image processed" : "image received, provider failed";
                if (!text) text = "Screenshot mil gaya, par vision model image process nahi kar paaya. Thodi der baad retry kar.";
              }
              this.visual.set(q.actor, { time: Date.now(), status, task: q.prompt });
            } else {
              const recentText = (this.onlineNames.get(q.actor)?.names ?? "") + "\n" + db
                .context(now, c, q.actor, true)
                .map((m) => m.content)
                .join("\n");
              const resolved = resolveTool(q, decision, recentText, c.OWNER_ID, linkedPlayer);

              live = resolved.live;
              selection = resolved.selection === "gear" && typeof resolved.live === "object" && isSelf(q, resolved.live, linkedPlayer)
                ? gearTopic(q.prompt) : resolved.selection;
              if (resolved.field) field = resolved.field;
              countOnly = resolved.countOnly;
              draft = resolved.draft;
              requestedItem = resolved.requestedItem;
            }
          }
        }
      }

      if (!handledExternal && !live) {
        live = liveIntent(q, linkedPlayer);
        // With the visual router offline, an ambiguous view is not a block ID.
        if (c.VISION_KEY && q.actor.startsWith("m:") &&
            typeof live === "object" && live.kind === "block" &&
            !/\bblocks?\b|ब्लॉक/i.test(q.prompt)) {
          visualTurn = true;
          live = "Vision model available nahi hai. Abhi scene verify nahi kar sakta.";
          this.visual.set(q.actor, {time: Date.now(), status:"visual router unavailable"});
        }
        follow = !live ? followUp(q, previous) : undefined;
        if (follow) {
          live = queryFor(follow, q.actor, linkedPlayer);
          selection = follow;
          if (follow === "xp" || follow === "hunger" || follow === "hearts")
            field = follow;
        }
        if (!live && previous && /^\s*\d+(?:\.\d+)?[?!.\s]*$/.test(q.prompt)) {
          live =
            previous === "hand" || previous === "offhand"
              ? "Item ka count bol raha hai ya hotbar slot?"
              : "Ye number kis cheez ka hai?";
        }
        if (!live) {
          text = await infer(db, q, c, { previous }, (value) => { note = value; });
          const requested = text?.startsWith("LIVE CHECK ") ? modelCheck(q, text.slice(5)) : undefined;
          if (requested) {
            selection = requested.field;
            if (
              selection === "hearts" ||
              selection === "hunger" ||
              selection === "xp"
            )
              field = selection;
            draft = requested.draft;
            live = queryFor(selection, q.actor, linkedPlayer);
            if (requested.item) live.item = requested.item;
          } else if (text && /\bFACT\b|^(?:LIVE )?CHECK /i.test(text)) {
            text = await infer(db, q, c, { dialogueOnly: true });
            if (text && /^(?:LIVE )?CHECK\b|\bFACT\b/i.test(text)) text = undefined;
          }
        }
      }
      if (typeof live === "string") text = live;
      else if (live) {
        const self = isSelf(q, live, linkedPlayer);
        const natural =
          handledExternal && live.kind === "stats"
            ? !!draft || selection === "hearts" || selection === "hunger" || selection === "xp"
            : conversationalStat(q, live);
        // Compose from the question only. Sample *after* the model call so
        // permission changes during inference take precedence over the draft.
        if (
          !handledExternal &&
          natural &&
          self &&
          !draft &&
          this.paper &&
          this.paper.connected?.() !== false
        )
          draft = await infer(db, q, c, { field, previous });
        const reply = this.paper?.queryWithData
          ? await this.paper.queryWithData(live)
          : { text: (await this.paper?.query(live)) ?? unavailable };
        const raw = reply.text;
        if (live.kind === "online" && /^Online \(\d+\):/i.test(raw))
          onlineNames = raw.split(":").slice(1).join("").split(",")
            .map(name => name.trim()).filter(name => /^[a-z0-9_]{1,16}$/i.test(name))
            .slice(0, 20).join(", ");
        const fact =
          live.kind === "stats"
            ? readStats(raw, live, field, reply.data)
            : undefined;
        text = natural && fact ? renderStat(q, live, field, fact, draft) : raw;
        const shouldSynthesize =
          handledExternal &&
          !raw.startsWith("Abhi Minecraft server") &&
          !raw.startsWith("Abhi server pe koi online") &&
          !raw.startsWith("Server busy hai") &&
          !raw.startsWith("Server console aur logs") &&
          !raw.includes("abhi offline hai") &&
          [
            "snapshot",
            "chest",
            "build",
            "items",
            "activity",
            "online",
            "logs",
            "coords",
            ...(self ? [] : ["gear"]),
          ].includes(live.kind);
        if (shouldSynthesize) {
          const synth = await synthesizeExternal(db, q, c, raw);
          // Never publish a raw player record when the summarizer fails or echoes it.
          if (live.kind === "snapshot" && (!synth || synth === raw ||
              /nearby\s*[(:]|lookingAt:|hits dealt|\(this speaker\)|\binv:/i.test(synth))) {
            text = "Overview clear nahi mila. Kis player ki kaunsi detail chahiye?";
          } else if (synth) {
            text = synth;
            synthesized = true;
          }
        }
        if (
          live.kind === "snapshot" &&
          !synthesized &&
          /nearby\s*[(:]|lookingAt:|hits dealt|\binv:/i.test(text ?? "")
        ) {
          text = "Overview clear nahi mila. Kis player ki kaunsi detail chahiye?";
        }
        if (
          live.kind === "items" &&
          !synthesized &&
          !raw.startsWith("Player offline hai") &&
          !raw.startsWith("Abhi Minecraft server") &&
          !raw.includes("abhi offline hai")
        ) {
          text = formatItemsFallback(raw, live.name, requestedItem);
        }
        if (
          !self &&
          live.kind === "gear" &&
          !synthesized &&
          !raw.startsWith("Player offline hai") &&
          !raw.startsWith("Abhi Minecraft server") &&
          !raw.includes("abhi offline hai") &&
          !raw.includes("sharing off ki hai")
        ) {
          const gearSel = selection ?? gearTopic(q.prompt);
          if (
            (gearSel === "hand" ||
              gearSel === "offhand" ||
              gearSel === "slot" ||
              gearSel === "enchants" ||
              gearSel === "armor") &&
            (reply.data?.kind === "gear" || raw.includes(": Armour:"))
          ) {
            text = renderHand(raw, live, gearSel, reply.data, q.prompt, countOnly, false);
          }
        }
        if (
          self &&
          live.kind !== "online" &&
          live.kind !== "snapshot" &&
          live.kind !== "logs" &&
          !live.item
        ) {
          topic =
            selection ??
            (live.kind === "stats"
              ? field
              : live.kind === "gear"
                ? gearTopic(q.prompt)
                : live.kind);
          if (
            raw.startsWith("Player offline hai ya sharing off hai.") ||
            raw.includes("sharing off ki hai")
          ) {
            const label = {
              stats: "Health",
              gear: "Gear",
              items: "Inventory",
              activity: "Activity",
              build: "Build",
              block: "Block",
              coords: "Coords",
              chest: "Chest",
            }[live.kind];
            text =
              label +
              " sharing off hai. G dabake " +
              label +
              " ON kar de.";
            topicNote = label + " sharing was OFF so no data was returned";
          } else {
            topicNote = "checked " + topic + " via XyranBridge server plugin";
            if (live.kind === "block") {
              const rendered = renderBlock(raw, live, reply.data, true);
              if (
                handledExternal &&
                rendered === "32 blocks ke andar koi block target nahi hai." &&
                q.actor.startsWith("m:") &&
                this.getVision &&
                c.VISION_KEY
              ) {
                const frame = await this.getVision(live.name, q.time, q.prompt).catch(() => undefined);
                if (frame) {
                  const vis = await synthesizeExternal(db, q, c, raw, frame, previousTask);
                  if (vis) {
                    text = vis;
                    visualTurn = true;
                    this.visual.set(q.actor, { time: Date.now(), status: "image processed", task: q.prompt });
                  }
                }
              }
              if (!visualTurn) text = rendered;
            } else if (
              live.kind === "gear" &&
              (topic === "hand" ||
                topic === "offhand" ||
                topic === "slot" ||
                topic === "enchants" ||
                topic === "armor") &&
              (reply.data?.kind === "gear" || raw.includes(": Armour:"))
            ) {
              text = renderHand(raw, live, topic, reply.data, q.prompt, countOnly);
            }
          }
        }
      }
    }
    if (!text) return db.finish(q, "skipped");
    const ok = await post(db, c, q, text).catch(() => false);
    db.finish(
      q,
      ok ? "sent" : "failed",
      ok &&
        !cmd && !live && !synthesized && !visualTurn
        ? text
        : undefined,
      note,
    );
    if (ok && !cmd && !isAcknowledgement(q.prompt)) {
      if (!visualTurn && prior) prior.task = undefined;
      if (onlineNames) this.onlineNames.set(q.actor, { names: onlineNames, expires: now + 90000 });
      else this.onlineNames.delete(q.actor);
      if (topic) this.topics.set(q.actor, topic, Date.now(), topicNote);
      else this.topics.clear(q.actor);
    }
    const usage = db.usage(now);
    if (ok) usage.delivered++;
    else usage.failed++;
    db.set("usage:" + Math.floor(now / 86400000), usage);
  }
}
export function enabled(c: Config) {
  return (
    c.ACTIVE === "true" &&
    !!c.DISCORD_TOKEN &&
    [c.BOT_ID, c.OWNER_ID, c.BRIDGE, c.GUILD, c.CHANNEL].every(snow) &&
    new Set([c.BOT_ID, c.BRIDGE, c.OWNER_ID]).size === 3 &&
    ["ai", "xyran"].includes(c.TRIGGER) &&
    models.includes(c.MODEL) &&
    [c.CONTEXT, c.OUTPUT, c.BUDGET, c.DAILY, c.DAYS].every(
      (v) => Number.isInteger(v) && v > 0,
    ) &&
    c.CONTEXT <= 4096 &&
    c.OUTPUT <= 256 &&
    c.DAYS <= 30 &&
    c.DAILY <= 200 &&
    c.BUDGET < 8000
  );
}
// Pair the Fabric upload with a particular question without sending the chat text twice.
export async function frameKey(prompt: string) {
  const normalized = prompt.trim().replace(/\s+/g, " ");
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(normalized));
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2,"0")).join("");
}

export class VisionStore {
  private requests = new Map<string, { key: string; until: number }>();
  private listeners = new Map<string, () => void>();

  request(player: string, key: string) {
    const id = player.toLowerCase();
    this.requests.set(id, {key, until: Date.now() + 10000});
    this.listeners.get(id)?.();
  }
  requested(player: string, key: string) {
    const slot = this.requests.get(player.toLowerCase());
    return !!slot && slot.key === key && slot.until > Date.now();
  }
  async waitForRequest(player: string, key: string) {
    const id = player.toLowerCase();
    if (!this.requested(id, key)) {
      await new Promise<void>(resolve => {
        this.listeners.get(id)?.();
        const done = () => {
          clearTimeout(timer);
          this.listeners.delete(id);
          resolve();
        };
        const timer = setTimeout(done, 18000);
        this.listeners.set(id, done);
      });
    }
    return this.requested(id, key);
  }
  end(player: string) { this.requests.delete(player.toLowerCase()); }

  private entries = new Map<
    string,
    VisionImage & { receivedAt: number; expires: number; probe?: string }
  >();

  private prune(now: number) {
    for (const [k, v] of this.entries)
      if (v.expires <= now) this.entries.delete(k);
  }

  put(player: string, base64: string, now = Date.now(), state?: string, probe?: string) {
    this.prune(now);
    this.entries.set(player.toLowerCase(), {
      state,
      mime: "image/jpeg",
      base64,
      receivedAt: now,
      expires: now + 30000,
      probe,
    });
  }

  take(
    player: string,
    minReceivedAt = 0,
    now = Date.now(),
    expectedProbe?: string,
  ): VisionImage | undefined {
    this.prune(now);
    const key = player.toLowerCase();
    const hit = this.entries.get(key);
    if (!hit) return undefined;
    if (expectedProbe && hit.probe && hit.probe !== expectedProbe) {
      return undefined;
    }
    if (hit.receivedAt < minReceivedAt || (minReceivedAt && hit.receivedAt > minReceivedAt + 35000 && !this.requests.has(key))) {
      this.entries.delete(key);
      return undefined;
    }
    this.entries.delete(key);
    return { mime: hit.mime, base64: hit.base64, state: hit.state };
  }
}

export class Xyran extends DurableObject<Config> {
  db = new Memory(this.ctx.storage.sql);
  paper = new PaperLink();
  private usedGrants = new Map<string, number>();
  private visions = new VisionStore();
  chat = new Chat(this.db, this.env, this.paper, async (player, questionTime, prompt) => {
    if (!this.env.VISION_KEY || this.env.VISION_ENABLED === "false") return undefined;
    const minReceivedAt = questionTime ? questionTime - 5000 : 0;
    const expectedProbe = prompt ? await frameKey(prompt) : undefined;
    const first = this.visions.take(player, minReceivedAt, Date.now(), expectedProbe);
    if (first) return first;
    if (expectedProbe) this.visions.request(player, expectedProbe);
    try {
      for (let i = 0; i < 95; i++) {
        await sleep(100);
        const hit = this.visions.take(player, minReceivedAt, Date.now(), expectedProbe);
        if (hit) return hit;
      }
      return undefined;
    } finally {
      this.visions.end(player);
    }
  });
  async fetch(request: Request) {
    if (!enabled(this.env)) return new Response(null, { status: 404 });
    const path = new URL(request.url).pathname;
    if (path === "/community/v1/status" || path === "/community/v1/verify") {
      const key = path.endsWith("/status") ? this.env.MONITOR_KEY : this.env.PAPER_KEY;
      if (request.method !== "GET" || !await authorizedBearer(request,key)) return new Response(null,{status:404});
      if (path.endsWith("/verify")) {
        if (!this.gateway.ready && !this.gateway.state.fatal) this.ctx.waitUntil(this.health());
        return Response.json({install_id:editionInstallId(this.env),version:"0.1.0",protocol:1,
          bridge:this.paper.connected(),discord:this.gateway.ready,discord_fatal:this.gateway.state.fatal ?? null,checked_at:Date.now()}, {headers:{"Cache-Control":"no-store"}});
      }
      return Response.json({install_id:editionInstallId(this.env),version:"0.1.0",protocol:1,
        bridge:this.paper.connected(),discord:this.gateway.ready,checked_at:Date.now()}, {headers:{"Cache-Control":"no-store"}});
    }
    if (path === "/client/v1/vision") {
      if (this.env.VISION_ENABLED === "false") return new Response(null, { status: 404 });
      const player = await visionPlayer(request,this.env.VISION_KEY);
      if (request.method !== "POST" || !player) return new Response(null,{status:404});
      if (Number(request.headers.get("content-length") ?? Infinity) > 240000) return new Response(null,{status:413});
      const raw = await request.text();
      if (raw.length > 240_000) return new Response(null, { status: 413 });
      try {
        const body = JSON.parse(raw) as { player?: unknown; image?: unknown; state?: unknown; probe?: unknown };
        if (
          body.player !== player || typeof body.probe !== "string" || typeof body.player !== "string" ||
          !/^[a-zA-Z0-9_]{1,16}$/.test(body.player)
        ) return new Response(null, {status: 400});
        if (body.probe !== undefined) {
          if (typeof body.probe !== "string" || !/^[a-f0-9]{64}$/.test(body.probe))
            return new Response(null, {status: 400});
          if (!body.image) {
            const wanted = await this.visions.waitForRequest(body.player, body.probe);
            return new Response(null, {status: wanted ? 202 : 204});
          }
          if (!this.visions.requested(body.player, body.probe)) return new Response(null, {status: 409});
        }
        if (
          typeof body.image !== "string" ||
          !/^[A-Za-z0-9+/=]{100,220000}$/.test(body.image)
        )
          return new Response(null, { status: 400 });
        const state = typeof body.state === "string" &&
          /^[a-z0-9_:=, .[\]{}-]{1,384}$/i.test(body.state) ? body.state : undefined;
        const grant = request.headers.get("Authorization")!;
        const grantKey = "usedGrant:" + await frameKey(grant);
        const nowMs = Date.now();
        for (const [k,expiry] of this.usedGrants) if (expiry < nowMs) this.usedGrants.delete(k);
        const persistedExpiry = this.db.get<number>(grantKey, 0);
        if (persistedExpiry > nowMs || this.usedGrants.has(grant) || this.usedGrants.size >= 1024) {
          return new Response(null,{status:409});
        }
        const grantExpiry = nowMs + 125_000;
        this.usedGrants.set(grant, grantExpiry);
        this.db.set(grantKey, grantExpiry);
        this.visions.end(body.player);
        this.visions.put(body.player, body.image, nowMs, state, body.probe);
        return new Response(null, { status: 204 });
      } catch {
        return new Response(null, { status: 400 });
      }
    }
    if (!(await authorized(request, this.env.PAPER_KEY)))
      return new Response(null, { status: 404 });
    const pair = new WebSocketPair();
    this.paper.attach(pair[1]);
    return new Response(null, { status: 101, webSocket: pair[0] });
  }
  gateway = new Gateway(
    this.db,
    this.env.DISCORD_TOKEN ?? "",
    this.env.BOT_ID,
    (data) => {
      const task = this.chat.accept(data);
      if (task) this.ctx.waitUntil(task);
    },
  );
  async health() {
    if (!enabled(this.env)) return;
    if (this.db.get("generation", "") !== this.env.GENERATION) {
      delete this.gateway.state.fatal;
      delete this.gateway.state.session;
      this.gateway.state.retry = 0;
      this.gateway.save();
      this.db.set("generation", this.env.GENERATION);
    }
    const now = Date.now();
    if (this.db.get("cleaned", 0) < now - 3600000) {
      this.db.cleanup(now, this.env);
      this.db.set("cleaned", now);
    }
    await this.gateway.check();
    if (this.gateway.state.fatal)
      console.error("Gateway stopped", this.gateway.state.fatal);
  }
}
export default {
  async fetch(request: Request, env: Config) {
    if (!enabled(env)) return new Response(null, { status: 404 });
    const path = new URL(request.url).pathname;
    const ok =
      path === "/client/v1/vision"
        ? request.method === "POST" &&
          env.VISION_ENABLED !== "false" &&
          !!(await visionPlayer(request,env.VISION_KEY))
        : path === "/community/v1/status" || path === "/community/v1/verify"
        ? request.method === "GET" && await authorizedBearer(request,path.endsWith("/status") ? env.MONITOR_KEY : env.PAPER_KEY)
        : await authorized(request, env.PAPER_KEY);
    if (!ok) return new Response(null, { status: 404 });
    return env.SMP.getByName(editionInstallId(env)).fetch(request);
  },
  async scheduled(_: ScheduledController, env: Config) {
    if (enabled(env)) await env.SMP.getByName(editionInstallId(env)).health();
  },
};
