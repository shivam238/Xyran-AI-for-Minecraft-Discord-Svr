import { clean, type Question } from "./chat";

export type Query = {
  kind:
    | "online"
    | "stats"
    | "activity"
    | "gear"
    | "items"
    | "build"
    | "block"
    | "coords"
    | "chest"
    | "snapshot"
    | "logs";
  name: string;
  item?: string;
};
export type BridgeItem = {
  item: string;
  count: number;
  enchants: string[];
};
export type BridgeStatsData = {
  kind: "stats";
  name: string;
  hearts: number;
  absorption: number;
  hunger: number;
  xpLevel: number;
  xpProgress: number;
};
export type BridgeGearData = {
  kind: "gear";
  name: string;
  slot: number;
  hand: BridgeItem;
  offhand: BridgeItem;
  armor: string[];
};
export type BridgeBlockData = {
  kind: "block";
  name: string;
  block: string;
};
export type BridgeData = BridgeStatsData | BridgeGearData | BridgeBlockData;
export type BridgeReply = {
  text: string;
  data?: BridgeData;
};
export const privateHint =
  "Private info hai bhai. Game mein /xyran coords, /xyran chest ya /xyran block use kar.";
export const chestHint =
  "Chest dekhna private hai bhai. Game mein /xyran chest chala aur 15 sec mein chest khol.";
export const visionHint =
  "Main teri screen ya saamne wala block nahi dekh sakta. Saamne ka block check karne ke liye game mein /xyran block chala.";
export const noPlayer =
  "Discord se game name confirm nahi hota. Naam ke saath pooch, jaise stats Steve ya items Steve diamond.";
export const unavailable =
  "Abhi Minecraft server (Paper) se connection nahi aa raha — server off ya restart ho raha hoga.";
const examples =
  "Live checks: online, stats Steve, activity Steve, gear Steve, items Steve diamond, build Steve. Sharing ke liye game mein /xyran share.";
const itemWords =
  /\b(diamonds?|emeralds?|netherite|iron|gold|totems?|elytra|rockets?|arrows?|apples?|obsidian|cobblestone|ender pearls?)\b/i;

const hindiMap: [RegExp, string][] = [
  [/ऑफ[ -]?हैंड|दूसरे\s+हाथ|दूसरा\s+हाथ|बायां\s+हाथ/g, " offhand "],
  [/हाथों|हाथ/g, " haath "],
  [/मेरे|मेरा|मेरी|मैं|मैंने|मुझे/g, " mere "],
  [/क्या/g, " kya "],
  [/में|मे/g, " mein "],
  [/हैं|है/g, " hai "],
  [/पकड़ा|पकडा|पकड़े|पकड़/g, " pakda "],
  [/रखा|रखी/g, " rakha "],
  [/चीज़|चीज/g, " cheez "],
  [/कौनसी|कौन\s+सी|कौनसा|कौन\s+सा/g, " konsi "],
  [/अभी/g, " abhi "],
  [/अब/g, " ab "],
  [/कितने|कितना|कितनी/g, " kitne "],
  [/हार्ट्स|हार्ट|दिल/g, " hearts "],
  [/हेल्थ|तबीयत/g, " health "],
  [/भूख|हंगर/g, " hunger "],
  [/एक्सपी/g, " xp "],
  [/लेवल/g, " level "],
  [/कवच|आर्मर/g, " armor "],
  [/गियर/g, " gear "],
  [/इन्वेंटरी/g, " inventory "],
  [/बताओ|बता/g, " bata "],
  [/देख/g, " dekh "],
  [/बचे|बचा/g, " bache "],
  [/ऑनलाइन/g, " online "],
  [/पास/g, " paas "],
  [/हॉटबार\s*स्लॉट|स्लॉट/g, " slot "],
  [/एनचैंटमेंट्स|एनचैंटमेंट|एनचैंट/g, " enchant "],
];

export function normalizeIntentText(prompt: string) {
  let text = prompt.normalize("NFKC");
  for (const [pattern, replacement] of hindiMap)
    text = text.replace(pattern, replacement);
  text = text
    .replace(
      /\b(?:left|dusre|doosre|dusra|doosra|second|other|ulta)\s+(?:ha+th?|hand)\b/gi,
      "offhand",
    )
    .replace(/\b(?:right|seedha)\s+(?:ha+th?|hand)\b/gi, "haath");
  return text
    .trim()
    // Common spelling slips, only in questions about a player's count.
    .replace(
      /\b(?:heats|harts|herats|haerts|hearths|healt[h]?s|helth)\b/gi,
      (word) =>
        /\b(?:kitn[aei]|how many|my|mer[aei]|bache|left|hp)\b/i.test(text)
          ? "hearts"
          : word,
    )
    .replace(/[?!.,।]+$/u, "")
    .trim()
    .replace(/\s+/g, " ");
}

