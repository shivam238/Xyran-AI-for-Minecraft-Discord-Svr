import { createFileRoute, Link, useHydrated } from "@tanstack/react-router";
import { useEffect } from "react";
import { queryOptions, useSuspenseQuery } from "@tanstack/react-query";
import { z } from "zod";
import { Download, ExternalLink, Monitor, ShieldCheck, Smartphone, Terminal } from "lucide-react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { CopyCommand } from "../components/copy-command";
import { detectPlatform, formatBytes, pageMeta, product, type Release } from "../data/product";

const releaseQuery = queryOptions({
  queryKey: ["github-release"],
  staleTime: 10 * 60 * 1000,
  refetchOnMount: "always",
  retry: false,
  queryFn: async (): Promise<Release | null> => {
    try {
      const res = await fetch(product.api, { signal: AbortSignal.timeout(3500) });
      if (!res.ok) return null;
      const data = await res.json();
      if (typeof data.tag_name !== "string" || !Array.isArray(data.assets)) return null;
      return data as Release;
    } catch {
      return null;
    }
  },
});

export const Route = createFileRoute("/download")({
  validateSearch: z.object({ platform: z.string().optional() }),
  loader: ({ context }) => context.queryClient.ensureQueryData(releaseQuery),
  head: () =>
    pageMeta(
      "Download Xyran AI",
      "Download Xyran AI — Minecraft Community Edition setup packages for Windows or Linux and the optional Fabric 26.3 Player Vision sharing mod.",
      "/download",
    ),
  component: DownloadPage,
});

