export const siteUrl = "https://xyran-ai-minecraft.web.app";
export const siteName = "Xyran AI";
export const siteTitle = "Xyran AI — Minecraft Community Edition";
export const defaultDescription =
  "Xyran AI is a Minecraft Community Edition companion for Paper 26.3 and Discord. Chat in English or Hinglish, remember players, and optionally share live game information.";
export const socialImage = `${siteUrl}/images/hero-world.webp`;

export function canonicalUrl(path: string) {
  if (path === "/") return `${siteUrl}/`;
  return `${siteUrl}${path.startsWith("/") ? path : `/${path}`}`;
}

export const structuredData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": `${siteUrl}/#website`,
      name: siteName,
      alternateName: siteTitle,
      url: `${siteUrl}/`,
      description: defaultDescription,
      inLanguage: "en",
      publisher: { "@id": `${siteUrl}/#person` },
    },
    {
      "@type": "SoftwareApplication",
      "@id": `${siteUrl}/#app`,
      name: siteName,
      alternateName: ["Xyran AI Minecraft Community Edition", "Xyran Minecraft Community Edition"],
      applicationCategory: "GameApplication",
      applicationSubCategory: "Minecraft Discord companion",
      operatingSystem: "Windows 10, Windows 11, Linux",
      url: `${siteUrl}/`,
      downloadUrl: `${siteUrl}/download`,
      installUrl: `${siteUrl}/guide`,
      screenshot: socialImage,
      image: socialImage,
      isAccessibleForFree: true,
      offers: {
        "@type": "Offer",
        price: "0",
        priceCurrency: "USD",
      },
      author: { "@id": `${siteUrl}/#person` },
      sameAs: ["https://github.com/shivam238/Xyran-AI-for-Minecraft-Discord-Svr"],
      description: defaultDescription,
    },
    {
      "@type": "Person",
      "@id": `${siteUrl}/#person`,
      name: "Shivam Kumar Mahto",
      url: "https://github.com/shivam238",
    },
  ],
};
