# Modrinth & Distribution Eligibility Review

Checked against Modrinth content rules and Generative AI disclosure policies (`https://modrinth.com/legal/rules/`, `https://support.modrinth.com/en/articles/16551575-disclosure-and-usage-of-ai`):

1. **Generative AI Usage Disclosure**:
   - Any public Modrinth listing for `XyranBridge` or `XyranSharing` MUST explicitly disclose that the software integrates with generative AI models (Cloudflare Workers AI, Google Gemini, OpenAI, OpenRouter) to produce chat replies and optional screenshot analysis.
   - Modrinth prohibits projects whose primary substance is AI-generated filler or spam; Xyran's Java bridge, protocol, consent menus, and Fabric client integration are hand-maintained functional software, while AI inference is user-invoked chat assistance.
2. **Redistribution & Dependencies**:
   - Do **not** bundle proprietary or personal JARs inside the mod/plugin JARs.
   - If bundling `DiscordSRV-Build-1.30.5.jar` (GPLv3) in an installer archive, include GPLv3 license text and corresponding source/attribution notice.
   - Do **not** bundle private keys (`ed25519` release signing key) or `.build/` artifacts.
3. **Publication Gate**:
   - Do not publish to Modrinth, GitHub Releases, or any package index without explicit maintainer approval and verified license compliance.
