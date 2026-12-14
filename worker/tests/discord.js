// workerd routes every outbound fetch here. No real network or credentials.
export default {
  async fetch(request) {
    const payload = await request.json();
    if (
      request.method !== "POST" ||
      request.url !== "https://discord.com/api/v10/channels/123/messages" ||
      request.headers.get("authorization") !== "Bot fake" ||
      payload.content !== "hi" ||
      payload.nonce !== "one" ||
      !payload.enforce_nonce ||
      payload.allowed_mentions.parse.length
    ) return new Response(null, { status: 400 });
    return Response.json({ id: "sent" });
  }
};
