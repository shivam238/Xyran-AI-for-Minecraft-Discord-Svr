import { instructions, type Speech } from "./conversation";
import { memoryGuide, noteFrom, type Note } from "./recall";
import { claimsGameAccess } from "./grounding";
import { systemCustomization } from "./external";
import system from "../prompts/personality.md";
import { clean, type Question, type Config } from "./chat";
import { Memory } from "./memory";
export const models = [
  "@cf/meta/llama-3.1-8b-instruct-fp8-fast",
  "@cf/qwen/qwen3-30b-a3b-fp8",
];
export function messages(
  db: Memory,
  q: Question,
  c: Config,
  now: number,
  mode: Speech = {},
) {
  const guide = instructions(q, mode) + (mode.field || mode.dialogueOnly ? "" : "\n" + memoryGuide);
  const list = mode.field ? [] : db.working(q, c, now);
  const build = () => [
    { role: "system", content: system + systemCustomization(c) + "\n" + guide },
    ...list,
    { role: "user", content: q.prompt },
  ];
  // UTF-8 bytes overestimate ordinary BPE text. Leave space for chat framing.
  while (
    new TextEncoder().encode(JSON.stringify(build())).length + 256 >
    c.CONTEXT
  ) {
    if (!list.length) return;
    list.splice(0, 2);
  }
  return build();
}
export async function infer(
  db: Memory,
  q: Question,
  c: Config,
  mode: Speech = {},
  remember?: (note: Note) => void,
) {
  const now = Date.now(),
    input = messages(db, q, c, now, mode);
  if (!input || !models.includes(c.MODEL)) return;
  const cost = Math.ceil(c.CONTEXT * 0.004625 + c.OUTPUT * 0.034868);
  if (!db.reserve(now, c, cost)) return;
  let timer: number | undefined;
  try {
    const result = await Promise.race([
      c.AI.run(
        c.MODEL,
        {
          messages: input,
          max_tokens: c.OUTPUT,
          temperature: mode.field ? 0.5 : 0.68,
        },
        { signal: AbortSignal.timeout(15000) },
      ),
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(Error("timeout")), 15000);
      }),
    ]);
    const usage = result.usage as
      { prompt_tokens: number; completion_tokens: number } | undefined;
    if (usage) {
      const u = db.usage(now);
      u.input += Number(usage.prompt_tokens) || 0;
      u.output += Number(usage.completion_tokens) || 0;
      db.set("usage:" + Math.floor(now / 86400000), u);
    }
    if (typeof result.response !== "string" || !result.response.trim())
      throw Error("invalid");
    db.set("errors", 0);
    let raw = result.response.trim();
    if (raw.startsWith("{")) {
      const obj = JSON.parse(raw);
      if (typeof obj?.reply !== "string" || (obj.action && obj.action !== "reply")) return;
      const note = noteFrom(q, obj.memory);
      if (note) remember?.(note);
      raw = obj.reply;
      if (/^(?:LIVE )?CHECK\b/i.test(raw.trim())) return;
    }
    const answer = clean(
      raw,
      /\b(detail|explain|steps|samjha|samjhao|guide)\b/i.test(q.prompt),
    );
    if (mode.dialogueOnly && /^(?:LIVE )?CHECK\b|\bFACT\b/i.test(answer)) return;
    if (claimsGameAccess(answer)) {
      return "Screen nahi dikh rahi. Kis cheez pe meri opinion chahiye?";
    }
    return answer || "Bhai, thoda alag tareeke se pooch 😅";
  } catch (e) {
    const n = db.get("errors", 0) + 1;
    db.set("errors", n);
    if (/quota|neurons|daily limit/i.test(String(e)))
      db.set("blocked", (Math.floor(now / 86400000) + 1) * 86400000);
    else if (n >= 3 || /429|rate limit/i.test(String(e)))
      db.set("blocked", now + 300000);
    return;
  } finally {
    clearTimeout(timer ?? null);
  }
}
