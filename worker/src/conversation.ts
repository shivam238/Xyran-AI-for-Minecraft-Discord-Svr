import type { Question } from "./chat";
import {
  normalizeIntentText,
  type BridgeData,
  type BridgeItem,
  type Query,
} from "./live";
import { claimsGameAccess } from "./grounding";

export type Metric = "hearts" | "hunger" | "xp";
export type Topic =
  | Metric
  | "hand"
  | "offhand"
  | "slot"
  | "enchants"
  | "armor"
  | "gear"
  | "activity"
  | "build"
  | "block"
  | "coords"
  | "chest"
  | "items";
export function queryFor(topic: Topic, actor: string, linkedName = ""): Query {
  const kind =
    topic === "hand" ||
    topic === "offhand" ||
    topic === "slot" ||
    topic === "enchants" ||
    topic === "armor"
      ? "gear"
      : topic === "xp" || topic === "hunger" || topic === "hearts"
        ? "stats"
        : topic;
  return { kind, name: actor.startsWith("m:") ? actor.slice(2) : linkedName };
}
export function gearTopic(prompt: string): Topic {
  const text = normalizeIntentText(prompt);
  if (/\boff[ -]?hand\b/i.test(text)) return "offhand";
  if (/\b(?:slot|hotbar)\b/i.test(text)) return "slot";
  if (/\benchant\w*\b/i.test(text)) return "enchants";
  if (/\b(?:armou?r|pehna|wearing)\b/i.test(text)) return "armor";
  return /\b(?:ha+t+h?|hands?|holding|pakda|pakad\w*|wielding)\b/i.test(text)
    ? "hand"
    : "gear";
}
function titleCaseItem(id: string) {
  return id
    .split("_")
    .filter(Boolean)
    .map((w) => w[0].toUpperCase() + w.slice(1))
    .join(" ");
}
function pluralizeItem(name: string, count: number) {
  if (count <= 1 || /s$/i.test(name)) return name;
  return name + "s";
}
function formatItemText(item: BridgeItem, countOnly = false) {
  if (!item.item || /^(empty|air|none)$/.test(item.item) || item.count <= 0)
    return "";
  const label = pluralizeItem(titleCaseItem(item.item), item.count);
  const ench = item.enchants.length
    ? " (" + item.enchants.map(titleCaseItem).join(", ") + ")"
    : "";
  if (countOnly) return item.count + " " + label + " hain.";
  return (item.count > 1 ? item.count + " " : "") + label + ench;
}
function parseHandRaw(raw: string, job: Query, off: boolean): BridgeItem | undefined {
  const match =
    /^([a-z0-9_]{1,16}): Armour: ([^.]+)\. Hand: ([a-z0-9_ (),]+)\. Offhand: ([a-z0-9_ (),]+)\.$/i.exec(
      raw,
    );
  if (!match || match[1].toLowerCase() !== job.name.toLowerCase()) return;
  const field = match[off ? 4 : 3].trim();
  if (/^(empty|air|none)$/i.test(field))
    return { item: "empty", count: 0, enchants: [] };
  const m = /^([a-z0-9_]+)(?: x(\d+))?(?: \(([^)]+)\))?$/i.exec(field);
  if (!m) return;
  return {
    item: m[1].toLowerCase(),
    count: m[2] ? Number(m[2]) : 1,
    enchants: m[3] ? m[3].split(",").map((s) => s.trim()) : [],
  };
}
export function renderHand(
  raw: string,
  job: Query,
  topic: "hand" | "offhand" | "slot" | "enchants" | "armor",
  data?: BridgeData,
  prompt = "",
  countOnlyOverride?: boolean,
  mine = true,
) {
  const gear =
    data?.kind === "gear" && data.name.toLowerCase() === job.name.toLowerCase()
      ? data
      : undefined;
  if (topic === "slot") {
    if (!gear)
      return "Hotbar slot verify nahi hua.";
    const held = formatItemText(gear.hand);
    return (
      "Abhi hotbar slot " +
      gear.slot +
      " selected hai" +
      (held ? " (" + held + ")" : " (khaali)") +
      "."
    );
  }
  if (topic === "armor") {
    let armorList: string[] | undefined = gear?.armor;
    if (!armorList) {
      const m = /^([a-z0-9_]{1,16}): Armour: ([^.]+)\./i.exec(raw);
      if (!m || m[1].toLowerCase() !== job.name.toLowerCase())
        return "Armour verify nahi hua.";
      armorList = m[2] === "none" ? [] : m[2].split(",").map((s) => s.trim());
    }
    return armorList.length
      ? (mine ? "Tere armour mein " : job.name + " ke armour mein ") +
          armorList.map(titleCaseItem).join(", ") +
          " hai."
      : (mine ? "Abhi koi armour nahi pehna hai." : job.name + " ne koi armour nahi pehna hai.");
  }
  const off = topic === "offhand" || (topic === "enchants" && /\boff[ -]?hand\b/i.test(normalizeIntentText(prompt)));
  const item = gear ? (off ? gear.offhand : gear.hand) : parseHandRaw(raw, job, off);
  if (!item) return "Held item verify nahi hua.";
  if (topic === "enchants") {
    if (!item.item || /^(empty|air|none)$/.test(item.item) || item.count <= 0)
      return off ? "Abhi offhand khaali hai." : "Abhi tera haath khaali hai.";
    return item.enchants.length
      ? titleCaseItem(item.item) + " pe " + item.enchants.map(titleCaseItem).join(", ") + " hai."
      : titleCaseItem(item.item) + " pe koi enchantment nahi hai.";
  }
  const countOnly =
    countOnlyOverride ?? /^(?:kitn[aei]|how many)\b/i.test(normalizeIntentText(prompt));
  const formatted = formatItemText(item, countOnly);
  if (!formatted)
    return off ? "Abhi offhand khaali hai." : "Abhi tera haath khaali hai.";
  if (countOnly) return formatted;
  const prefix = off
    ? "Offhand mein "
    : mine
      ? "Tere haath mein "
      : job.name + " ke haath mein ";
  return prefix + formatted + (item.count > 1 ? " hain." : " hai.");
}
// Only a complete pointing question from the game can authorize this narrow read.
export function asksTargetIdentity(q: Question) {
  if (!q.actor.startsWith("m:")) return false;
  const rawWords = normalizeIntentText(q.prompt).toLowerCase()
    .replace(/[?!.,]+$/g, "")
    .replace(/^(?:(?:bhai|bro|ab|abhi|batao?|dekh) +)+/, "")
    .replace(/ +(?:batao?|bhai|bro|please)$/, "")
    .trim();
  const hasSamne = /^(?:mere )?sa+mne\b|\b(?:mere )?sa+mne$/.test(rawWords);
  const words = rawWords
    .replace(/^(?:mere )?sa+mne +/, "")
    .replace(/ +(?:mere )?sa+mne$/, "")
    .trim();
  if (/^(?:(?:yeh?|woh?|voh?|यह|ये|वो) (?:kaun|kon|koun|कौन)(?: hai| h)?|(?:who(?: is|['’]s) (?:this|that|in front of me|there)|who am i looking at)(?: player| mob| guy)?)$/u.test(words)) {
    return true;
  }
  return hasSamne && /^(?:kaun|kon|koun|कौन)(?: khad[aei])?(?: hai| h)?$/u.test(words);
}

// Explicit screen/screenshot checks route directly to Vision without an extra LLM router hop.
export function asksDirectScreenVision(q: Question) {
  if (!q.actor.startsWith("m:")) return false;
  const norm = normalizeIntentText(q.prompt).toLowerCase().replace(/[?!.,]+$/g, "").trim();
  if (!norm || norm.length > 140) return false;
  if (/\b(?:kese|kaise|kyu|kyun|why|how|chest|inventory|inv|coords?|coordinates?|tps|mspt|logs?|ping|blocks?)\b/i.test(norm)) {
    return false;
  }
  return /\b(?:screen|screenshot)\b/i.test(norm) && /\b(?:dikh|dek[h]?|see|watch|look|show|bata|kya|paa?\s+rah|raha|rahi|clear)\b/i.test(norm);
}

export function renderEntity(raw: string, job: Query, mine = true) {
  const ent = /^([a-z0-9_]{1,16}): Entity: ([a-z0-9_]+)(?: \[named: ([^\]]+)\])? \((\d+)m\)$/i.exec(raw);
  if (!ent || ent[1].toLowerCase() !== job.name.toLowerCase()) return;
  const label = /[A-Z]/.test(ent[2]) ? ent[2] : titleCaseItem(ent[2]);
  const dist = ent[4];
  if (ent[3]) {
    return (mine ? "Saamne " : job.name + " ke saamne ") + label + " hai jiska naam " + ent[3] + " hai (" + dist + "m door).";
  }
  return (mine ? "Saamne " : job.name + " ke saamne ") + label + " (" + dist + "m door) hai.";
}

export function renderBlock(
  raw: string,
  job: Query,
  data?: BridgeData,
  mine = true,
) {
  let block: string | undefined;
  if (
    data?.kind === "block" &&
    data.name.toLowerCase() === job.name.toLowerCase()
  ) {
    block = data.block;
  } else {
    const entity = renderEntity(raw, job, mine);
    if (entity) return entity;
    const signMatch = /^([a-z0-9_]{1,16}): Target: ([a-z0-9_]+) \| Sign: "([^"]*)"$/i.exec(raw);
    if (signMatch && signMatch[1].toLowerCase() === job.name.toLowerCase()) {
      const prefix = mine ? "Saamne " : job.name + " ke saamne ";
      return prefix + titleCaseItem(signMatch[2]) + ' hai, jis par likha hai: "' + signMatch[3] + '".';
    }
    const m = /^([a-z0-9_]{1,16}): Target: ([a-z0-9_]+)$/i.exec(raw);
    if (m && m[1].toLowerCase() === job.name.toLowerCase()) block = m[2];
    else if (
      /^([a-z0-9_]{1,16}): Koi block (?:\d+) blocks ke andar target nahi hai\.$/i.test(
        raw,
      )
    )
      block = "";
  }
  if (block === undefined)
    return "Saamne wala block verify nahi hua.";
  if (!block) return "32 blocks ke andar koi block target nahi hai.";
  const prefix = mine ? "Saamne " : job.name + " ke saamne ";
  return prefix + titleCaseItem(block) + " hai.";
}
export function metric(prompt: string): Metric {
  if (/\b(xp|level|exp|experience)\b/i.test(prompt)) return "xp";
  if (/\b(hunger|food|bhookh|bhukh|bhook)\b/i.test(prompt)) return "hunger";
  return "hearts";
}

// Remember just the subject of an opt-in self query. Never cache values,
// player profiles or a target named by somebody else.
export class Topics {
  private recent = new Map<
    string,
    { metric: Topic; note?: string; expires: number }
  >();
  get(actor: string, now: number) {
    const entry = this.recent.get(actor);
    if (entry && entry.expires > now) return entry.metric;
    this.recent.delete(actor);
  }
  getNote(actor: string, now: number) {
    const entry = this.recent.get(actor);
    if (entry && entry.expires > now) return entry.note;
    this.recent.delete(actor);
  }
  set(actor: string, topic: Topic, now: number, note?: string) {
    for (const [id, v] of this.recent)
      if (v.expires <= now) this.recent.delete(id);
    this.recent.set(actor, { metric: topic, note, expires: now + 90000 });
  }
  clear(actor?: string) {
    if (actor) this.recent.delete(actor);
    else this.recent.clear();
  }
}

const danger =
  /\b(?:mar(?:u\w*|ne|na|ta|ti|ja\w*|ega|egi)?|bach(?:u\w*|na|ne|a)?|die|dying|safe|risk|danger|survive|zinda)\b/i;
export function followUp(q: Question, previous?: Topic): Topic | undefined {
  if (!previous || !q.actor.startsWith("m:")) return;
  const text = normalizeIntentText(q.prompt).toLowerCase();
  if (
    (previous === "hand" || previous === "offhand" || previous === "gear") &&
    /^(?:aur |and )?(?:off[ -]?hand(?: me| mein| mai)?|doosra haath|dusra haath)$/i.test(
      text,
    )
  )
    return "offhand";
  if (
    (previous === "hand" || previous === "offhand") &&
    /^(?:aur |and )?(?:ispe |uspe )?(?:enchant(?:s|ments?)?)$/i.test(text)
  )
    return "enchants";
  if (
    (previous === "hand" || previous === "offhand" || previous === "slot") &&
    /^(?:kaunsa |konsa |which )?slot$/i.test(text)
  )
    return "slot";
  if (
    /^(?:(?:abhi|aur|toh|to|bhai|bro|and|what about|how about|phir) )*(?:ab|abhi|now|kitn[aei]|how many|dobara|fir se|again|phir se|recheck)(?: (?:bata(?:o|na)?|btao?|dekh|check|kar|karo|please|bhai|toh|to|now|kya|kitn[aei]|bache|hai|hain|h|check kar))*$/.test(
      text,
    )
  )
    return previous;
  if (
    previous === "hearts" &&
    /\b(?:mai|main|mujhe|mera|i|am i|will i|bachunga|marunga|maru|marjaunga|bacha|safe|risk|danger|survive)\b/.test(
      text,
    ) &&
    danger.test(text)
  )
    return "hearts";
}

export function isSelf(q: Question, job: Query, linkedName = "") {
  const selfName = q.actor.startsWith("m:") ? q.actor.slice(2) : linkedName;
  return !!selfName && selfName.toLowerCase() === job.name.toLowerCase();
}

export function conversationalStat(q: Question, job: Query) {
  return (
    job.kind === "stats" &&
    !/^stats(?:\s|$)/i.test(q.prompt) &&
    !/\b(?:full stats|all stats|sab stats)\b/i.test(q.prompt)
  );
}

// Parse only the exact Paper response. An error, denied request or unexpected
// name never becomes a fact or a stored reading.
export function readStats(
  raw: string,
  job: Query,
  field: Metric,
  data?: BridgeData,
) {
  if (data?.kind === "stats" && data.name.toLowerCase() === job.name.toLowerCase()) {
    if (field === "xp")
      return "XP level " + data.xpLevel + " (" + data.xpProgress + "%)";
    if (field === "hunger") return data.hunger + "/20 hunger";
    return (
      data.hearts +
      (data.hearts === 1 ? " heart" : " hearts") +
      (data.absorption ? " + " + data.absorption + " absorption" : "")
    );
  }
  const m =
    /^([a-z0-9_]{1,16}): (\d+\.\d+) hearts \+ (\d+\.\d+) absorption, hunger (\d+)\/20, XP level (\d+) \((\d+)%\)\.$/i.exec(
      raw,
    );
  if (!m || m[1].toLowerCase() !== job.name.toLowerCase()) return;
  const hearts = Number(m[2]),
    extra = Number(m[3]);
  if (field === "xp") return "XP level " + m[5] + " (" + m[6] + "%)";
  if (field === "hunger") return m[4] + "/20 hunger";
  return (
    hearts +
    (hearts === 1 ? " heart" : " hearts") +
    (extra ? " + " + extra + " absorption" : "")
  );
}

export function renderStat(
  q: Question,
  job: Query,
  field: Metric,
  fact: string,
  draft?: string,
) {
  const mine = isSelf(q, job);
  const caution = field === "hearts" && danger.test(q.prompt);
  const fallback =
    (mine ? "Abhi " : job.name + " • ") +
    fact +
    "." +
    (caution
      ? " Sirf health se pata nahi chalega. Kis cheez ka danger hai?"
      : "");
  if (!draft || !mine || draft.length > 155) return fallback;
  // Accept a redundant unit from the model without repeating it in chat.
  draft = draft
    .replace(/\bFACT\s+(?:hearts?|hp|hunger|xp)\b/gi, "FACT")
    .replace(/\b(?:xp level|level)\s+FACT\b/gi, "FACT");
  if (!/\bFACT\b/.test(draft) || draft.split("FACT").length !== 2)
    return fallback;
  const words = draft.replace("FACT", "");
  if (
    claimsGameAccess(words) ||
    /[\d@<>]|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|full|half|low|max|critical|guaranteed?|pakka|bilkul safe|invincible|definitely|safe (?:hai|ho)|you(?:'re| are) safe|you(?:'ll| will) survive|kuch nahi hoga|bach jayega|mar jayega|hearts?|hp|xp|hunger|absorption|level|dead|mar gaya|nahi marega|nahi maroge|won't die|game kaisa|blush)\b/i.test(
      words,
    )
  )
    return fallback;
  if (
    caution &&
    !/\b(?:depends?|unless|if|agar|lekin|par|bina|danger|risk|sambhal|bach|pata|sure|nahi keh|kaise|kis|kya|depends|cannot|can't|safe spot|cover)\b/i.test(
      words,
    )
  )
    return fallback;
  return draft.replace("FACT", fact);
}