// Strict command-syntax lookup used when a powerful primary AI handles all
// natural language, preventing regex collisions with conversational chat.
export function explicitIntent(q: Question, linkedName = ""): Query | string | undefined {
  const text = q.prompt.trim().replace(/[?!.,]+$/, "").trim();
  const self = q.actor.startsWith("m:") ? q.actor.slice(2) : linkedName;
  if (/^(?:live|live help|bridge help)$/i.test(text)) return examples;
  if (/^online$/i.test(text)) return { kind: "online", name: "" };
  if (/^map$/i.test(text) || /^block\s+\d+(?:\s+\d+){1,2}$/i.test(text))
    return privateHint;
  const explicit =
    /^(stats|health|hearts?|activity|gear|armou?r|inventory|items|build|block|coords?|coordinates|chest)(?: +([a-z0-9_]{1,16}))?(?: +([a-z0-9_]{1,48}))?$/i.exec(
      text,
    );
  if (!explicit || (explicit[3] && !/^items$/i.test(explicit[1]))) return;
  const name =
    !explicit[2] || /^(?:me|my|mera|meri|mere)$/i.test(explicit[2])
      ? self
      : explicit[2];
  if (!name) return noPlayer;
  const kind = explicit[1].toLowerCase();
  if (/^(?:stats|health|hearts?)$/.test(kind)) return { kind: "stats", name };
  if (/^(?:gear|armou?r)$/.test(kind)) return { kind: "gear", name };
  if (/^coords?|coordinates$/.test(kind)) return { kind: "coords", name };
  if (kind === "activity" || kind === "build" || kind === "block" || kind === "chest")
    return { kind, name };
  return { kind: "items", name, item: explicit[3]?.toLowerCase() };
}

