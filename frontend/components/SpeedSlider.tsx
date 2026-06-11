"use client";

const MIN = 0.5;
const MAX = 2.0;

export function SpeedSlider({
  value,
  onChange,
}: {
  value: number;
  onChange: (speed: number) => void;
}) {
  const percent = ((value - MIN) / (MAX - MIN)) * 100;

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <label htmlFor="speed" className="text-sm text-stone-400">
          Vitesse
        </label>
        <span className="rounded-md border border-coal-800 bg-coal-900 px-2 py-0.5 font-mono text-xs text-ember-400">
          {value.toFixed(2)}×
        </span>
      </div>
      <input
        id="speed"
        type="range"
        min={MIN}
        max={MAX}
        step={0.05}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
        style={{ backgroundSize: `${percent}% 100%` }}
      />
      <div className="mt-1 flex justify-between font-mono text-[10px] text-stone-600">
        <span>0.5×</span>
        <span>1×</span>
        <span>1.5×</span>
        <span>2×</span>
      </div>
    </div>
  );
}
