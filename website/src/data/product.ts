import { canonicalUrl, siteName, socialImage } from "./site";

export const product = {
  name: "Xyran AI",
  edition: "Minecraft Community Edition",
  repo: "https://github.com/shivam238/Xyran-AI-for-Minecraft-Discord-Svr",
  api: "https://api.github.com/repos/shivam238/Xyran-AI-for-Minecraft-Discord-Svr/releases/latest",
};
export const scenarios = [
  {
    name: "Inventory",
    prompt: "xyran mere paas kitne diamonds hain?",
    response: "12 diamonds hain bhai, sambhal ke rakhna!",
    stat: "12 diamonds",
    icon: "diamond",
  },
  {
    name: "Health",
    prompt: "xyran how much health do I have?",
    response: "7½ hearts. Maybe eat something before your next adventure.",
    stat: "7½ hearts",
    icon: "heart",
  },
  {
    name: "Memory",
    prompt: "xyran remember my dog’s name is Bruno",
    response: "Got it! Bruno is officially part of the squad.",
    stat: "Bruno · remembered",
    icon: "brain",
  },
  {
    name: "Equipment",
    prompt: "xyran what am I holding?",
    response: "A diamond pickaxe with Efficiency IV. Pretty solid upgrade.",
    stat: "Efficiency IV",
    icon: "pickaxe",
  },
];
export function demoResponse(index: number) {
  return scenarios[index]?.response ?? scenarios[0]!.response;
}
export function formatBytes(bytes: number) {
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
export function detectPlatform(agent: string) {
  return /Windows/i.test(agent)
    ? "Windows"
    : /Linux/i.test(agent) && !/Android/i.test(agent)
      ? "Linux"
      : "Other";
}
export const faqs = [
  [
    "What is Xyran?",
    "Xyran is an AI companion connecting Minecraft, Discord and supported live game information, with individual player memory.",
  ],
  [
    "Is Xyran free?",
    "Xyran is available through GitHub. Hosting and AI providers have their own free-tier limits and may charge for usage. Check the repository and your selected providers for current terms.",
  ],
  [
    "Does it support Minecraft multiplayer?",
    "Yes. Xyran is designed for multiplayer Paper servers and SMP communities.",
  ],
  [
    "Which Minecraft versions are supported?",
    "Xyran supports Paper and Fabric across Minecraft 26.3, 26.2, 26.1.2, 1.21.11, 1.21.8, 1.21.4, 1.21.1, and 1.20.1. Java 25+ is required for 26.x, Java 21+ for 1.21.x, and Java 17+ for 1.20.1. Cross-version connections work cleanly with ViaVersion and ViaBackwards.",
  ],
  [
    "Do players need to install mods?",
    "Ordinary chat does not require the optional sharing mod. Player Vision and client sharing require XyranSharing.jar and its compatible Fabric dependencies.",
  ],
  [
    "Can I use Xyran without an external AI API key?",
    "Cloudflare Workers AI is a supported option. Available models, setup requirements and free-tier limits depend on the provider and current installer.",
  ],
  [
    "Does Xyran support Hinglish?",
    "Yes! Xyran supports natural English and Hinglish conversations.",
  ],
  [
    "Does it work when Minecraft is offline?",
    "Xyran can keep responding in Discord while your Minecraft server is offline. Live inventory, health and other Minecraft information require an online server.",
  ],
  [
    "Why are two Discord bots required?",
    "Xyran AI handles AI conversations. Minecraft Relay bridges Minecraft and Discord messages. Create two separate Discord applications and invite both bots.",
  ],
  [
    "Can Xyran see my entire desktop?",
    "Player Vision uses an authorized Minecraft game frame for your question. It is optional and requires permission; it is not intended as entire-desktop sharing.",
  ],
  [
    "Where is my data stored?",
    "Your installation uses your own Cloudflare deployment. Player memory and processing depend on your configuration and chosen external AI provider. Review their privacy terms.",
  ],
  [
    "Can I customize Xyran?",
    "You control your installation and supported provider configuration. See the repository for available settings.",
  ],
  [
    "Why is my Discord bot offline?",
    "Check both bot invitations, internet connectivity and installer configuration. For Gateway error 4014, enable Message Content Intent for both applications, save changes and run Repair.",
  ],
  [
    "What is Message Content Intent?",
    "It is a privileged Discord gateway setting that lets the bots read message content. Enable it under Bot → Privileged Gateway Intents for both applications.",
  ],
  [
    "How do I repair an installation?",
    "Launch Xyran Setup, select Repair Existing Installation and follow its checks. Correct Discord intent settings first if you encountered error 4014.",
  ],
  [
    "How do I uninstall Xyran?",
    "Use the installer’s uninstall function. Review the installer prompts before removing installation resources or data.",
  ],
  [
    "Can I use a remotely hosted Minecraft server?",
    "The installer needs access to the Paper server folder. For remote hosting, confirm file access and deployment support with the current repository instructions.",
  ],
];
export function filterFaqs(query: string) {
  return faqs.filter(([q, a]) => `${q} ${a}`.toLowerCase().includes(query.toLowerCase()));
}

export const pageMeta = (title: string, description: string, path: string) => {
  const canonical = canonicalUrl(path);
  const fullTitle = `${title} | ${siteName}`;
  return {
    meta: [
      { title: fullTitle },
      { name: "description", content: description },
      { name: "robots", content: "index,follow" },
      { property: "og:title", content: fullTitle },
      { property: "og:description", content: description },
      { property: "og:type", content: "website" },
      { property: "og:url", content: canonical },
      { property: "og:image", content: socialImage },
      { property: "og:image:alt", content: "Xyran AI Minecraft Community Edition world artwork" },
      { property: "og:site_name", content: siteName },
      { property: "og:locale", content: "en_US" },
      { name: "twitter:card", content: "summary_large_image" },
      { name: "twitter:title", content: fullTitle },
      { name: "twitter:description", content: description },
      { name: "twitter:image", content: socialImage },
    ],
    links: [{ rel: "canonical", href: canonical }],
  };
};

/** Simulated Discord conversations. The Minecraft server is offline in this demo, so no live game data is shown. */
export const discordScenarios = [
  {
    name: "Server offline",
    prompt: "Hey Xyran, up for planning our next adventure?",
    response: "Always! The server might be sleeping, but I’m here. Where are we heading next?",
  },
  {
    name: "Memory",
    prompt: "xyran what was my dog’s name again?",
    response: "Bruno! You told me about him. Give him a pat from me.",
  },
  {
    name: "Hinglish",
    prompt: "xyran aaj kya build karein?",
    response:
      "Ek lakeside cabin banate hain bhai, lanterns aur ek chhota sa dock ke saath. Mast lagega!",
  },
  {
    name: "Live info",
    prompt: "xyran how many diamonds do I have?",
    response:
      "I can’t check your inventory while the Minecraft server is offline. Ask me again once it’s back up!",
  },
];
export const visionDemo = {
  prompt: "xyran, how can I make my house look better?",
  response: "The wooden roof looks great! A few lanterns would make the entrance feel much warmer.",
};
export const providers = ["Google Gemini", "OpenAI", "OpenRouter", "Cloudflare Workers AI"];
export const requirements = {
  server: [
    "Minecraft Paper 26.3",
    "Also supports Paper 26.2, 26.1.2, 1.21.11, 1.21.8, 1.21.4, 1.21.1, and 1.20.1",
    "Java 25+ (26.x), Java 21+ (1.21.x), or Java 17+ (1.20.1)",
    "Windows 10/11 (64-bit) or a modern 64-bit Linux desktop",
  ],
  linux: "Linux needs GLIBC 2.38 or newer, for example Ubuntu 24.04+, Fedora 39+ or Arch.",
  player: [
    "Minecraft Java 26.3, 26.2, 26.1.2, 1.21.11, 1.21.8, 1.21.4, 1.21.1, or 1.20.1",
    "Fabric Loader 0.19.0+ (26.x) or 0.16.0+ (1.21.x / 1.20.1)",
    "Fabric API matching your exact Minecraft instance version",
  ],
};
export type ReleaseAsset = {
  name: string;
  size: number;
  browser_download_url: string;
  digest?: string;
};
export type Release = {
  tag_name: string;
  published_at: string;
  body: string;
  assets: ReleaseAsset[];
};
export const releasesUrl = `${product.repo}/releases/latest`;
export type DownloadTarget =
  | { kind: "direct"; href: string; size: number }
  | { kind: "missing"; href: string }
  | { kind: "unverified"; href: string };
/** A direct download is offered only for a file the release metadata lists; otherwise the link goes to GitHub Releases. */
export function resolveDownload(release: Release | null, file: string): DownloadTarget {
  if (!release) return { kind: "unverified", href: releasesUrl };
  const asset = release.assets.find((a) => a.name === file);
  return asset
    ? { kind: "direct", href: asset.browser_download_url, size: asset.size }
    : { kind: "missing", href: releasesUrl };
}
