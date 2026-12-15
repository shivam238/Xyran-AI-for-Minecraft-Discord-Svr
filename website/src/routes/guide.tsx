import { createFileRoute, Link, useHydrated } from "@tanstack/react-router";
import { z } from "zod";
import { ArrowLeft, ArrowRight, ExternalLink, Wrench } from "lucide-react";
import { CopyCommand } from "../components/copy-command";
import { media } from "../data/media";
import { pageMeta, requirements } from "../data/product";

const serverSteps = [
  "Before you start",
  "Download & launch",
  "Choose your server",
  "Connect Cloudflare",
  "Configure Discord",
  "Choose AI providers",
  "Install & play",
];

export const Route = createFileRoute("/guide")({
  validateSearch: z.object({
    setup: z.string().optional(),
    step: z.number().optional(),
  }),
  head: () =>
    pageMeta(
      "Installation guide",
      "Step-by-step setup guide for Xyran AI — Minecraft Community Edition: Paper 26.3 server owners, Fabric Player Vision, two-bot Discord setup, and error 4014 troubleshooting.",
      "/guide",
    ),
  component: Guide,
});

function Guide() {
  const params = Route.useSearch();
  const search = useHydrated() ? params : {};
  const navigate = Route.useNavigate();
  const setup = ["server", "player", "repair"].includes(search.setup ?? "")
    ? (search.setup as "server" | "player" | "repair")
    : "server";

  const steps =
    setup === "player"
      ? ["Check requirements", "Install sharing mod", "Choose what to share"]
      : setup === "repair"
        ? ["Inspect installation", "Fix Discord 4014", "Repair & reconnect"]
        : serverSteps;

  const step = Math.max(0, Math.min(steps.length - 1, Math.trunc(search.step ?? 0)));

  return (
    <main id="main" className="container content-page">
      <div className="page-hero">
        <span className="eyebrow">WE’LL GET YOU THERE</span>
        <h1>
          Less guesswork.
          <br />
          <span>More adventure.</span>
        </h1>
        <p>
          Friendly instructions for setting up Minecraft Paper (26.x, 1.21.x, 1.20.1), Cloudflare,
          and Discord. Never enter tokens or API keys on this website.
        </p>
      </div>

      <div className="platform-tabs" role="tablist" aria-label="Guide mode">
        {(
          [
            ["server", "Server Owner Setup"],
            ["player", "Player Setup"],
            ["repair", "Repair Existing Installation"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={setup === id}
            className={setup === id ? "active" : ""}
            onClick={() => navigate({ search: { setup: id, step: 0 }, replace: true })}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="guide-layout">
        <aside className="guide-sidebar" aria-label="Installation steps">
          {steps.map((label, i) => (
            <button
              key={label}
              type="button"
              className={step === i ? "active" : ""}
              onClick={() => navigate({ search: (prev) => ({ ...prev, step: i }), replace: true })}
            >
              {String(i + 1).padStart(2, "0")} · {label}
            </button>
          ))}
        </aside>

        <section className="page-panel">
          <span className="eyebrow">
            STEP {step + 1} OF {steps.length}
          </span>
          <div
            className="progress-bar"
            role="progressbar"
            aria-label="Guide progress"
            aria-valuenow={step + 1}
            aria-valuemin={1}
            aria-valuemax={steps.length}
          >
            <div style={{ width: `${((step + 1) / steps.length) * 100}%` }} />
          </div>
          <h2>{steps[step]}</h2>

          {setup === "server" && (
            <>
              {step === 0 && (
                <>
                  <p>Have these ready before launching the Xyran AI desktop wizard:</p>
                  <ul>
                    {requirements.server.map((req) => (
                      <li key={req}>{req}</li>
                    ))}
                    <li>Discord server with two separate Discord bot applications</li>
                    <li>Personal Cloudflare account and internet connection</li>
                  </ul>
                  <CopyCommand
                    command="java -version"
                    label="Check Java (25+ for 26.x, 21+ for 1.21.x, 17+ for 1.20.1)"
                  />
                  <p className="info-banner">{requirements.linux}</p>
                </>
              )}

              {step === 1 && (
                <>
                  <p>
                    Download Xyran AI Setup for Windows or Linux from the official GitHub release,
                    verify the SHA-256 digest, and open the application.
                  </p>
                  <div className="guide-media">
                    <img
                      src={media.installerWelcome}
                      alt="Xyran AI desktop setup Welcome screen"
                      width={960}
                      height={715}
                      loading="lazy"
                    />
                  </div>
                  <Link to="/download" className="button primary" style={{ marginTop: 18 }}>
                    Go to Downloads <ArrowRight size={15} />
                  </Link>
                  <h3>Linux note</h3>
                  <p>
                    For the single binary, run <code>chmod +x Xyran-Setup-linux-x64</code> and
                    launch it. Or extract <code>Xyran-Setup-Linux.tar.gz</code> and run{" "}
                    <code>./run-xyran-setup.sh</code>.
                  </p>
                </>
              )}

              {step === 2 && (
                <>
                  <p>
                    Pick your Paper 26.3 server root folder (the folder containing{" "}
                    <code>server.properties</code> and <code>plugins/</code>), or let{" "}
                    <strong>Auto-detect server</strong> find local Paper/Prism folders
                    automatically.
                  </p>
                  <div className="guide-media">
                    <img
                      src={media.installerFolder}
                      alt="Xyran AI Minecraft Server Folder step"
                      width={960}
                      height={715}
                      loading="lazy"
                    />
                  </div>
                  <div className="info-banner">
                    Hosting remotely? Check <strong>My server is hosted remotely</strong> to deploy
                    Cloudflare first and export a private upload-ready <code>plugins/</code> bundle.
                  </div>
                </>
              )}

              {step === 3 && (
                <>
                  <p>
                    Click <strong>Sign in with Cloudflare</strong> inside the desktop wizard to
                    deploy your personal Worker and Durable Object SQLite memory in your own
                    account. Portable Node.js and Wrangler are handled automatically if needed.
                  </p>
                  <a
                    href="https://dash.cloudflare.com/"
                    target="_blank"
                    rel="noreferrer"
                    className="button secondary"
                    style={{ marginTop: 14 }}
                  >
                    Open Cloudflare Dashboard <ExternalLink size={15} />
                  </a>
                  <h3>Free-tier note</h3>
                  <p>
                    Workers Free includes daily request, Durable Object duration, and Workers AI
                    neuron quotas. Always-on Gateway polling consumes a significant share of the
                    daily free Durable Object duration budget—review current Cloudflare limits
                    directly in your dashboard.
                  </p>
                </>
              )}

              {step === 4 && <DiscordInstructions />}

              {step === 5 && (
                <>
                  <p>
                    Use Cloudflare Workers AI out of the box with no external keys, or configure{" "}
                    <strong>Google Gemini</strong>, <strong>OpenAI</strong>, or{" "}
                    <strong>OpenRouter</strong> keys with automatic fallback.
                  </p>
                  <div className="guide-media">
                    <img
                      src={media.installerAiPlan}
                      alt="Xyran AI Choose AI Plan screen"
                      width={960}
                      height={715}
                      loading="lazy"
                    />
                  </div>
                  <div className="info-banner">
                    Never paste API keys, Discord bot tokens, or Cloudflare credentials into
                    websites or troubleshooting screenshots.
                  </div>
                </>
              )}

              {step === 6 && (
                <>
                  <ol>
                    <li>Review your summary and click Install Xyran AI.</li>
                    <li>Restart your Paper server manually when setup finishes.</li>
                    <li>Run /xyran in-game to confirm the Worker bridge is online.</li>
                    <li>Send a message mentioning xyran in chat or your linked Discord channel.</li>
                  </ol>
                  <div className="guide-media">
                    <img
                      src={media.installerComplete}
                      alt="Xyran AI installation verified screen"
                      width={960}
                      height={715}
                      loading="lazy"
                    />
                  </div>
                </>
              )}
            </>
          )}

          {setup === "player" && (
            <>
              {step === 0 && (
                <>
                  <p>
                    Ordinary in-game chat does not require a mod. Install{" "}
                    <code>XyranSharing.jar</code> only if you want optional Player Vision.
                  </p>
                  <ul>
                    {requirements.player.map((req) => (
                      <li key={req}>{req}</li>
                    ))}
                    <li>XyranSharing.jar from the official release</li>
                  </ul>
                </>
              )}
              {step === 1 && (
                <>
                  <p>
                    Drop the matching <code>XyranSharing-&lt;version&gt;.jar</code> (or universal installer
                    selection) and compatible Fabric API into your Fabric client’s{" "}
                    <code>mods/</code> folder (or use <strong>Add Vision Mod for Players</strong>{" "}
                    inside the setup wizard).
                  </p>
                  <Link to="/download" className="button primary" style={{ marginTop: 16 }}>
                    Download XyranSharing.jar <ArrowRight size={15} />
                  </Link>
                  <p style={{ marginTop: 14 }}>
                    Do not place <code>XyranSharing.jar</code> inside a Paper server{" "}
                    <code>plugins/</code> folder.
                  </p>
                </>
              )}
              {step === 2 && (
                <>
                  <p>
                    Live telemetry topics start OFF every time you join. Run <code>/xyran</code> to
                    toggle what the bot may read in-session.
                  </p>
                  <p style={{ marginTop: 12 }}>
                    For a one-question screenshot, run <code>/xyran vision</code> in-game and
                    confirm with <code>!vision yes</code> (or type <code>!vision off</code> anytime
                    to cancel).
                  </p>
                  <Link to="/privacy" className="text-link" style={{ marginTop: 16 }}>
                    Read player privacy details <ArrowRight size={14} />
                  </Link>
                </>
              )}
            </>
          )}

          {setup === "repair" && (
            <>
              {step === 0 && (
                <>
                  <p>
                    Open <strong>Manage Installation</strong> from the wizard’s footer link or
                    folder prompt, select your existing Paper server folder, and inspect its health.
                    Already-saved keys, DiscordSRV config, and player memories are kept intact.
                  </p>
                </>
              )}
              {step === 1 && (
                <>
                  <div className="intent-callout">
                    <strong>Discord Gateway Error 4014</strong>
                    <p>
                      Discord rejected Bot 1’s Gateway connection because{" "}
                      <strong>Message Content Intent</strong> is off. Enable it for{" "}
                      <strong>both</strong> applications, save changes, then run{" "}
                      <strong>Repair</strong>.
                    </p>
                  </div>
                  <DiscordInstructions />
                </>
              )}
              {step === 2 && (
                <>
                  <p>
                    Click <strong>Repair Now (Skip Setup)</strong> in the wizard to re-verify your
                    Worker and Gateway without re-entering unchanged settings. Need to change only
                    one setting (AI provider, Discord channel, or bot display name)? Use{" "}
                    <strong>Edit Settings…</strong> inside Manage Installation.
                  </p>
                </>
              )}
            </>
          )}

          <div className="guide-controls">
            <button
              type="button"
              className="button secondary"
              disabled={step === 0}
              onClick={() =>
                navigate({ search: (prev) => ({ ...prev, step: step - 1 }), replace: true })
              }
            >
              <ArrowLeft size={14} /> Previous
            </button>
            <button
              type="button"
              className="button primary"
              disabled={step === steps.length - 1}
              onClick={() =>
                navigate({ search: (prev) => ({ ...prev, step: step + 1 }), replace: true })
              }
            >
              Next step <ArrowRight size={14} />
            </button>
          </div>
        </section>
      </div>

      {/* Dedicated Troubleshooting Section */}
      <section id="troubleshooting" className="page-panel" style={{ marginTop: 28 }}>
        <span className="eyebrow">QUICK FIXES</span>
        <h2>
          <Wrench size={20} style={{ display: "inline", marginRight: 8, verticalAlign: -3 }} />
          Common Troubleshooting
        </h2>
        <div className="faq-list">
          <details>
            <summary>
              <span>Discord Gateway error 4014 or bot stays offline</span>
              <ArrowRight size={15} />
            </summary>
            <p>
              Open Discord Developer Portal for both <strong>Bot 1 (Xyran AI)</strong> and{" "}
              <strong>Bot 2 (Minecraft Relay)</strong>, go to Bot → Privileged Gateway Intents,
              enable <strong>Message Content Intent</strong>, save changes, and run{" "}
              <strong>Repair Now</strong> in the desktop wizard.
            </p>
          </details>
          <details>
            <summary>
              <span>Cloudflare account has no *.workers.dev subdomain yet</span>
              <ArrowRight size={15} />
            </summary>
            <p>
              Sign in at dash.cloudflare.com → Workers &amp; Pages once to claim your free{" "}
              <code>*.workers.dev</code> subdomain (newer versions of Xyran Setup can also register
              one automatically), then click Retry with the same folder.
            </p>
          </details>
          <details>
            <summary>
              <span>In-game /xyran shows cloud link: offline</span>
              <ArrowRight size={15} />
            </summary>
            <p>
              Verify <code>plugins/XyranBridge/origin</code> matches your Worker URL and{" "}
              <code>plugins/XyranBridge/bridge.key</code> matches <code>PAPER_KEY</code>, then
              restart Paper 26.3 cleanly.
            </p>
          </details>
          <details>
            <summary>
              <span>Minecraft messages don’t trigger Xyran through DiscordSRV</span>
              <ArrowRight size={15} />
            </summary>
            <p>
              Confirm both bots belong to the linked guild/channel, and{" "}
              <code>DiscordChatChannelBlockBots: false</code> plus{" "}
              <code>Experiment_WebhookChatMessageDelivery: false</code> are set in{" "}
              <code>plugins/DiscordSRV/config.yml</code> (applied automatically by Xyran Setup).
            </p>
          </details>
        </div>
      </section>
    </main>
  );
}

function DiscordInstructions() {
  return (
    <>
      <p>
        Create <strong>two separate Discord applications</strong>: <strong>Xyran AI</strong> for AI
        replies and <strong>Minecraft Relay</strong> for DiscordSRV two-way bridging.
      </p>
      <div className="guide-media">
        <img
          src={media.installerDiscord}
          alt="Xyran AI Connect Discord setup wizard step"
          width={960}
          height={715}
          loading="lazy"
        />
      </div>
      <ol>
        <li>Open the Discord Developer Portal.</li>
        <li>Create your first application: Xyran AI.</li>
        <li>Open its Bot section.</li>
        <li>Scroll to Privileged Gateway Intents.</li>
        <li>
          Enable <strong>Message Content Intent</strong> and click Save Changes.
        </li>
        <li>Repeat steps 2–5 for a second application: Minecraft Relay.</li>
        <li>Invite both bots to your Discord server and select your channel in Xyran Setup.</li>
        <li>Click Test Bots &amp; Auto-Setup to verify intents and permissions before install.</li>
      </ol>
      <div className="intent-callout">
        <strong>Do not skip Message Content Intent.</strong>
        <p>
          Both applications require it enabled and saved. If forgotten, Discord rejects Gateway
          login with close code 4014.
        </p>
      </div>
      <a
        href="https://discord.com/developers/applications"
        target="_blank"
        rel="noreferrer"
        className="button secondary"
      >
        Open Discord Developer Portal <ExternalLink size={14} />
      </a>
    </>
  );
}
