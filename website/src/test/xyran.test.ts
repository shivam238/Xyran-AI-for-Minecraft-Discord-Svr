import { describe, expect, it } from "vitest";
import {
  demoResponse,
  detectPlatform,
  discordScenarios,
  filterFaqs,
  formatBytes,
  pageMeta,
  providers,
  requirements,
  resolveDownload,
  releasesUrl,
  visionDemo,
} from "../data/product";
import { media } from "../data/media";
import { canonicalUrl, siteUrl } from "../data/site";
import { CATALOG_META, COMPATIBILITY_MATRIX, MC_TARGETS } from "../data/compatibility";

describe("Xyran product rules", () => {
  it("shows small release files in KB instead of 0.0 MB", () => {
    expect(formatBytes(511)).toBe("1 KB");
    expect(formatBytes(13265)).toBe("13 KB");
    expect(formatBytes(39502)).toBe("39 KB");
  });

  it("shows large release files in MB", () => {
    expect(formatBytes(21150528)).toBe("20.2 MB");
    expect(formatBytes(17686067)).toBe("16.9 MB");
  });

  it("uses the prescribed inventory, health, memory, and equipment responses", () => {
    expect(demoResponse(0)).toBe("12 diamonds hain bhai, sambhal ke rakhna!");
    expect(demoResponse(1)).toBe("7½ hearts. Maybe eat something before your next adventure.");
    expect(demoResponse(2)).toBe("Got it! Bruno is officially part of the squad.");
    expect(demoResponse(3)).toBe("A diamond pickaxe with Efficiency IV. Pretty solid upgrade.");
  });

  it("exposes Discord offline scenarios, Vision copy, providers, and verified requirements", () => {
    expect(discordScenarios).toHaveLength(4);
    expect(visionDemo.response).toContain("lanterns");
    expect(providers).toEqual(["Google Gemini", "OpenAI", "OpenRouter", "Cloudflare Workers AI"]);
    expect(requirements.server).toContain("Minecraft Paper 26.3");
  });

  it("uses local bundled artwork and installer screenshots instead of private Lovable CDN paths", () => {
    for (const url of Object.values(media)) {
      expect(url).not.toContain("__l5e");
      expect(url).toMatch(
        /images\/(hero-world|vision-house|night-village|sunset-vista|installer-)/,
      );
    }
  });

  it("recommends Windows to Windows visitors", () =>
    expect(detectPlatform("Windows NT 10.0")).toBe("Windows"));

  it("recommends Linux to Linux desktop visitors", () =>
    expect(detectPlatform("X11; Linux x86_64")).toBe("Linux"));

  it("does not recommend Linux installer to Android visitors", () =>
    expect(detectPlatform("Linux; Android 14")).toBe("Other"));

  it("searches FAQ text case insensitively", () => {
    expect(filterFaqs("4014").length).toBeGreaterThan(0);
    expect(filterFaqs("HINGLISH")).toEqual(filterFaqs("hinglish"));
    expect(filterFaqs("no-such-question-xyz")).toHaveLength(0);
  });

  it("builds unique SEO metadata with canonical URLs for each page", () => {
    const home = pageMeta("Minecraft AI companion for Discord", "Home description", "/");
    const download = pageMeta("Download Xyran AI", "Download description", "/download");
    expect(home.links[0]?.href).toBe(`${siteUrl}/`);
    expect(download.links[0]?.href).toBe(canonicalUrl("/download"));
    expect(home.meta.find((tag) => "title" in tag)?.title).not.toEqual(
      download.meta.find((tag) => "title" in tag)?.title,
    );
    expect(home.meta.some((tag) => "name" in tag && tag.name === "robots")).toBe(true);
  });
});

describe("Download availability", () => {
  const name = "Xyran-Setup.exe";
  const asset = { name, size: 100, browser_download_url: "https://example.org/v1/" + name };
  const release = { tag_name: "v1", published_at: "2026-12-14", body: "", assets: [asset] };
  it("links to the matching release asset, including its size", () => {
    expect(resolveDownload(release, name)).toEqual({
      kind: "direct",
      href: asset.browser_download_url,
      size: asset.size,
    });
  });
  it("offers the release page if the asset or release is missing", () => {
    expect(resolveDownload(release, "other.zip")).toEqual({ kind: "missing", href: releasesUrl });
    expect(resolveDownload(null, name)).toEqual({ kind: "unverified", href: releasesUrl });
  });
});

describe("Multi-version catalog integration", () => {
  it("lists all eight supported Minecraft targets and 64 compatibility matrix entries", () => {
    expect(CATALOG_META.xyranProtocol).toBe(1);
    expect(MC_TARGETS.map((t) => t.mcVersion)).toEqual([
      "26.3",
      "26.2",
      "26.1.2",
      "1.21.11",
      "1.21.8",
      "1.21.4",
      "1.21.1",
      "1.20.1",
    ]);
    expect(COMPATIBILITY_MATRIX).toHaveLength(64);
    const oldest = MC_TARGETS.find((t) => t.mcVersion === "1.20.1");
    expect(oldest?.javaMin).toBe(17);
  });
});
