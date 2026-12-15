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
      {/* Floating voxel headset with a two-leaf antenna. */}
      <path fill="var(--primary)" d="M38 18V8h4v10z" />
      <path fill="var(--px-leaf)" d="M38 12h-8V9h-5V3h9v3h4zm4-3V4h4V1h10v5h-6v3z" />
      <path fill="var(--primary)" d="M10 25 40 13l30 12v32L40 70 10 57z" />
      <path fill="var(--mascot-shell)" d="M14 27 40 17l26 10v27L40 65 14 54z" />
      <path fill="var(--cyan)" opacity=".35" d="m14 27 26-10 26 10-26 8zM40 55h26L40 65z" />
      <path fill="var(--game)" d="M21 29h38v3h4v19h-4v4H21v-4h-4V32h4z" />
      <path fill="var(--primary)" d="M3 34h11v18H3zm63 0h11v18H66z" />
      <path fill="var(--cyan)" d="M3 34h6v12H3zm68 0h6v12h-6z" />
      <path fill="var(--sun)" d="M21 45h5v3h-5zm33 0h5v3h-5z" />
      {mood === "greeting" && (
        <>
          <g className="mascot-eyes" fill="var(--cyan)">
            <rect x="30" y="35" width="5" height="11" rx="0.8" />
            <rect x="44" y="35" width="5" height="11" rx="0.8" />
          </g>
          <path d="M36 48v2h8v-2" stroke="var(--cyan)" strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
      {mood === "guide" && (
        <>
          <g className="mascot-eyes" fill="var(--cyan)">
            <rect x="33" y="35" width="5" height="11" rx="0.8" />
            <rect x="47" y="35" width="5" height="11" rx="0.8" />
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
            <rect x="32" y="34" width="5" height="8" rx="0.8" />
            <rect x="46" y="34" width="5" height="8" rx="0.8" />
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
            rx="0.8"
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
