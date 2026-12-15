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
import { CATALOG_META, MC_TARGETS } from "../data/compatibility";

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
  validateSearch: z.object({
    platform: z.string().optional(),
    mc: z.string().optional(),
  }),
  head: () =>
    pageMeta(
      "Download Xyran AI",
      "Download Xyran AI — Minecraft Community Edition setup packages for Windows or Linux and version-specific Paper Bridge & Fabric Player Vision downloads (26.x, 1.21.x, 1.20.1).",
      "/download",
    ),
  component: DownloadPage,
});

function statusLabel(status: string): string {
  if (status === "supported") return "Supported";
  if (status === "experimental") return "Experimental";
  if (status === "planned") return "Planned";
  return "Unsupported";
}

function DownloadPage() {
  const { platform, mc } = Route.useSearch();
  const navigate = Route.useNavigate();
  const selectedTarget =
    MC_TARGETS.find((t) => t.mcVersion === mc) ??
    MC_TARGETS.find((t) => t.mcVersion === CATALOG_META.defaultTarget) ??
    MC_TARGETS[0]!;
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

      <div className="info-banner" role="group" aria-label="Minecraft version selector">
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
            width: "100%",
          }}
        >
          <div>
            <strong>Minecraft Version:</strong> {selectedTarget.mcVersion} (Protocol{" "}
            {selectedTarget.mcProtocol} · Java {selectedTarget.javaMin}+ ·{" "}
            {statusLabel(selectedTarget.serverStatus)})
          </div>
          <label style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
            <span>Select target:</span>
            <select
              aria-label="Minecraft target version"
              value={selectedTarget.mcVersion}
              onChange={(e) =>
                navigate({
                  search: { platform, mc: e.target.value },
                  replace: true,
                  resetScroll: false,
                })
              }
              style={{
                padding: "6px 10px",
                borderRadius: 8,
                border: "1px solid var(--border, #d4dce6)",
                background: "var(--surface, #ffffff)",
                color: "inherit",
                font: "inherit",
              }}
            >
              {MC_TARGETS.map((t) => (
                <option key={t.mcVersion} value={t.mcVersion}>
                  Minecraft {t.mcVersion} ({statusLabel(t.serverStatus)})
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <div className="download-grid">
        <section className="page-panel">
          <span className="eyebrow">FOR SERVER OWNERS</span>
          <h2>Set up your server</h2>
          <p>
            Paper {selectedTarget.mcVersion} · Java {selectedTarget.serverJavaMin}+ ·{" "}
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
                  navigate({
                    search: { platform: p, mc: selectedTarget.mcVersion },
                    replace: true,
                    resetScroll: false,
                  })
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
          <details className="download-options" key={`bridge-${selectedTarget.mcVersion}`}>
            <summary>Manual server bridge ({selectedTarget.mcVersion})</summary>
            <p>
              The universal wizard auto-detects your Paper version and installs the matching Bridge
              automatically. Download manually only for headless updates.
            </p>
            {renderDownloadRow(
              `Xyran Bridge for Paper ${selectedTarget.mcVersion}`,
              selectedTarget.bridgeJar,
            )}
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

          {renderDownloadRow(
            `Player Vision mod (${selectedTarget.mcVersion})`,
            selectedTarget.sharingJar,
          )}
          <h3>What you’ll need for {selectedTarget.mcVersion}</h3>
          <ul>
            <li>Minecraft Java {selectedTarget.mcVersion} (Java {selectedTarget.clientJavaMin}+)</li>
            <li>Fabric Loader {selectedTarget.fabricLoaderMin} or newer</li>
            <li>Fabric API {selectedTarget.fabricApiVersion}</li>
            <li>
              Status: <strong>{statusLabel(selectedTarget.clientStatus)}</strong> (verification:{" "}
              {selectedTarget.clientVerification.replace(/_/g, " ")})
            </li>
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
        <span className="eyebrow">MULTI-VERSION CATALOG</span>
        <h2>Supported Minecraft versions</h2>
        <p>
          Generated directly from Xyran’s verified compatibility catalog. Paper servers use one
          matching <code>XyranBridge</code> plugin plus ViaVersion / ViaBackwards for cross-version
          players; Fabric players install <code>XyranSharing</code> matching their own client
          version.
        </p>
        <div style={{ overflowX: "auto", marginTop: 14 }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.94rem" }}>
            <thead>
              <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border, #d4dce6)" }}>
                <th style={{ padding: "8px 10px" }}>Minecraft</th>
                <th style={{ padding: "8px 10px" }}>Protocol</th>
                <th style={{ padding: "8px 10px" }}>Java</th>
                <th style={{ padding: "8px 10px" }}>Paper Bridge</th>
                <th style={{ padding: "8px 10px" }}>Fabric Sharing</th>
                <th style={{ padding: "8px 10px" }}>Status</th>
              </tr>
            </thead>
            <tbody>
              {MC_TARGETS.map((t) => (
                <tr
                  key={t.mcVersion}
                  style={{ borderBottom: "1px solid var(--border-subtle, #e8edf3)" }}
                >
                  <td style={{ padding: "8px 10px", fontWeight: 600 }}>{t.mcVersion}</td>
                  <td style={{ padding: "8px 10px" }}>{t.mcProtocol}</td>
                  <td style={{ padding: "8px 10px" }}>Java {t.javaMin}+</td>
                  <td style={{ padding: "8px 10px" }}>
                    <code>{t.bridgeJar}</code>
                  </td>
                  <td style={{ padding: "8px 10px" }}>
                    <code>{t.sharingJar}</code>
                  </td>
                  <td style={{ padding: "8px 10px" }}>
                    {statusLabel(t.serverStatus)} ({t.serverVerification.replace(/_/g, " ")})
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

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
