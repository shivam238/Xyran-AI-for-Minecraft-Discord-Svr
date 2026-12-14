import notesSchema from "../migrations/002.sql";
import { noteDays, noteLimit, noteFrom, type Note } from "./recall";
import { claimsGameAccess, isGreeting } from "./grounding";
import schema from "../migrations/001.sql";
import type { Config, Question } from "./chat";
const day = 86400000;
export class Memory {
  constructor(private sql: SqlStorage) {
    sql.exec(schema);
    sql.exec(notesSchema);
  }
  get<T>(key: string, fallback: T): T {
    const row = this.sql
      .exec("SELECT v FROM state WHERE k=?", key)
      .toArray()[0];
    return row ? JSON.parse(String(row.v)) : fallback;
  }
  set(key: string, value: unknown) {
    this.sql.exec(
      "INSERT OR REPLACE INTO state VALUES(?,?)",
      key,
      JSON.stringify(value),
    );
  }
  cleanup(now: number, c: Config) {
    this.sql.exec(
      "DELETE FROM state WHERE (k LIKE 'usage:%' OR k LIKE 'claims:%') AND CAST(substr(k,instr(k,':')+1) AS INTEGER)<?",
      Math.floor(now / day) - 30,
    );
    this.sql.exec(
      "DELETE FROM state WHERE k LIKE 'usedGrant:%' AND CAST(v AS INTEGER)<?",
      now,
    );
    this.sql.exec("DELETE FROM memories WHERE ts<?", now - day * noteDays);
    this.sql.exec("DELETE FROM requests WHERE ts<?", now - day);
    this.sql.exec("DELETE FROM history WHERE ts<?", now - day * c.DAYS);
  }
  claim(q: Question, now: number) {
    // Bound non-model commands too. The channel limiter alone permits 17,280/day.
    const bucket = "claims:" + Math.floor(now / day);
    const total = this.get(bucket, 0);
    if (total >= 600) return false;
    const rows = this.sql
      .exec(
        "SELECT id,actor,ts FROM requests WHERE ts>? ORDER BY ts DESC LIMIT 12",
        now - 60000,
      )
      .toArray();
    if (
      rows.length >= 12 ||
      rows.some((r) => r.actor === q.actor && Number(r.ts) > now - 10000)
    )
      return false;
    const accepted =
      this.sql.exec(
        "INSERT OR IGNORE INTO requests VALUES(?,?,?,'pending')",
        q.id,
        q.actor,
        now,
      ).rowsWritten > 0;
    if (accepted) this.set(bucket, total + 1);
    return accepted;
  }
  finish(q: Question, status: string, answer?: string, candidate?: Note) {
    this.sql.exec("UPDATE requests SET status=? WHERE id=?", status, q.id);
    if (answer)
      this.sql.exec(
        "INSERT INTO history VALUES(?,?,?,?,?)",
        q.id,
        q.actor,
        q.time,
        q.prompt,
        answer,
      );
    const note = answer && status === "sent" && noteFrom(q, candidate);
    if (!note) return;
    this.sql.exec("INSERT OR REPLACE INTO memories(actor,topic,quote,ts) VALUES(?,?,?,?)",
      q.actor, note.topic, note.quote, q.time);
    this.sql.exec("DELETE FROM memories WHERE actor=? AND rowid IN (SELECT rowid FROM memories WHERE actor=? ORDER BY ts DESC,rowid DESC LIMIT -1 OFFSET ?)",
      q.actor, q.actor, noteLimit);
  }
  notes(actor: string, now: number) {
    return this.sql.exec("SELECT topic,quote FROM memories WHERE actor=? AND ts>=? ORDER BY ts DESC,rowid DESC LIMIT ?",
      actor, now - noteDays * day, noteLimit).toArray();
  }
  // Keep the most recent dialogue separate from the bounded long-term notebook.
  working(q: Question, c: Config, now: number) {
    if (isGreeting(q.prompt)) return [];
    const recent = this.context(now, c, q.actor, true);
    const turns: typeof recent = [];
    for (let i = 0; i < recent.length; i += 2) {
      const question = recent[i], answer = recent[i + 1];
      if (answer && !isGreeting(question.content) && !claimsGameAccess(answer.content))
        turns.push(question, answer);
    }
    const saved = this.notes(q.actor, now)
      .map(({ topic, quote }) => [topic, quote]);
    if (saved.length) {
      // A single labelled turn keeps names for later corrections. Preserve
      // the latest dialogue when the provider must drop older context.
      const pair = [
        { role: "user", content: JSON.stringify({ past: saved }) },
        { role: "assistant", content: "[past context only]" },
      ];
      turns.splice(Math.max(0, turns.length - 2), 0, ...pair);
    }
    return turns;
  }
  forget(actor?: string) {
    if (actor) this.sql.exec("DELETE FROM memories WHERE actor=?", actor);
    else this.sql.exec("DELETE FROM memories");
    if (actor) this.sql.exec("DELETE FROM history WHERE actor=?", actor);
    else this.sql.exec("DELETE FROM history");
  }
  context(now: number, c: Config, speaker?: string, active = false) {
    return this.sql
      .exec(
        "SELECT q,a,actor FROM history WHERE ts>=?" +
          (speaker ? " AND actor=?" : "") + " ORDER BY ts DESC LIMIT 8",
        now - (active ? 30 * 60000 : day * c.DAYS),
        ...(speaker ? [speaker ?? ""] : []),
      )
      .toArray()
      .reverse()
      .flatMap((r) => [
        {
          role: "user",
          content: String(r.q),
        },
        { role: "assistant", content: String(r.a) },
      ]);
  }
  usage(now: number) {
    const date = Math.floor(now / day);
    return this.get("usage:" + date, {
      attempts: 0,
      reserved: 0,
      input: 0,
      output: 0,
      delivered: 0,
      failed: 0,
    });
  }
  reserve(now: number, c: Config, cost: number) {
    const u = this.usage(now);
    if (
      u.attempts >= Math.min(c.DAILY, 200) ||
      u.reserved + cost > Math.min(c.BUDGET, 7900) ||
      this.get("blocked", 0) > now
    )
      return false;
    u.attempts++;
    u.reserved += cost;
    this.set("usage:" + Math.floor(now / day), u);
    return true;
  }
}