function DownloadPage() {
  const { data: release } = useSuspenseQuery(releaseQuery);
  const { platform } = Route.useSearch();
  const navigate = Route.useNavigate();
  const hydrated = useHydrated();

  useEffect(() => {
    if (!platform) {
      const detected = detectPlatform(navigator.userAgent);
      if (detected !== "Other") {
        navigate({ search: { platform: detected }, replace: true });
      }
    }
  }, [platform, navigate]);

  const chosen = platform === "Linux" ? "Linux" : "Windows";
  const detectedMobile =
    hydrated && typeof navigator !== "undefined" && detectPlatform(navigator.userAgent) === "Other";

  const serverFiles: ReadonlyArray<readonly [string, string]> =
    chosen === "Linux"
      ? [
          ["Linux Executable (GLIBC 2.38+)", "Xyran-Setup-linux-x64"],
          ["Linux Portable TAR.GZ Package", "Xyran-Setup-Linux.tar.gz"],
        ]
      : [
          ["Windows Installer (Recommended)", "Xyran-Setup.exe"],
          ["Windows Portable Executable", "Xyran-Setup-win64.exe"],
          ["Windows ZIP Package (No SmartScreen EXE)", "Xyran-Setup-Windows.zip"],
        ];

  const renderDownloadRow = (label: string, file: string) => {
    const asset = release?.assets.find((a) => a.name === file);
    const href = asset?.browser_download_url ?? `${product.repo}/releases/latest/download/${file}`;
    const missingFromRelease = Boolean(release && !asset);

    return (
      <div className="asset-row" key={file}>
        <div>
          <h3>{label}</h3>
          <small>
            {file}
            {asset ? ` · ${formatBytes(asset.size)}` : ""}
          </small>
          {asset?.digest && <small>SHA-256 digest present in GitHub release metadata</small>}
        </div>
        {missingFromRelease ? (
          <a
            href={`${product.repo}/releases/latest`}
            className="button secondary"
            target="_blank"
            rel="noreferrer"
          >
            View release <ExternalLink size={13} />
          </a>
        ) : (
          <a className="button primary" href={href}>
            <Download size={13} />
            Download
          </a>
        )}
      </div>
    );
  };

  return (
    <main id="main" className="container content-page">
      <div className="page-hero">
        <span className="eyebrow">MINECRAFT COMMUNITY EDITION</span>
        <h1>
          Good adventures start
          <br />
          <span>with a download.</span>
        </h1>
        <p>
          Everything comes straight from the official GitHub Releases page. Choose your operating
          system below to get the desktop setup wizard or optional player mod.
        </p>
      </div>

      <div className="info-banner">
        {release ? (
          <>
            Latest verified release: <strong>{release.tag_name}</strong> · Published{" "}
            {new Date(release.published_at).toLocaleDateString("en-GB", { timeZone: "UTC" })}
          </>
        ) : (
          <>
            Live GitHub API release metadata is currently unavailable. Links point directly to the
            latest GitHub Release page so you can verify files before installing.
          </>
        )}
      </div>

      {detectedMobile && (
        <div className="info-banner">
          <Smartphone size={16} style={{ display: "inline", marginRight: 8, verticalAlign: -3 }} />
          You appear to be on a mobile device. You can browse packages here, and run the desktop
          setup wizard later on a 64-bit Windows or Linux computer.
        </div>
      )}

      <div className="download-grid">
        <section className="page-panel">
          <span className="eyebrow">FOR SERVER OWNERS</span>
          <h2>Set up your world.</h2>
          <p>
            Windows 10/11 x64 or Linux x64 (GLIBC 2.38+). Targets Paper 26.3 servers with Java 25 or
            newer.
          </p>

          <div className="platform-tabs" role="tablist" aria-label="Operating system">
            {(
              [
                ["Windows", Monitor],
                ["Linux", Terminal],
              ] as const
            ).map(([p, Icon]) => (
              <button
                key={p}
                type="button"
                role="tab"
                aria-selected={chosen === p}
                className={chosen === p ? "active" : ""}
                onClick={() => navigate({ search: { platform: p }, replace: true })}
              >
                <Icon size={14} />
                <span>{p}</span>
              </button>
            ))}
          </div>

          {serverFiles.map(([label, file]) => renderDownloadRow(label, file))}

          <p style={{ marginTop: 16 }}>
            Need step-by-step Discord bot or Cloudflare help?{" "}
            <Link to="/guide">Open the installation guide</Link>.
          </p>
        </section>

        <section className="page-panel">
          <span className="eyebrow">FOR PLAYERS</span>
          <h2>A new perspective.</h2>
          <p>
            Optional Player Vision &amp; consent-based sharing mod. Requires Minecraft 26.3, Fabric
            Loader 0.19.0+, and compatible Fabric API. Ordinary chat works without mods.
          </p>

          {renderDownloadRow("Xyran Sharing Mod (Client)", "XyranSharing.jar")}

          <Link
            to="/guide"
            search={{ setup: "player" }}
            className="text-link"
            style={{ marginTop: 18 }}
          >
            Player installation guide <ExternalLink size={15} />
          </Link>

          <h3>Manual server bridge</h3>
          <p>
            The desktop wizard installs everything automatically. If you manage updates manually,
            grab the Paper 26.3 bridge plugin from the same release:
          </p>
          {renderDownloadRow("Xyran Bridge Plugin (Paper 26.3)", "XyranBridge.jar")}
        </section>
      </div>

      <section className="page-panel">
        <h2>
          <ShieldCheck size={22} style={{ display: "inline", marginRight: 8, verticalAlign: -4 }} />
          Verify before you run.
        </h2>
        <p>
          Download <code>SHA256SUMS</code> from the exact same GitHub release and compare the
          checksum against your downloaded file.
        </p>

        <CopyCommand
          label={chosen === "Windows" ? "Windows PowerShell" : "Linux Terminal"}
          command={
            chosen === "Windows"
              ? "Get-FileHash .\\Xyran-Setup.exe -Algorithm SHA256"
              : "sha256sum -c SHA256SUMS --ignore-missing"
          }
        />

        <a href={`${product.repo}/releases/latest/download/SHA256SUMS`} className="text-link">
          Download SHA256SUMS <Download size={14} />
        </a>
        <p style={{ marginTop: 12 }}>
          Only install packages downloaded from the official GitHub repository. A matching SHA-256
          digest verifies the file matches the published release.
        </p>
      </section>

      <section className="page-panel">
        <h2>Release notes</h2>
        {release?.body ? (
          <div className="release-notes">
            <Markdown remarkPlugins={[remarkGfm]}>{release.body}</Markdown>
          </div>
        ) : (
          <p>Read the official release notes on GitHub for compatibility and changelog details.</p>
        )}
        <a
          href={`${product.repo}/releases`}
          target="_blank"
          rel="noreferrer"
          className="text-link"
          style={{ marginTop: 18 }}
        >
          All releases &amp; previous versions <ExternalLink size={14} />
        </a>
      </section>
    </main>
  );
}
