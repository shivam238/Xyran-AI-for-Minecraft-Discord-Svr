export type MascotMood = "greeting" | "thinking" | "excited" | "guide" | "vision" | "sleeping";

/** The Xyran mascot. One body everywhere; only the face changes with the mood. */
export function Mascot({
  className = "",
  mood = "greeting",
}: {
  className?: string;
  mood?: MascotMood;
}) {
  return (
    <svg
      className={`mascot mascot-${mood} ${className}`}
      viewBox="0 0 80 72"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M17 22 40 10 64 22v32L40 66 17 54Z"
        fill="var(--mascot-shell)"
        stroke="var(--primary)"
        strokeWidth="2"
      />
      <path d="m40 10 24 12-24 12-23-12Z" fill="var(--secondary)" />
      <rect x="22" y="30" width="35" height="24" rx="8" fill="var(--game)" />
      <rect x="9" y="31" width="9" height="16" rx="4" fill="var(--primary)" />
      <rect x="63" y="31" width="9" height="16" rx="4" fill="var(--primary)" />
      {mood === "greeting" && (
        <>
          <g className="mascot-eyes" fill="var(--cyan)">
            <rect x="30" y="35" width="5" height="11" rx="2.5" />
            <rect x="44" y="35" width="5" height="11" rx="2.5" />
          </g>
          <path
            d="M35.5 49.5q4 2.4 8 0"
            stroke="var(--cyan)"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </>
      )}
      {mood === "guide" && (
        <>
          <g className="mascot-eyes" fill="var(--cyan)">
            <rect x="33" y="35" width="5" height="11" rx="2.5" />
            <rect x="47" y="35" width="5" height="11" rx="2.5" />
          </g>
          <path
            d="M38.5 49.5q4 2.4 8 0"
            stroke="var(--cyan)"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </>
      )}
      {mood === "thinking" && (
        <>
          <g fill="var(--cyan)">
            <rect x="32" y="34" width="5" height="8" rx="2.5" />
            <rect x="46" y="34" width="5" height="8" rx="2.5" />
          </g>
          <path d="M36 49h7" stroke="var(--cyan)" strokeWidth="1.8" strokeLinecap="round" />
          <g className="mascot-dots" fill="var(--primary)">
            <circle cx="66" cy="15" r="2" />
            <circle cx="71" cy="9" r="2.6" />
            <circle cx="76" cy="3.5" r="3" />
          </g>
        </>
      )}
      {mood === "excited" && (
        <>
          <g stroke="var(--cyan)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
            <path d="m28.5 43 4-6 4 6" />
            <path d="m42.5 43 4-6 4 6" />
          </g>
          <path d="M35 47.5q4.5 4 9 0Z" fill="var(--cyan)" />
          <path
            className="mascot-spark"
            d="m70 4 1.6 4.4L76 10l-4.4 1.6L70 16l-1.6-4.4L64 10l4.4-1.6Z"
            fill="var(--sun)"
          />
        </>
      )}
      {mood === "vision" && (
        <>
          <rect x="27" y="37" width="25" height="8" rx="4" fill="var(--cyan)" />
          <rect
            className="mascot-scan"
            x="29"
            y="38.5"
            width="5"
            height="5"
            rx="2.5"
            fill="var(--mascot-shell)"
          />
        </>
      )}
      {mood === "sleeping" && (
        <>
          <g stroke="var(--cyan)" strokeWidth="2.4" strokeLinecap="round">
            <path d="M29 42q3.5 2.6 7 0" />
            <path d="M43 42q3.5 2.6 7 0" />
          </g>
          <g
            className="mascot-zzz"
            stroke="var(--primary)"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M62 14h5l-5 6h5" />
            <path d="M70 3h6l-6 7h6" />
          </g>
        </>
      )}
    </svg>
  );
}
