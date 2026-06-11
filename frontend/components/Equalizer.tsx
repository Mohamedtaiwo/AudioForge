/** Barres d'égaliseur décoratives — animées pendant la lecture. */

const BARS = [0.0, 0.15, 0.3, 0.1, 0.25];

export function Equalizer({ active, className = "" }: { active: boolean; className?: string }) {
  return (
    <span
      className={`flex h-4 items-end gap-[3px] ${active ? "" : "eq-paused"} ${className}`}
      aria-hidden
    >
      {BARS.map((delay, index) => (
        <span
          key={index}
          className="eq-bar w-[3px] rounded-full bg-gradient-to-t from-ember-600 to-ember-300"
          style={{ height: "100%", animationDelay: `${delay}s` }}
        />
      ))}
    </span>
  );
}