export function liveIntent(q: Question, linkedName = ""): Query | string | undefined {
  const text = normalizeIntentText(q.prompt);
  const self = q.actor.startsWith("m:") ? q.actor.slice(2) : linkedName;
  // A follow-up in public chat must never inherit another player's identity.
  const short = text.replace(/^(?:bhai|bro|dekh|batao?|bta|sun|suno|oye|arey) /i, "");
  if (
    /^(?:(?:ab|abhi|aur|mere|mera|meri|my|in|what(?: is|'s)|kya|the|main|dekh|batao?|bta) )*(?:ha+th?|hands?|off[ -]?hand)(?: (?:me|mein|mai|m|kya|hai|h|batao?|bta|abhi|item|cheez|kaunsa|konsa|kaunsi|konsi|kitn[aei]|bhai))*$/i.test(
      short,
    ) ||
    /\b(?:what (?:item )?(?:am i|do i have in my) holding|what am i wielding|(?:mai|main|maine) kya (?:pakad\w*|pakda|liya|uthaya)|kya (?:pakda|pakad rakha) hai (?:maine|main|mai)|(?:mere|mera|meri) (?:ha+th?|off[ -]?hand) (?:me|mein|mai) (?:konsi|kaunsi|kya) cheez|(?:kaunsa|konsa|which) (?:hotbar )?slot|(?:ispe|hand|offhand|sword|pickaxe|axe|item) (?:pe|par|me|mein)? ?(?:kya )?enchant(?:s|ments?)?)\b/i.test(
      short,
    )
  )
    return self ? { kind: "gear", name: self } : noPlayer;
  if (
    /^(?:(?:i mean|matlab|mera matlab|kitn[aei]|can you see|can you check) )?(?:hearts?|health|hp)(?: (?:batao?|check kar|kitn[aei]))?(?: hai| hain| h)?$/i.test(
      short,
    ) ||
    /^(?:kya )?(?:tum |tu )?(?:hearts?|health|hp) dekh (?:sakte|skte|sakta|skta) (?:ho|hai)$/i.test(
      short,
    )
  )
    return self ? { kind: "stats", name: self } : noPlayer;
  if (
    /^(?:(?:kya )?(?:tum |tu )?dekh (?:sakte|skte|sakta|skta) (?:ho|hai)|can you see(?: me| my game)?)$/i.test(
      short,
    )
  )
    return "Screen nahi dekh sakta. Paper se shared stats check kar sakta hoon. Private health ke liye game mein /xyran stats.";
  if (/^(?:live|live help|bridge help)$/i.test(text)) return examples;
  if (
    /^(?:online|players|who(?:'s| is) (?:online|playing|on(?: the server)?)|(?:server (?:pe|par|me|mein|m) )?(?:kaun|kon)(?: (?:kaun|kon|players?|log))?(?: online| khel rah[ae]?)?(?: hai| hain| h)?|(?:server (?:pe|par|me|mein|m) )?kitne (?:log|players|online)(?: hai| hain| h)?|(?:kaun|kon) (?:kaun|kon) (?:online )?(?:hai|hain|h|khel raha hai)|(?:server )?(?:mein|me|pe|par) kitne (?:log|players)(?: hai| hain| h)?)$/i.test(
      short,
    )
  )
    return { kind: "online", name: "" };
  if (
    /\bchest\b/i.test(text) &&
    !/\b(?:kaise|kese|how|craft|banaye|banau|banaun|recipe)\b/i.test(text) &&
    /\b(?:kya|rakha|items?|saman|saamaan|ander|andar|dekh|check|open|khol|is|iss|mere|mera|this|in)\b/i.test(
      text,
    )
  )
    return self ? { kind: "chest", name: self } : noPlayer;
  const blockShort = short
    .replace(
      /\b(?:(?:mere|meri)\s+)?(?:(?:theek|bilkul)\s+)?(?:aage|age|saamne|samne)\b|\b(?:right\s+)?in\s+front(?:\s+of\s+me)?\b/gi,
      "",
    )
    .replace(/\s+/g, " ")
    .trim();
  if (
    /^(?:(?:mere|mera|meri) )?(?:aage|age|saamne|samne|in front(?: of me)?)(?: me| mein| mai)? kya hai(?: ye| yeh)?$/i.test(
      short,
    ) ||
    /^(?:ye|yeh|this|that)(?: block| cheez| item)? kya (?:hai|cheez hai|block hai)(?: ye| yeh)?$/i.test(
      blockShort,
    ) ||
    /^(?:what(?:'s| is) (?:this|that|in front of me)|what am i looking at|(?:ye |yeh )?(?:konsa|kaunsa|which) block(?: hai| is this)?)$/i.test(
      blockShort,
    )
  )
    return self ? { kind: "block", name: self } : noPlayer;
  if (/^map(?:\s|$)/i.test(text) || /^block\s+\d+(?:\s+\d+){1,2}$/i.test(text))
    return privateHint;
  const explicit =
    /^(stats|health|hearts?|activity|gear|armou?r|inventory|items|build|block|coords?|coordinates|chest)(?: +([a-z0-9_]{1,16}))?(?: +([a-z0-9_]{1,48}))?$/i.exec(
      text,
    );
  const who = (name?: string) =>
    !name || /^(?:me|my|mera|meri|mere)$/i.test(name) ? self : name;
  const subject =
    /^([a-z0-9_]{1,16})\s+(?:ke|ki|ka|kya|abhi|kitne|pe|par|kahan|kaha|kidhar)\b/i.exec(
      text,
    );
  // Ordinary advice must not be mistaken for a live player lookup.
  if (
    /^(?:diamond|iron|gold|emerald|netherite|redstone|minecraft|base|build|chest|farm|block|xp|health|armor|armour)\b/i.test(
      text,
    ) &&
    /\b(?:kahan|kaha|kidhar|kaise|kese|milta|milegi|milega|banau|banaun)\b/i.test(
      text,
    )
  )
    return;
  if (
    /\b(?:how (?:do|can|to)|kaise|kese)\b/i.test(text) &&
    /\b(?:heal|regenerate|recover|increase|badha\w*|fill|bhar\w*)\b/i.test(text)
  )
    return;
  const english =
    /^(?:what is|what's|where is|how is|how many (?:hearts|diamonds) does) ([a-z0-9_]{1,16})(?:'s)?\b/i.exec(
      text,
    );
  const mine =
    /\b(?:mera|mere|meri|my|mai|mein kitne|mujhe|main|do i have|am i)\b/i.test(
      text,
    );
  const target = mine ? self : (subject?.[1] ?? english?.[1]);
  const liveSubject = mine || !!target;
  if (
    liveSubject &&
    /\b(?:location|coords?|coordinates|position|kidhar hai|kahan hai|kaha hai|where is)\b/i.test(
      text,
    )
  )
    return target ? { kind: "coords", name: target } : noPlayer;
  if (
    liveSubject &&
    /\b(?:hearts?|health|hp|xp|hunger|bhookh|bhukh|level kitna)\b/i.test(text)
  )
    return target ? { kind: "stats", name: target } : noPlayer;
  if (
    liveSubject &&
    /\b(?:kya kar (?:raha|rha|rahi|rhi|ra|rhe)|doing|activity)\b/i.test(text)
  )
    return target ? { kind: "activity", name: target } : noPlayer;
  if (
    liveSubject &&
    /\b(?:armou?r|gear|ha+th?|off[ -]?hand|hand|pehna|wearing|holding|pakda|pakad\w*|wielding|slot|enchant\w*)\b/i.test(
      text,
    )
  )
    return target ? { kind: "gear", name: target } : noPlayer;
  if (
    liveSubject &&
    /\b(?:base|build|ghar|castle|surroundings|nearby|aas ?paas)\b/i.test(text) &&
    /\b(?:kaisa|kesa|dikhta|rate|dekh|analyse|analyze|review|how is|dekha|dekhi|kya hai)\b/i.test(
      text,
    )
  )
    return target ? { kind: "build", name: target } : noPlayer;
  if (liveSubject && /\b(?:inventory|inv|paas|pas|items?|have)\b/i.test(text)) {
    const item = itemWords
      .exec(text)?.[1]
      ?.toLowerCase()
      .replace(" ", "_")
      .replace(/s$/, "");
    if (item || /\b(?:inv|inventory|items?|kya hai)\b/i.test(text))
      return target ? { kind: "items", name: target, item } : noPlayer;
  }
  if (
    /\b(?:online players|players online|server online|server mein kitne log)\b/i.test(
      text,
    )
  )
    return { kind: "online", name: "" };
  if (!explicit || (explicit[3] && !/^items$/i.test(explicit[1]))) return;
  const name = who(explicit[2]);
  if (!name) return noPlayer;
  const kind = explicit[1].toLowerCase();
  if (/^(?:stats|health|hearts?)$/.test(kind)) return { kind: "stats", name };
  if (/^(?:gear|armou?r)$/.test(kind)) return { kind: "gear", name };
  if (/^coords?|coordinates$/.test(kind)) return { kind: "coords", name };
  if (kind === "activity" || kind === "build" || kind === "block" || kind === "chest")
    return { kind, name };
  return { kind: "items", name, item: explicit[3]?.toLowerCase() };
}

function validItem(v: unknown): v is BridgeItem {
  if (!v || typeof v !== "object") return false;
  const o = v as Record<string, unknown>;
  return (
    typeof o.item === "string" &&
    /^[a-z0-9_]{1,48}$/.test(o.item) &&
    typeof o.count === "number" &&
    Number.isInteger(o.count) &&
    o.count >= 0 &&
    o.count <= 6400 &&
    Array.isArray(o.enchants) &&
    o.enchants.length <= 6 &&
    o.enchants.every(
      (e) => typeof e === "string" && /^[a-z0-9_ ]{1,40}$/.test(e),
    )
  );
}
function validateBridgeData(v: unknown): BridgeData | undefined {
  if (!v || typeof v !== "object") return undefined;
  const o = v as Record<string, unknown>;
  if (typeof o.name !== "string" || !/^[a-zA-Z0-9_]{1,16}$/.test(o.name))
    return undefined;
  if (
    o.kind === "stats" &&
    typeof o.hearts === "number" &&
    Number.isFinite(o.hearts) &&
    typeof o.absorption === "number" &&
    Number.isFinite(o.absorption) &&
    typeof o.hunger === "number" &&
    Number.isInteger(o.hunger) &&
    typeof o.xpLevel === "number" &&
    Number.isInteger(o.xpLevel) &&
    typeof o.xpProgress === "number" &&
    Number.isInteger(o.xpProgress)
  ) {
    return {
      kind: "stats",
      name: o.name,
      hearts: o.hearts,
      absorption: o.absorption,
      hunger: o.hunger,
      xpLevel: o.xpLevel,
      xpProgress: o.xpProgress,
    };
  }
  if (
    o.kind === "gear" &&
    typeof o.slot === "number" &&
    Number.isInteger(o.slot) &&
    o.slot >= 1 &&
    o.slot <= 9 &&
    validItem(o.hand) &&
    validItem(o.offhand) &&
    Array.isArray(o.armor) &&
    o.armor.length <= 4 &&
    o.armor.every((a) => typeof a === "string" && /^[a-z0-9_]{1,48}$/.test(a))
  ) {
    return {
      kind: "gear",
      name: o.name,
      slot: o.slot,
      hand: o.hand,
      offhand: o.offhand,
      armor: o.armor,
    };
  }
  if (
    o.kind === "block" &&
    typeof o.block === "string" &&
    (o.block === "" || /^[a-z0-9_]{1,48}$/.test(o.block))
  ) {
    return {
      kind: "block",
      name: o.name,
      block: o.block,
    };
  }
  return undefined;
}

// A single authenticated Paper connection. No prompts, account IDs, chat or
// commands cross this socket. Replies expire and never enter the AI history.
export class PaperLink {
  private socket?: WebSocket;
  private lastSeen = 0;
  connected() {
    return !!this.socket && Date.now() - this.lastSeen <= 65000;
  }
  private pending?: { id: string; finish: (answer: BridgeReply) => void };
  attach(ws: WebSocket) {
    this.close();
    this.socket = ws;
    this.lastSeen = Date.now();
    ws.accept();
    const stop = () => {
      if (this.socket === ws) this.close();
    };
    ws.addEventListener("close", stop);
    ws.addEventListener("error", stop);
    ws.addEventListener("message", (e) => {
      if (this.socket !== ws) return;
      if (typeof e.data !== "string" || e.data.length > 4000) return stop();
      if (e.data === "ping") {
        this.lastSeen = Date.now();
        try {
          ws.send("pong");
        } catch {
          stop();
        }
        return;
      }
      try {
        const r = JSON.parse(e.data);
        if (
          this.pending &&
          r.id === this.pending.id &&
          typeof r.text === "string"
        ) {
          this.lastSeen = Date.now();
          const text = r.text.trim();
          const safe =
            text.length <= 1500 &&
            /^[a-z0-9_ ,.:;()=+%/!-]+$/i.test(text) &&
            !/^[!/]|[a-z0-9-]+\.[a-z]{2,}/i.test(text);
          if (!safe || !clean(text.slice(0, 600), true))
            return this.pending.finish({ text: unavailable });
          this.pending.finish({
            text,
            data: validateBridgeData(r.data),
          });
        }
      } catch {
        stop();
      }
    });
  }
  private close() {
    const old = this.socket;
    this.socket = undefined;
    this.pending?.finish({ text: unavailable });
    try {
      old?.close(1000, "reconnect");
    } catch {
      /* already closed */
    }
  }
  async queryWithData(job: Query): Promise<BridgeReply> {
    const ws = this.socket;
    if (!ws || this.pending || !this.connected()) return { text: unavailable };
    const id = crypto.randomUUID();
    return new Promise<BridgeReply>((resolve) => {
      const timer = setTimeout(() => finish({ text: unavailable }), 3500);
      const finish = (value: BridgeReply) => {
        clearTimeout(timer);
        if (this.pending?.id === id) this.pending = undefined;
        resolve(value);
      };
      this.pending = { id, finish };
      try {
        ws.send(JSON.stringify({ id, ...job }));
      } catch {
        this.close();
      }
    });
  }
  async query(job: Query) {
    return (await this.queryWithData(job)).text;
  }
}

export async function authorizedBearer(request: Request, key?: string) {
  if (!key || !/^[a-f0-9]{64}$/.test(key)) return false;
  const header = request.headers.get("Authorization") ?? "";
  if (!/^Bearer [a-f0-9]{64}$/.test(header)) return false;
  const encoder = new TextEncoder();
  const digest = async (value: string) =>
    new Uint8Array(
      await crypto.subtle.digest("SHA-256", encoder.encode(value)),
    );
  const [actual, expected] = await Promise.all([
    digest(header.slice(7)),
    digest(key),
  ]);
  let diff = 0;
  for (let i = 0; i < actual.length; i++) diff |= actual[i] ^ expected[i];
  return diff === 0;
}

export async function authorized(request: Request, key?: string) {
  if (
    request.method !== "GET" ||
    new URL(request.url).pathname !== "/paper/v1" ||
    request.headers.get("Upgrade")?.toLowerCase() !== "websocket"
  )
    return false;
  return authorizedBearer(request, key);
}
