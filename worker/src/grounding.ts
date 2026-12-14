// Only match an entire greeting. A question after "hello" still needs an answer.
const greeting =
  /^(?:hi+|hey+|hello+|helo|yo+|hlo|namaste|how are you|kais[ae] (?:hai+|ho|h)|kes[ae] (?:hai+|ho|h)|kya ha+l(?: cha+l)?(?: hai+| h)?|sab (?:theek|badhiya)|aur (?:sunaa?o?|batao?))$/u;

function conversationalWords(prompt: string) {
  return prompt
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[\p{P}\p{S}\uFE0F]/gu, " ")
    .split(/\s+/)
    .filter(
      (word) =>
        word &&
        !["bhai", "bro", "xyran", "yaar", "tu", "tum", "aap"].includes(word),
    )
    .join(" ");
}

export function isGreeting(prompt: string) {
  const words = conversationalWords(prompt);
  return (
    greeting.test(words) ||
    greeting.test(words.replace(/^(?:hey+|hi+|hello+|hlo|yo+) /, ""))
  );
}

// Catch common false observations, including older replies already in SQLite.
const observation =
  /\b(?:i(?:'ve| have)? (?:just )?(?:saw|seen|checked|visited|watched|can see|am watching)|maine .{0,65}(?:dekha|dekhi|dekhe|check kiya)|mujhe .{0,48}dikh rah[ai])\b/iu;
const assumption =
  /\b(?:(?<!if )(?<!when )you(?:'re| are) (?:building|making|wearing|holding|standing)|(?:your|tera|teri|tumhara|tumhari) (?:base|build|castle|house|ghar|farm|inventory|armor|armour|design) (?:looks?|lag|is (?:great|nice|amazing|beautiful|awesome)|mast|badhiya)|(?:tu|tum) .{0,50}bana rah[aei] (?:hai|ho))\b/iu;

export function claimsGameAccess(text: string) {
  const value = text.toLowerCase().replace(/’/g, "'").replace(/\s+/g, " ");
  const invented =
    /\b(?:tumhar[aie]|ter[aei]|aapk[aei]|your|you have|you've got|tere paas|tumhare paas)\s+(?:(?:health|hearts?|hp|xp|hunger|level)\s*(?:hai|is|at|:|=)?\s*(?:\d+|full|half|low)|(?:\d+(?:\.\d+)?\s*(?:hearts?|hp|xp|health))|(?:main |off)?(?:hand|ha+th?) (?:me|mein|has|holds|is)|(?:offhand|hand|ha+th?) kitn[aei] hai)\b/i;
  const nonsense =
    /\b(?:build ki picture|aage wale player ka health|yeh lava ya water)\b/i;
  return (
    invented.test(value) ||
    observation.test(value) ||
    assumption.test(value) ||
    nonsense.test(value)
  );
}

// Match only a complete reaction. A longer turn may contain a new request.
export function isAcknowledgement(prompt: string) {
  return !/[?？]/u.test(prompt) &&
    /^(?:yes+|yeah|yep|ha+n*|ji|bilkul|ok(?:ay)?|theek hai|thik hai|samajh gaya|thanks?|thank you|shukriya|nice|perfect|correct|exactly|well done|good job|you got it|(?:bilkul )?sahi(?: hai| bola| pakd[ae]| pakad[ae]| pehchana)?)$/u.test(conversationalWords(prompt));
}

// Keep the model's own acknowledgement. Drop an unrelated question or greeting.
export function acknowledgementReply(text?: string) {
  if (!text) return;
  const first = text.split(/(?<=[.!।])\s+/u)[0].trim();
  if (!first || isGreeting(first) || /[?？]/u.test(first) || claimsGameAccess(first)) return;
  return first;
}
