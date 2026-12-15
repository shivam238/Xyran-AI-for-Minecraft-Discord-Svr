import { createFileRoute, Link } from "@tanstack/react-router";
import { useState, type MouseEvent } from "react";
import { z } from "zod";
import { motion } from "motion/react";
import {
  ArrowRight,
  Brain,
  Check,
  ChevronDown,
  Cloud,
  Diamond,
  Download,
  Github,
  Globe,
  Heart,
  Link2,
  MessageSquare,
  Monitor,
  Moon,
  Pickaxe,
  Play,
  ScanEye,
  Search,
  Server,
  ShieldCheck,
  Sparkles,
  Terminal,
} from "lucide-react";
import { Mascot } from "../components/brand";
import { DiscordMessage, GameChatLine } from "../components/chat-previews";
import { Hotbar, Sprite, StatRow, XpBar } from "../components/pixel";
import { Playground } from "../components/playground";
import { Reveal } from "../components/reveal";
import { media } from "../data/media";
import { filterFaqs, pageMeta, product, providers } from "../data/product";

export const Route = createFileRoute("/")({
  validateSearch: z.object({
    mode: z.string().optional(),
    scenario: z.number().optional(),
    q: z.string().optional(),
  }),
  head: () =>
    pageMeta(
      "Minecraft AI companion for Discord",
      "Meet Xyran AI — Minecraft Community Edition. An AI companion for Paper 26.3 and Discord that remembers players and understands your world.",
      "/",
    ),
  component: Home,
});

const hudTopics = [
  {
    id: "health",
    label: "Health & Hunger",
    prompt: "xyran how much health do I have?",
    reply: "7½ hearts and 9 hunger bars. Looking solid for cave exploring.",
    slot: 3,
  },
  {
    id: "diamonds",
    label: "Diamonds",
    prompt: "xyran mere paas kitne diamonds hain?",
    reply: "12 diamonds in slot 3, plus an Efficiency IV diamond pickaxe in slot 2.",
    slot: 2,
  },
  {
    id: "gear",
    label: "Held & Gear",
    prompt: "xyran what gear am I carrying?",
    reply: "Iron sword equipped, 5 bread, 32 torches, and a full stack of oak logs.",
    slot: 1,
  },
] as const;

const installerScreens = [
  {
    id: "download",
    num: "01",
    title: "Download",
    text: "Grab the single-file setup wizard for Windows or Linux.",
    caption: "Clean light-mode desktop wizard — zero Node.js setup needed.",
    image: media.installerWelcome,
    alt: "Xyran AI desktop setup Welcome screen",
  },
  {
    id: "connect",
    num: "02",
    title: "Connect",
    text: "Pick your Paper folder, sign into Cloudflare, and link your two Discord bots.",
    caption: "Step-by-step Discord setup checks Message Content Intent before deploy.",
    image: media.installerDiscord,
    alt: "Xyran AI Connect Discord setup step showing Bot 1, Bot 2 and Message Content Intent guide",
  },
  {
    id: "play",
    num: "03",
    title: "Play",
    text: "Deploy to your own Worker, restart Paper 26.3, and start chatting.",
    caption: "Verified live checks for Worker, Durable Object memory, and Discord bots.",
    image: media.installerComplete,
    alt: "Xyran AI installation verified and complete screen",
  },
] as const;

