import { useEffect, useState } from "react";
import { useNavigate, useSearch } from "@tanstack/react-router";
import { motion, AnimatePresence } from "motion/react";
import {
  Brain,
  Check,
  Diamond,
  Heart,
  MessageSquare,
  Moon,
  Pickaxe,
  RotateCcw,
  ScanEye,
  Send,
  ShieldCheck,
  Sparkles,
  WifiOff,
} from "lucide-react";
import { discordScenarios, scenarios, visionDemo } from "../data/product";
import { media } from "../data/media";
import { Mascot, type MascotMood } from "./brand";
import { DiscordMessage, GameChatLine, TypingDots } from "./chat-previews";
import { Hotbar, StatRow, XpBar } from "./pixel";
import { Reveal } from "./reveal";

const discordIcons = [Moon, Brain, Sparkles, Diamond];
const minecraftIcons = [Diamond, Heart, Brain, Pickaxe];

export function Playground() {
  const search = useSearch({ from: "/" });
  const navigate = useNavigate({ from: "/" });
  const mode = ["minecraft", "discord", "vision"].includes(search.mode ?? "")
    ? (search.mode as "minecraft" | "discord" | "vision")
    : "minecraft";
  const index = Math.max(0, Math.min(3, search.scenario ?? 0));
  const mcScenario = scenarios[index]!;
  const dcScenario = discordScenarios[index]!;

  const [consent, setConsent] = useState(false);
  const [replay, setReplay] = useState(0);
  const [typing, setTyping] = useState(false);

  useEffect(() => {
    if (mode === "vision") {
      setTyping(false);
      return;
    }
    setTyping(true);
    const timer = window.setTimeout(() => setTyping(false), 520);
    return () => window.clearTimeout(timer);
  }, [mode, index, replay]);

  const activeMood: MascotMood =
    mode === "vision"
      ? consent
        ? "vision"
        : "greeting"
      : typing
        ? "thinking"
        : mode === "discord" && index === 0
          ? "sleeping"
          : "excited";

  const selectedHotbarSlot = index === 0 ? 2 : index === 3 ? 1 : 0;

  return (
    <section id="demo" className="section playground-section">
      <div className="container">
        <Reveal>
          <div className="section-heading">
            <span className="eyebrow">A LITTLE LESS READING. A LOT MORE PLAYING.</span>
            <h2>
              Don’t just read about it. <span>Try it.</span>
            </h2>
            <p>
              Switch between Minecraft Chat, offline Discord Chat, and permission-gated Player
              Vision.
            </p>
          </div>
        </Reveal>

        <div className="playground">
          <div className="demo-sidebar">
            <span className="mini-label">CHOOSE YOUR WORLD</span>
            {(
              [
                ["minecraft", "Minecraft Chat"],
                ["discord", "Discord Chat"],
                ["vision", "Player Vision"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                className={mode === id ? "mode-button active" : "mode-button"}
                onClick={() => {
                  setConsent(false);
                  navigate({
                    search: (prev) => ({ ...prev, mode: id }),
                    replace: true,
                    resetScroll: false,
                  });
                }}
              >
                {id === "vision" ? <ScanEye size={17} /> : <MessageSquare size={17} />}
                <span>{label}</span>
              </button>
            ))}

            <div className="demo-mascot-card">
              <Mascot mood={activeMood} className="demo-mascot-svg" />
              <span>
                {mode === "vision"
                  ? consent
                    ? "Vision authorized for 1 question"
                    : "Waiting for permission"
                  : typing
                    ? "Xyran is thinking…"
                    : mode === "discord"
                      ? "Discord stays online"
                      : "Watching Oakwood SMP"}
              </span>
            </div>

            <div className="demo-side-bottom">
              <ShieldCheck size={17} />
              <span>
                Simulated demo.
                <br />
                No keys or data sent.
              </span>
            </div>
          </div>

          <div className="demo-main">
            <div className="demo-toolbar">
              <div className="demo-toolbar-title">
                <span className="status-dot" />
                <span>
                  {mode === "discord"
                    ? "# xyran-chat"
                    : mode === "vision"
                      ? "Player Vision (/xyran vision)"
                      : "Oakwood SMP · Paper 26.3"}
                </span>
                <span className="demo-badge">INTERACTIVE DEMO</span>
              </div>
              <button
                type="button"
                className="demo-replay"
                onClick={() => {
                  setConsent(false);
                  setReplay((r) => r + 1);
                }}
                aria-label="Replay demo"
              >
                <RotateCcw size={15} />
                <span>Replay</span>
              </button>
            </div>

            {mode === "vision" ? (
              <div className="vision-demo">
                <img
                  src={media.visionHouse}
                  width={1280}
                  height={720}
                  loading="lazy"
                  alt="Cozy timber survival base awaiting optional Player Vision feedback"
                />
                <span className="vision-frame-label">
                  <ScanEye size={12} />
                  SIMULATED GAME FRAME · !vision yes
                </span>
                {!consent ? (
                  <div className="permission">
                    <Mascot mood="vision" className="permission-mascot" />
                    <h3>Your world. Your permission.</h3>
                    <p>
                      Question queued: <em>“{visionDemo.prompt}”</em> Share this single Minecraft
                      frame?
                    </p>
                    <div className="permission-actions">
                      <button
                        type="button"
                        className="button primary"
                        onClick={() => setConsent(true)}
                      >
                        Allow this frame
                      </button>
                    </div>
                    <p className="small-copy">
                      Stays off by default. No real screen capture happens here.
                    </p>
                  </div>
                ) : (
                  <motion.div
                    initial={{ opacity: 0, y: 12 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="vision-answer"
                  >
                    <Mascot mood="excited" className="vision-answer-mascot" />
                    <div className="vision-answer-copy">
                      <strong>Xyran AI · Single-frame grant active</strong>
                      <p>{visionDemo.response}</p>
                    </div>
                    <button type="button" onClick={() => setConsent(false)}>
                      Revoke permission
                    </button>
                  </motion.div>
                )}
              </div>
            ) : (
              <>
                <div className={`chat-stage ${mode === "discord" ? "discord-stage" : ""}`}>
                  <div className="chat-world" aria-hidden="true" />
                  <div className="stage-top">
                    <span className="game-coordinates">
                      {mode === "discord" ? "DISCORD · SERVER OFFLINE" : "OVERWORLD · 128, 64, −32"}
                    </span>
                    {mode === "discord" && (
                      <span className="offline-note">
                        <WifiOff size={13} />
                        Minecraft is sleeping. Discord keeps talking.
                      </span>
                    )}
                  </div>

                  <AnimatePresence mode="wait">
                    <motion.div
                      key={`${mode}-${index}-${replay}`}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.22 }}
                      className="demo-messages"
                    >
                      {mode === "minecraft" ? (
                        <div className="mc-chat-feed">
                          <GameChatLine name="Steve">{mcScenario.prompt}</GameChatLine>
                          {typing ? (
                            <p className="game-line is-bot">
                              <span className="game-name">[Xyran AI]</span> <TypingDots />
                            </p>
                          ) : (
                            <GameChatLine name="Xyran AI" bot tag="AI">
                              {mcScenario.response}
                            </GameChatLine>
                          )}
                        </div>
                      ) : (
                        <div className="dc-chat-feed">
                          <DiscordMessage name="Steve" time="Today at 8:42 PM" hue="a">
                            {dcScenario.prompt}
                          </DiscordMessage>
                          {typing ? (
                            <DiscordMessage name="Xyran AI" time="typing…" bot>
                              <TypingDots />
                            </DiscordMessage>
                          ) : (
                            <DiscordMessage name="Xyran AI" time="Today at 8:42 PM" bot>
                              {dcScenario.response}
                            </DiscordMessage>
                          )}
                        </div>
                      )}
                    </motion.div>
                  </AnimatePresence>

                  {mode === "minecraft" ? (
                    <div className="mc-hud-strip">
                      <div className="mc-stats-pair">
                        <StatRow kind="health" value={7.5} label="7.5 hearts health" />
                        <StatRow kind="hunger" value={9} label="9 hunger" />
                      </div>
                      <XpBar level={24} progress={0.68} />
                      <Hotbar selected={selectedHotbarSlot} />
                    </div>
                  ) : (
                    <div className="game-hud">
                      <span>
                        <Brain size={14} /> Memory active
                      </span>
                      <span>
                        <MessageSquare size={14} /> Two-bot bridge ready
                      </span>
                      <span>
                        <WifiOff size={14} /> Paper offline
                      </span>
                    </div>
                  )}
                </div>

                <div className="scenario-row">
                  <span>TRY ASKING ABOUT</span>
                  {(mode === "discord" ? discordScenarios : scenarios).map((s, i) => {
                    const Icon = (mode === "discord" ? discordIcons : minecraftIcons)[i]!;
                    return (
                      <button
                        key={s.name}
                        type="button"
                        className={index === i ? "scenario-button selected" : "scenario-button"}
                        onClick={() =>
                          navigate({
                            search: (prev) => ({ ...prev, scenario: i }),
                            replace: true,
                            resetScroll: false,
                          })
                        }
                      >
                        <Icon size={14} />
                        <span>{s.name}</span>
                      </button>
                    );
                  })}
                </div>

                <div className="demo-input" aria-hidden="true">
                  <span>
                    {mode === "discord"
                      ? `Previewing Discord scenario: “${dcScenario.name}”`
                      : `Previewing Minecraft scenario: “${mcScenario.name}”`}
                  </span>
                  <Send size={16} />
                </div>
              </>
            )}
          </div>
        </div>

        <p className="demo-disclaimer">
          <Check size={15} />
          Predefined frontend scenarios matching Xyran AI’s real Hinglish &amp; English behavior. No
          live AI calls or telemetry leaves your browser.
        </p>
      </div>
    </section>
  );
}