// The model can select a self query in natural chat. The Worker
// constructs the target from the authenticated bridge envelope, never model text.
export function modelCheck(q: Question, draft?: string) {
  if (!draft || !q.actor.startsWith("m:")) return;
  const lookup =
    /^CHECK (HAND|OFFHAND|SLOT|ENCHANTS|ARMOR|GEAR|ACTIVITY|ITEMS|BUILD)(?:\s+([a-z0-9_]{1,48}))?[.!?\s]*$/i.exec(
      draft.trim(),
    );
  if (lookup) {
    const field = lookup[1].toLowerCase() as Topic;
    const item = field === "items" ? lookup[2]?.toLowerCase() : undefined;
    if (lookup[2] && !item) return;
    return { field, item, draft: undefined };
  }
  const match = /^CHECK (HEARTS|XP|HUNGER)\s+(.+)$/i.exec(draft);
  if (!match) return;
  return { field: match[1].toLowerCase() as Metric, draft: match[2] };
}

export type Speech = { dialogueOnly?: boolean; field?: Metric; previous?: Topic };
export function instructions(q: Question, mode: Speech) {
  if (mode.dialogueOnly) return "For agreement, thanks or praise, respond in a few words without greetings, observations or questions. Accept corrections briefly. Otherwise answer conversationally or ask for needed clarification. Plain text only. No tools.";
  if (!q.actor.startsWith("m:")) return "";
  const topic = mode.previous
    ? mode.field
      ? "This speaker just asked about their own " + mode.previous + ". "
      : "This speaker just asked about their own " +
        mode.previous +
        " (ignore this if the new message changed the topic). "
    : "";
  const style =
    "Use FACT exactly once for the entire measured value and unit. No numbers, units, guesses or judgments of its size. For survival questions, include FACT, explain why that alone cannot predict survival, then ask about the danger or suggest a precaution. Never guarantee safety. Keep it under 145 characters.";
  if (mode.field)
    return (
      topic +
      "Write a natural answer about the speaker's current " +
      mode.field +
      ". " +
      style
    );
  return (
    topic +
    "The speaker is playing Minecraft. Only if they are explicitly asking about their own current held item, offhand, equipment, activity, inventory or build sample, reply ONLY with LIVE CHECK followed by HAND, OFFHAND, GEAR, ACTIVITY, ITEMS or BUILD respectively. For ordinary chat, complaints, world questions or advice, respond normally in casual Roman Hinglish and do NOT emit CHECK. Only if explicitly asked about their OWN current in-game health, hunger or XP, start with LIVE CHECK HEARTS, LIVE CHECK HUNGER or LIVE CHECK XP followed by a reply. For these checks only: " +
    style
  );
}