function Home() {
  const { q = "" } = Route.useSearch();
  const navigate = Route.useNavigate();
  const results = filterFaqs(q);

  const [hudTopicIdx, setHudTopicIdx] = useState(1);
  const [setupIdx, setSetupIdx] = useState(0);
  const [pointer, setPointer] = useState({ x: 0, y: 0 });

  const activeHud = hudTopics[hudTopicIdx]!;
  const activeStep = installerScreens[setupIdx]!;

  function handleHeroMove(e: MouseEvent<HTMLElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const nx = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
    const ny = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
    setPointer({ x: nx, y: ny });
  }

  return (
    <main id="main">
      {/* 1. HERO SECTION */}
      <section
        className="hero container"
        onMouseMove={handleHeroMove}
        onMouseLeave={() => setPointer({ x: 0, y: 0 })}
      >
        <div className="hero-copy">
          <Link to="/download" className="announcement">
            <span className="status-dot" />
            <span>Minecraft Community Edition is here</span>
            <ArrowRight size={14} />
          </Link>

          <h1>
            Meet your new
            <br />
            Minecraft
            <br />
            <span>teammate.</span>
            <Sparkles className="headline-spark" aria-hidden="true" />
          </h1>

          <p>
            Xyran chats with your friends, understands your world, remembers your adventures, and
            stays connected through Discord.
          </p>

          <div className="hero-buttons">
            <Link to="/download" className="button primary">
              <Download size={17} />
              Download Xyran
              <ArrowRight size={17} />
            </Link>
            <Link to="/" hash="demo" className="button secondary">
              <Play size={15} />
              See it in action
            </Link>
          </div>

          <div className="compatibility">
            <Monitor size={14} />
            <span>Windows</span>
            <span className="separator">·</span>
            <Terminal size={14} />
            <span>Linux</span>
            <span className="separator">·</span>
            <span>Paper 26.3</span>
          </div>
        </div>

        <div className="hero-art">
          <div
            className="hero-world-frame"
            style={{
              transform: `translate3d(${pointer.x * -8}px, ${pointer.y * -6}px, 0)`,
            }}
          >
            <img
              src={media.heroWorld}
              width={1024}
              height={1024}
              fetchPriority="high"
              alt="Isometric floating Minecraft sky island with a cozy timber cottage, lush oak trees, bridge, and electric-blue pixel waterfall"
            />
          </div>

          <div className="world-label">
            <span className="status-dot" />
            YOUR WORLD, CONNECTED
          </div>

          <div
            className="hero-mascot-float"
            style={{
              transform: `translate3d(${pointer.x * 12}px, ${pointer.y * 9}px, 0)`,
            }}
          >
            <Mascot mood="greeting" className="hero-mascot-svg" />
          </div>

          <div
            className="hero-chat"
            style={{
              transform: `rotate(-1.5deg) translate3d(${pointer.x * 7}px, ${pointer.y * 5}px, 0)`,
            }}
          >
            <div className="hero-chat-top">
              <Mascot mood="excited" />
              <strong>Oakwood SMP · In-game chat</strong>
              <span className="online-pill">ONLINE</span>
            </div>
            <div className="hero-player">
              <span>Steve</span>
              <p>Xyran, how many diamonds do I have?</p>
            </div>
            <div className="hero-response">
              <span>Xyran AI</span>
              <p>
                12 diamonds in your inventory. Planning something expensive?{" "}
                <Diamond size={13} aria-hidden="true" />
              </p>
            </div>
          </div>

          <span className="art-caption">
            <Sparkles size={12} /> A companion that belongs in your world.
          </span>
        </div>
      </section>

      {/* COMPATIBILITY / ECOSYSTEM STRIP */}
      <div className="connection-strip container">
        <span>BUILT FOR YOUR KIND OF ADVENTURE</span>
        <div>
          <Globe size={18} />
          Minecraft Paper 26.3
        </div>
        <i aria-hidden="true">+</i>
        <div>
          <MessageSquare size={18} />
          Discord Two-Bot Relay
        </div>
        <i aria-hidden="true">+</i>
        <div>
          <Sparkles size={18} />
          Your Favorite AI
        </div>
        <span className="strip-end">One companion. Self-hosted inside your accounts.</span>
      </div>

      {/* 2. CORE FEATURES STORYTELLING */}
      <section id="features" className="section container">
        <Reveal>
          <div className="section-heading">
            <span className="eyebrow">NOT JUST ANOTHER BOT</span>
            <h2>
              A little smarter.
              <br />
              <span>A lot more companion.</span>
            </h2>
            <p>
              From your first wooden pickaxe to your next big adventure,
              <br className="desktop-break" /> Xyran understands the moment instead of spitting
              generic templates.
            </p>
          </div>
        </Reveal>

        <div className="feature-grid">
          {/* Feature 1: Minecraft <-> Discord */}
          <Reveal delay={0.04} className="feature-card connection-card">
            <div className="feature-icon">
              <MessageSquare size={21} />
            </div>
            <h3>
              One conversation.
              <br />
              Two worlds.
            </h3>
            <p>
              From Paper chat to your Discord channel via DiscordSRV—friends away from keyboard stay
              right in the story.
            </p>

            <div className="bridge-showcase">
              <div className="bridge-game-pill">
                <GameChatLine name="Steve">xyran we found an ancient city!</GameChatLine>
              </div>
              <div className="bridge-flow-row" aria-hidden="true">
                <span className="flow-line" />
                <Mascot mood="guide" className="bridge-mascot" />
                <span className="flow-line" />
              </div>
              <div className="bridge-discord-pill">
                <DiscordMessage name="Xyran AI" time="just now" bot>
                  Bring torches &amp; wool, Steve — Sculk sensors ahead!
                </DiscordMessage>
              </div>
            </div>
            <span className="feature-foot">
              <span className="status-dot" /> Two-bot architecture prevents loops and echo spam.
            </span>
          </Reveal>

          {/* Feature 2: Player Memory */}
          <Reveal delay={0.08} className="feature-card memory-card">
            <div className="feature-icon">
              <Brain size={21} />
            </div>
            <h3>
              An AI that
              <br />
              remembers you.
            </h3>
            <p>
              Short-term chat context plus long-term player memory inside your own SQLite Durable
              Object—not mixed across servers.
            </p>

            <div className="memory-note">
              <span>
                <Brain size={14} /> PER-PLAYER MEMORY
              </span>
              <p>“My dog’s name is Bruno, and I’m building a spruce dock.”</p>
              <div>
                <Check size={14} /> Saved for Steve · Recalled across restarts
              </div>
            </div>

            <div className="memory-link-chip">
              <Link2 size={14} />
              <span>
                Run <code>xyran link</code> in-game to connect Minecraft &amp; Discord profiles
              </span>
            </div>
          </Reveal>

          {/* Feature 3: Live Game Awareness with interactive Pixel HUD */}
          <Reveal delay={0.12} className="feature-card world-card">
            <div className="feature-icon">
              <Globe size={21} />
            </div>
            <h3>
              Your world,
              <br />
              understood.
            </h3>
            <p>
              Opt-in Paper telemetry gives grounded answers about health, hunger, XP, hotbar, chest
              contents, signs, and builds.
            </p>

            <div className="world-hud-widget">
              <div className="hud-query-pills">
                {hudTopics.map((topic, i) => (
                  <button
                    key={topic.id}
                    type="button"
                    className={hudTopicIdx === i ? "hud-pill active" : "hud-pill"}
                    onClick={() => setHudTopicIdx(i)}
                  >
                    {topic.label}
                  </button>
                ))}
              </div>
              <div className="hud-stage-box">
                <div className="hud-stats-top">
                  <StatRow kind="health" value={7.5} label="7.5 hearts health" />
                  <StatRow kind="hunger" value={9} label="9 hunger" />
                </div>
                <XpBar level={24} progress={0.62} />
                <Hotbar selected={activeHud.slot} />
                <p className="hud-reply">
                  <strong>Xyran:</strong> {activeHud.reply}
                </p>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      {/* 3. INTERACTIVE PRODUCT PLAYGROUND */}
      <Playground />

      {/* 4. STORYTELLING SECTIONS: VISION + HINGLISH + NIGHTTIME + CONTROL */}
      <section className="section container stories">
        <Reveal>
          <div className="vision-story">
            <div className="story-art">
              <img
                src={media.visionHouse}
                width={1280}
                height={720}
                loading="lazy"
                alt="Sunlit Minecraft timber cottage waiting for optional Player Vision lighting feedback"
              />
              <div className="consent-badge">
                <ShieldCheck size={16} /> Permission first · /xyran vision + !vision yes
              </div>
            </div>

            <div className="story-copy">
              <span className="eyebrow">YOUR EYES. YOUR CHOICE.</span>
              <h2>
                See through
                <br />
                <span>your eyes.</span>
              </h2>
              <p>
                Stuck on a roof or interior build? Run <code>/xyran vision</code> in-game and
                confirm <code>!vision yes</code> so the optional Fabric 26.3 mod shares a single
                authorized Minecraft frame—never your whole desktop, never without consent.
              </p>
              <Link to="/" hash="demo" search={{ mode: "vision" }} className="text-link">
                Try the Player Vision demo <ArrowRight size={17} />
              </Link>

              <div className="language-note">
                <Sparkles size={20} />
                <div>
                  <strong>Speaks your language — English or Hinglish.</strong>
                  <p>
                    Ask <em>“xyran mere paas kitne diamonds hain?”</em> or{" "}
                    <em>“what should I upgrade next?”</em> — replies stay natural, concise, and
                    playful.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </Reveal>

        <Reveal delay={0.05}>
          <div className="control-story">
            <div>
              <span className="eyebrow">INDEPENDENT BY DESIGN</span>
              <h2>
                Your server.
                <br />
                <span>Your control.</span>
              </h2>
              <p>
                No shared developer server or credential pooling. Xyran AI runs in your personal
                Cloudflare account, pairs privately with your Paper server via generated keys, and
                routes across your chosen AI providers with automatic failover.
              </p>

              <div className="architecture-diagram">
                <div className="arch-node">
                  <Server size={16} />
                  <div>
                    <strong>Paper 26.3</strong>
                    <span>XyranBridge + DiscordSRV</span>
                  </div>
                </div>
                <ArrowRight size={14} className="arch-arrow" aria-hidden="true" />
                <div className="arch-node is-accent">
                  <Cloud size={16} />
                  <div>
                    <strong>Your Cloudflare Worker</strong>
                    <span>SQLite Durable Object Memory</span>
                  </div>
                </div>
                <ArrowRight size={14} className="arch-arrow" aria-hidden="true" />
                <div className="arch-node">
                  <Sparkles size={16} />
                  <div>
                    <strong>AI Routing</strong>
                    <span>Primary + Fallback Models</span>
                  </div>
                </div>
              </div>

              <div className="provider-list">
                {providers.map((p) => (
                  <span key={p}>{p}</span>
                ))}
              </div>
            </div>

            <div className="offline-card">
              <img
                src={media.nightVillage}
                width={1200}
                height={800}
                loading="lazy"
                alt="Serene nighttime Minecraft cabin beside an aurora river while the server sleeps"
                className="offline-bg"
              />
              <div className="offline-scrim" aria-hidden="true" />
              <div className="offline-content">
                <div className="offline-header">
                  <Mascot mood="sleeping" className="offline-mascot" />
                  <span className="offline-pill">
                    <Moon size={13} /> Server Sleeping · Discord Awake
                  </span>
                </div>
                <h3>
                  Even when your
                  <br />
                  server sleeps.
                </h3>
                <p>
                  Because Xyran’s AI gateway runs on your Cloudflare Worker, players can still chat
                  and plan builds in Discord after you shut down Paper for the night.
                </p>
                <small>
                  Live health, inventory, and world lookups activate again automatically when your
                  Paper server reconnects.
                </small>
              </div>
            </div>
          </div>
        </Reveal>
      </section>

      {/* 5. HOW IT WORKS — WITH SANITIZED DESKTOP WIZARD SCREENSHOTS */}
      <section className="section setup-section">
        <div className="container">
          <Reveal>
            <div className="section-heading">
              <span className="eyebrow">LESS SETUP. MORE PLAY.</span>
              <h2>
                Your next adventure.
                <br />
                <span>Three simple steps.</span>
              </h2>
              <p>
                Auto-detects your Paper folder, checks Discord permissions before deployment, and
                configures Worker + bridge keys automatically.
              </p>
            </div>
          </Reveal>

          <div className="setup-showcase">
            <div className="setup-step-list">
              {installerScreens.map((step, i) => (
                <button
                  key={step.id}
                  type="button"
                  className={setupIdx === i ? "setup-step-btn active" : "setup-step-btn"}
                  onClick={() => setSetupIdx(i)}
                >
                  <span className="setup-num">{step.num}</span>
                  <div>
                    <h3>{step.title}</h3>
                    <p>{step.text}</p>
                  </div>
                </button>
              ))}
              <div className="setup-guide-link">
                <Link to="/guide" className="button primary">
                  Open interactive install guide <ArrowRight size={16} />
                </Link>
              </div>
            </div>

            <div className="installer-preview-frame">
              <div className="installer-chrome">
                <div className="chrome-dots" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </div>
                <span>Xyran AI — Minecraft Community Edition</span>
                <small>{activeStep.num}</small>
              </div>
              <img
                src={activeStep.image}
                alt={activeStep.alt}
                width={960}
                height={715}
                loading="lazy"
              />
              <p className="installer-caption">{activeStep.caption}</p>
            </div>
          </div>
        </div>
      </section>

      {/* 6. SEARCHABLE FAQ */}
      <section id="faq" className="section container faq-section">
        <div className="faq-intro">
          <span className="eyebrow">GOOD QUESTIONS. CLEAR ANSWERS.</span>
          <h2>
            A few things
            <br />
            <span>you might wonder.</span>
          </h2>
          <p>
            No complicated jargon. Search compatibility, Discord bots, Vision privacy, or repair
            steps.
          </p>
          <label className="faq-search">
            <Search size={17} />
            <input
              aria-label="Search frequently asked questions"
              value={q}
              onChange={(e) =>
                navigate({
                  search: (prev) => ({ ...prev, q: e.target.value || undefined }),
                  replace: true,
                  resetScroll: false,
                })
              }
              placeholder="Search questions (e.g. 4014, Hinglish, Vision)…"
            />
          </label>
          <p className="faq-count">
            Showing {results.length} {results.length === 1 ? "answer" : "answers"}
          </p>
        </div>

        <div className="faq-list">
          {results.map(([question, answer]) => (
            <details key={question}>
              <summary>
                <span>{question}</span>
                <ChevronDown size={17} />
              </summary>
              <p>{answer}</p>
            </details>
          ))}
          {results.length === 0 && (
            <div className="faq-empty">
              <Sprite name="pickaxe" />
              <p>No matching questions found. Try searching “Discord”, “4014”, or “Vision”.</p>
            </div>
          )}
        </div>
      </section>

      {/* 7. CLOSING CALL TO ACTION */}
      <section className="section container">
        <div className="closing">
          <div className="closing-copy">
            <span className="eyebrow">READY WHEN YOU ARE</span>
            <h2>
              Your next adventure
              <br />
              <span>starts here.</span>
            </h2>
            <p>Give your Minecraft server a companion that remembers your players and world.</p>
            <div className="hero-buttons">
              <Link to="/download" className="button primary">
                <Download size={16} />
                Download Xyran
              </Link>
              <a href={product.repo} target="_blank" rel="noreferrer" className="button secondary">
                <Github size={16} />
                Explore GitHub
              </a>
            </div>
          </div>

          <div className="closing-art">
            <Mascot mood="excited" className="closing-mascot" />
            <img
              src={media.sunsetVista}
              width={1024}
              height={1024}
              loading="lazy"
              alt="Golden-hour sunset voxel lakeside island with spruce forest and stone watchtower"
            />
          </div>
        </div>
      </section>
    </main>
  );
}
