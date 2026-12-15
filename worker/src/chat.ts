export type Config = {
  [K in keyof WorkerBindings]: WorkerBindings[K] extends string
    ? string
    : WorkerBindings[K] extends number
      ? number
      : WorkerBindings[K];
} & {
  DISCORD_TOKEN?: string;
  INSTALL_ID?: string;
  MONITOR_KEY?: string;
  PAPER_KEY?: string;
  VISION_KEY?: string;
  GEMINI_API_KEY?: string;
  OPENAI_API_KEY?: string;
  OPENROUTER_API_KEY?: string;
  DISPLAY_NAME?: string;
  LANGUAGE_MODE?: string;
  PERSONALITY_NOTE?: string;
  VISION_ENABLED?: string;
};
export type Question = {
  id: string;
  actor: string;
  prompt: string;
  time: number;
};
export const snow = (s: unknown): s is string =>
  typeof s === "string" && /^[1-9]\d{16,19}$/.test(s);
export function parse(
  data: unknown,
  c: Config,
  now = Date.now(),
): Question | undefined {
  const m = data as {
    id: string;
    author: { id: string; bot?: boolean; system?: boolean };
    guild_id: string;
    channel_id: string;
    type: number;
    webhook_id?: string;
    content: string;
    embeds?: unknown[];
    application_id?: string;
  };
  if (
    !m ||
    m.type !== 0 ||
    m.guild_id !== c.GUILD ||
    m.channel_id !== c.CHANNEL ||
    m.webhook_id ||
    m.application_id ||
    !snow(m.id) ||
    !snow(m.author?.id) ||
    m.author.system ||
    m.author.id === c.BOT_ID ||
    typeof m.content !== "string" ||
    m.content.length > 800
  )
    return;
  const time = Number(BigInt(m.id) >> 22n) + 1420070400000;
  if (now - time > 90000 || time > now + 5000) return;
  let body = m.content.trim(),
    actor = "d:" + m.author.id;
  if (m.author.bot) {
    if (m.author.id !== c.BRIDGE || m.embeds?.length) return;
    const match =
      /^(?:\*\*[\p{L}\p{N}_ .\[\]-]{1,32}\*\* +)?([a-zA-Z0-9_]{1,16}) +» +([^»\r\n]+)$/u.exec(
        body,
      );
    if (!match) return;
    actor = "m:" + match[1].toLowerCase();
    body = match[2];
  } else if (m.author.id === c.BRIDGE) return;
  if (!["ai", "xyran"].includes(c.TRIGGER)) return;
  const parts = /^(\S+)\s+(.+)$/u.exec(body);
  const triggerToken = parts?.[1].toLowerCase().replace(/[,:]+$/, "") ?? "";
  let prompt = "";
  if (
    parts &&
    ["@" + c.TRIGGER, "<@" + c.BOT_ID + ">", "<@!" + c.BOT_ID + ">"].includes(
      triggerToken,
    )
  ) {
    prompt = parts[2].trim();
  } else if (
    c.TRIGGER === "xyran" &&
    /(?:^|\s)@?xyran(?=$|[\s,?!.:])/iu.test(body)
  ) {
    prompt = body
      .replace(/(?:^|\s)@?xyran(?=$|[\s,?!.:])[,:]?/giu, " ")
      .replace(/\s+/g, " ")
      .trim();
  } else {
    return;
  }
  if (
    !prompt ||
    prompt.length > 500 ||
    /[\p{Cf}]|(?:https?:\/\/|www\.|discord\.gg\/)|(?:password|token|api[_ -]?key)\s*[:=]/iu.test(
      prompt,
    )
  )
    return;
  return { id: m.id, actor, prompt, time };
}
export function clean(raw: string, long = false) {
  const value = raw
    .replace(/<think>[\s\S]*?(?:<\/think>|$)/gi, "")
    .normalize("NFKC")
    .replace(/[\p{Cf}\p{Cc}]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
  const unsafeDomain =
    /(?:https?:|www\.|ftp:|[a-zA-Z0-9-]+\.(?:com|net|org|io|gg|dev|xyz|app|co|me|ai|in|invalid|edu|gov|tv|uk|de|fr|ru|info|biz)\b)/i;
  if (
    !value ||
    /^[!/#.$?>-]|[\w-]{40,}/iu.test(value) ||
    unsafeDomain.test(value) ||
    /[a-zA-Z0-9-]+\.[a-z]{2,}(?=$|[^a-zA-Z])/.test(value)
  )
    return "";
  const safe = value.replace(/[@<>*_~\x60|\\]/g, "").trim();
  if (/^[!/#.$?>-]|\b(?:https?|ftp):/i.test(safe) || unsafeDomain.test(safe) || /[a-z0-9-]+\.[a-z]{2,}(?=$|[^a-zA-Z])/.test(safe))
    return "";
  const chars = Array.from(safe),
    limit = long ? 650 : 180;
  return chars.length <= limit
    ? safe
    : chars.slice(0, limit - 1).join("") + "…";
}
export function command(q: Question, c: Config) {
  const key = q.prompt.toLowerCase();
  if (["help", "usage", "status", "vision status"].includes(key)) return key;
  if (key === "forget") return key;
  if (!q.actor.startsWith("d:")) return;
  if (
    q.actor === "d:" + c.OWNER_ID &&
    snow(c.OWNER_ID) &&
    ["disable", "enable", "reset confirm"].includes(key)
  )
    return key;
}
