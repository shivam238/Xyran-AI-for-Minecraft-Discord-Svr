import type { ReactNode } from "react";
import { Mascot } from "./brand";

/** One line of in-game chat, in the game's pixel typeface. */
export function GameChatLine({
  name,
  children,
  bot = false,
  tag,
}: {
  name: string;
  children: ReactNode;
  bot?: boolean;
  tag?: string;
}) {
  return (
    <p className={bot ? "game-line is-bot" : "game-line"}>
      {tag && <span className="game-tag">[{tag}] </span>}
      <span className="game-name">{bot ? `[${name}]` : `<${name}>`}</span> {children}
    </p>
  );
}

/** One message in a Discord-style channel preview. */
export function DiscordMessage({
  name,
  time,
  children,
  bot = false,
  hue = "a",
}: {
  name: string;
  time: string;
  children: ReactNode;
  bot?: boolean;
  hue?: "a" | "b" | "relay";
}) {
  return (
    <div className="dc-message">
      {bot && hue !== "relay" ? (
        <span className="dc-avatar dc-avatar-bot">
          <Mascot />
        </span>
      ) : (
        <span className={`dc-avatar dc-avatar-${hue}`} aria-hidden="true">
          {name.charAt(0)}
        </span>
      )}
      <div>
        <strong className={bot ? "dc-name is-bot" : "dc-name"}>
          {name}
          {bot && <span className="dc-app">APP</span>}
          <time>{time}</time>
        </strong>
        <p>{children}</p>
      </div>
    </div>
  );
}

export function TypingDots() {
  return (
    <span className="typing-dots" role="status" aria-label="Xyran is thinking">
      <i />
      <i />
      <i />
    </span>
  );
}
