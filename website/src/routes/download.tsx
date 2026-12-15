import { createFileRoute, Link, useHydrated } from "@tanstack/react-router";
import { queryOptions, useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { Download, ExternalLink, Monitor, ShieldCheck, Smartphone, Terminal } from "lucide-react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { CopyCommand } from "../components/copy-command";
import {
  detectPlatform,
  formatBytes,
  pageMeta,
  product,
  resolveDownload,
  type Release,
} from "../data/product";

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
  head: () =>
    pageMeta(
      "Download Xyran AI",
      "Download Xyran AI — Minecraft Community Edition setup packages for Windows or Linux and the optional Fabric 26.3 Player Vision sharing mod.",
      "/download",
    ),
  component: DownloadPage,
});

function DownloadPage() {
  const { platform } = Route.useSearch();
  const navigate = Route.useNavigate();
  // Static hosting serves identical HTML for all operating systems and query strings.
  const hydrated = useHydrated();
  const { data, isPending } = useQuery({ ...releaseQuery, enabled: hydrated });
  const release = data ?? null;
  const detected = hydrated ? detectPlatform(navigator.userAgent) : "Other";
  const preferred = platform === "Linux" || platform === "Windows" ? platform : detected;
  const chosen = hydrated && preferred === "Linux" ? "Linux" : "Windows";
  const otherPlatform = hydrated && detected === "Other";

  const serverFiles: ReadonlyArray<readonly [string, string]> =
    chosen === "Linux"
      ? [
          ["Linux setup wizard", "Xyran-Setup-linux-x64"],
          ["Linux portable archive", "Xyran-Setup-Linux.tar.gz"],
        ]
      : [
          ["Windows installer", "Xyran-Setup.exe"],
          ["Windows portable executable", "Xyran-Setup-win64.exe"],
          ["Windows ZIP package", "Xyran-Setup-Windows.zip"],
        ];

  const renderDownloadRow = (label: string, file: string, recommended = false) => {
    const target = resolveDownload(release, file);
    const direct = target.kind === "direct";
    return (
      <div className={recommended ? "asset-row recommended" : "asset-row"} key={file}>
        <div>
          {recommended && <span className="eyebrow">RECOMMENDED</span>}
          <h3>{label}</h3>
          <small>
            {file}
            {direct && ` · ${formatBytes(target.size)}`}
          </small>
          {target.kind === "missing" && <small>Not included in this release.</small>}
        </div>
        {direct ? (
          <a
            className={recommended ? "button primary" : "button secondary"}
            href={target.href}
            aria-label={`Download ${label}`}
          >
            <Download size={15} /> {recommended ? `Download for ${chosen}` : "Download"}
          </a>
        ) : (
          <a href={target.href} className="button secondary" target="_blank" rel="noreferrer">
            View release <ExternalLink size={13} />
          </a>
        )}
      </div>
    );
  };
  const checksum = resolveDownload(release, "SHA256SUMS");

  return (
    <main id="main" className="container content-page">
      <div className="page-hero">
        <span className="eyebrow">MINECRAFT COMMUNITY EDITION</span>
        <h1>
          Download <span>Xyran AI</span>
        </h1>
        <p>
          Hosting a server? Start with the wizard. Joining one? You can chat without installing
          anything.
        </p>
      </div>

      <div className="info-banner" role="status">
        {isPending ? (
          <>Checking GitHub for the latest release…</>
        ) : release ? (
          <>
            Latest GitHub release: <strong>{release.tag_name}</strong> · Published{" "}
            {new Date(release.published_at).toLocaleDateString("en-GB", { timeZone: "UTC" })}
          </>
        ) : (
          <>
            We couldn’t load the file list. Open the latest GitHub release and choose the filename
            shown below.
          </>
        )}
      </div>

      {otherPlatform && (
        <div className="info-banner">
          <Smartphone size={16} style={{ display: "inline", marginRight: 8, verticalAlign: -3 }} />
          The setup wizard runs on 64-bit Windows and Linux. You can still read the guide here.
        </div>
      )}

      <div className="download-grid">
        <section className="page-panel">
          <span className="eyebrow">FOR SERVER OWNERS</span>
          <h2>Set up your server</h2>
          <p>
            Paper 26.3 · Java 25+ ·{" "}
            {chosen === "Linux" ? "Linux x64 (GLIBC 2.38+)" : "Windows 10/11 x64"}
          </p>

          <div className="platform-tabs" role="group" aria-label="Operating system">
            {(
              [
                ["Windows", Monitor],
                ["Linux", Terminal],
              ] as const
            ).map(([p, Icon]) => (
              <button
                key={p}
                type="button"
                aria-pressed={chosen === p}
                className={chosen === p ? "active" : ""}
                onClick={() =>
                  navigate({ search: { platform: p }, replace: true, resetScroll: false })
                }
              >
                <Icon size={14} />
                <span>{p}</span>
              </button>
            ))}
          </div>

          {renderDownloadRow(...serverFiles[0]!, true)}
          <details className="download-options" key={chosen}>
            <summary>Other {chosen} downloads</summary>
            {serverFiles.slice(1).map(([label, file]) => renderDownloadRow(label, file))}
          </details>
          <details className="download-options">
            <summary>Manual server bridge</summary>
            <p>
              The wizard installs this plugin for you. Download it separately only for manual
              updates.
            </p>
            {renderDownloadRow("Xyran Bridge for Paper 26.3", "XyranBridge.jar")}
          </details>

          <p style={{ marginTop: 16 }}>
            Need step-by-step Discord bot or Cloudflare help?{" "}
            <Link to="/guide">Open the installation guide</Link>.
          </p>
        </section>

        <section className="page-panel">
          <span className="eyebrow">FOR PLAYERS</span>
          <h2>Add Player Vision</h2>
          <p>
            Optional. Share one Minecraft screenshot when you ask for build advice. You approve each
            capture.
          </p>

          {renderDownloadRow("Player Vision mod", "XyranSharing.jar")}
          <h3>What you’ll need</h3>
          <ul>
            <li>Minecraft Java 26.3</li>
            <li>Fabric Loader 0.19.0 or newer</li>
            <li>Fabric API for Minecraft 26.3</li>
          </ul>

          <Link
            to="/guide"
            search={{ setup: "player" }}
            className="text-link"
            style={{ marginTop: 18 }}
          >
            Player installation guide <ExternalLink size={15} />
          </Link>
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

        <a href={checksum.href} className="text-link">
          {checksum.kind === "direct" ? "Download SHA256SUMS" : "Check GitHub for SHA256SUMS"}{" "}
          <Download size={14} />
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
