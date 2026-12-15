/**
 * Original pixel art for the simulated game interface. Each sprite is a tiny character grid
 * painted with palette tokens, so the icons stay crisp at any size and need no image files.
 */
const palette: Record<string, string> = {
  r: "var(--px-red)",
  R: "var(--px-red-deep)",
  w: "var(--px-white)",
  k: "var(--px-ink)",
  g: "var(--px-slot-empty)",
  c: "var(--px-cyan)",
  C: "var(--px-cyan-deep)",
  s: "var(--px-wood)",
  S: "var(--px-wood-deep)",
  y: "var(--px-gold)",
  o: "var(--px-orange)",
  m: "var(--px-meat)",
  M: "var(--px-meat-deep)",
  i: "var(--px-iron)",
  e: "var(--px-leaf)",
};
const sprites = {
  heart: [
    ".kk...kk.",
    "krrk.krrk",
    "krwrkrrrk",
    "krrrrrrrk",
    ".krrrrrk.",
    "..krrrk..",
    "...krk...",
    "....k....",
  ],
  heartHalf: [
    ".kk...kk.",
    "krrk.kggk",
    "krwrkgggk",
    "krrrrgggk",
    ".krrrggk.",
    "..krrgk..",
    "...krk...",
    "....k....",
  ],
  heartEmpty: [
    ".kk...kk.",
    "kggk.kggk",
    "kgggkgggk",
    "kgggggggk",
    ".kgggggk.",
    "..kgggk..",
    "...kgk...",
    "....k....",
  ],
  food: [
    ".....kkk.",
    "....kmmmk",
    "...kmmMmk",
    "...kmMmmk",
    "..kwmmmk.",
    ".kwwkkk..",
    "kwkwk....",
    ".k.k.....",
  ],
  foodEmpty: [
    ".....kkk.",
    "....kgggk",
    "...kggggk",
    "...kggggk",
    "..kggggk.",
    ".kggkkk..",
    "kgkgk....",
    ".k.k.....",
  ],
  diamond: [
    "..kkkk..",
    ".kcwcck.",
    "kcwccCCk",
    "kcccCCCk",
    "kccCCCCk",
    ".kcCCCk.",
    "..kCCk..",
    "...kk...",
  ],
  pickaxe: [
    ".kkkkk..",
    "kcccccsk",
    ".kkkcskk",
    "...kskck",
    "..ksk.kc",
    ".ksk..kc",
    "ksk....k",
    "kk......",
  ],
  sword: [
    "......kk",
    ".....kik",
    "....kiik",
    "k..kiik.",
    "kskiik..",
    ".ksik...",
    "ksksk...",
    "kk.kk...",
  ],
  bread: [
    "........",
    "..kkkk..",
    ".koooyk.",
    "kooyoook",
    "koooooSk",
    ".kSSSSk.",
    "..kkkk..",
    "........",
  ],
  torch: [
    "...kk...",
    "..kyyk..",
    "..kowk..",
    "..kyyk..",
    "..kssk..",
    "..kssk..",
    "..kssk..",
    "..kkkk..",
  ],
  log: [
    "kkkkkkkk",
    "ksSssSsk",
    "ksSsSssk",
    "kSssSsSk",
    "ksSssSsk",
    "ksSsSssk",
    "kSssSsSk",
    "kkkkkkkk",
  ],
  helmet: [
    "........",
    ".kkkkkk.",
    "kcccccck",
    "kcCccCck",
    "kck..kck",
    "kck..kck",
    ".k....k.",
    "........",
  ],
  sapling: [
    "...kk...",
    "..keek..",
    ".keeeek.",
    ".keeeek.",
    "..keek..",
    "...ks...",
    "...ks...",
    "..kkkk..",
  ],
} as const;
export type SpriteName = keyof typeof sprites;

export function Sprite({
  name,
  className = "",
  label,
}: {
  name: SpriteName;
  className?: string;
  label?: string;
}) {
  const rows = sprites[name];
  const width = rows[0]?.length ?? 8;
  return (
    <svg
      className={`sprite ${className}`}
      viewBox={`0 0 ${width} ${rows.length}`}
      shapeRendering="crispEdges"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      {rows.flatMap((row, y) =>
        [...row].map((cell, x) =>
          cell === "." ? null : (
            <rect
              key={`${x}-${y}`}
              x={x}
              y={y}
              width={1.02}
              height={1.02}
              fill={palette[cell] ?? "none"}
            />
          ),
        ),
      )}
    </svg>
  );
}

/** Ten-slot row such as hearts or hunger. `value` counts whole icons; .5 adds a half icon. */
export function StatRow({
  kind,
  value,
  label,
}: {
  kind: "health" | "hunger";
  value: number;
  label: string;
}) {
  const full = Math.floor(value);
  const half = value - full >= 0.5;
  return (
    <div className={`stat-row stat-${kind}`} role="img" aria-label={label}>
      {Array.from({ length: 10 }, (_, i) => {
        const name: SpriteName =
          kind === "health"
            ? i < full
              ? "heart"
              : i === full && half
                ? "heartHalf"
                : "heartEmpty"
            : i < Math.ceil(value)
              ? "food"
              : "foodEmpty";
        return <Sprite key={i} name={name} />;
      })}
    </div>
  );
}

export type Slot = { item: SpriteName; count?: number; name: string } | null;
export const hotbarItems: Slot[] = [
  { item: "sword", name: "Iron sword" },
  { item: "pickaxe", name: "Diamond pickaxe" },
  { item: "diamond", count: 12, name: "Diamonds" },
  { item: "bread", count: 5, name: "Bread" },
  { item: "torch", count: 32, name: "Torches" },
  { item: "log", count: 64, name: "Oak logs" },
  null,
  null,
  null,
];

export function Hotbar({
  selected = 0,
  slots = hotbarItems,
}: {
  selected?: number;
  slots?: Slot[];
}) {
  return (
    <div
      className="hotbar"
      role="img"
      aria-label={`Hotbar. Selected: ${slots[selected]?.name ?? "empty slot"}`}
    >
      {slots.map((slot, i) => (
        <span key={i} className={i === selected ? "slot is-selected" : "slot"}>
          {slot && <Sprite name={slot.item} />}
          {slot?.count && <b>{slot.count}</b>}
        </span>
      ))}
    </div>
  );
}

export function XpBar({ level, progress = 0.62 }: { level: number; progress?: number }) {
  return (
    <div className="xp" role="img" aria-label={`Experience level ${level}`}>
      <b>{level}</b>
      <span>
        <i style={{ width: `${progress * 100}%` }} />
      </span>
    </div>
  );
}
