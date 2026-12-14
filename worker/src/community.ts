// Paper signs a single player's short-lived permission. The signing key stays on Paper.
export async function visionPlayer(request: Request, secret?: string) {
  const header = request.headers.get("Authorization") || "";
  const match = /^Bearer v1\.([A-Za-z0-9_]{1,16})\.(\d{10})\.([a-f0-9]{32})\.([a-f0-9]{64})$/.exec(header);
  if (!match || !secret || !/^[a-f0-9]{64}$/.test(secret)) return;
  const ttl = Number(match[2]) - Math.floor(Date.now()/1000);
  if (ttl < 0 || ttl > 120) return;
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), {name:"HMAC", hash:"SHA-256"}, false, ["verify"]);
  const signature = Uint8Array.from(match[4].match(/../g)!, n => parseInt(n,16));
  if (await crypto.subtle.verify("HMAC", key, signature, enc.encode(match.slice(0,4).slice(1).join(".")))) return match[1];
}
