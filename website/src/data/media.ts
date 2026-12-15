export const mediaBase = import.meta.env.BASE_URL.endsWith("/")
  ? import.meta.env.BASE_URL
  : `${import.meta.env.BASE_URL}/`;

export function assetPath(relativePath: string): string {
  return `${mediaBase}${relativePath.replace(/^\/+/, "")}`;
}

export const media = {
  heroWorld: assetPath("images/hero-world.webp"),
  visionHouse: assetPath("images/vision-house.webp"),
  nightVillage: assetPath("images/night-village.webp"),
  sunsetVista: assetPath("images/sunset-vista.webp"),
  installerWelcome: assetPath("images/installer-welcome.png"),
  installerFolder: assetPath("images/installer-folder.png"),
  installerDiscord: assetPath("images/installer-discord.png"),
  installerAiPlan: assetPath("images/installer-ai-plan.png"),
  installerComplete: assetPath("images/installer-complete.png"),
} as const;
