import { useEffect, useState } from "react";
import { formatTime } from "../lib/format";
import { LEVELS } from "../lib/risk";

const LAST_HOUR = 48;
const PLAY_STEP_MS = 350;

interface Props {
  start: string;
  hour: number;
  visible: boolean;
  onHour: (update: (hour: number) => number) => void;
  onVisible: (visible: boolean) => void;
}

export function HeatControls({ start, hour, visible, onHour, onVisible }: Props) {
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => onHour((h) => (h + 1) % (LAST_HOUR + 1)), PLAY_STEP_MS);
    return () => window.clearInterval(timer);
  }, [playing, onHour]);

  const moment = new Date(new Date(start).getTime() + hour * 3_600_000);
  return (
    <div className="heat-controls">
      <div className="heat-head">
        <label>
          <input type="checkbox" checked={visible} onChange={(e) => onVisible(e.target.checked)} />
          Weather heatmap
        </label>
        <output>+{hour} h, {formatTime(moment)}</output>
      </div>
      <div className="heat-row">
        <button type="button" onClick={() => setPlaying((p) => !p)} disabled={!visible}>
          {playing && visible ? "Pause" : "Play"}
        </button>
        <input type="range" min={0} max={LAST_HOUR} value={hour} disabled={!visible}
          aria-label="Forecast hour after departure"
          onChange={(e) => {
            setPlaying(false);
            onHour(() => Number(e.target.value));
          }} />
      </div>
      <ul className="legend" aria-label="Risk colours">
        <li><i className="calm" />Calm corridor</li>
        {LEVELS.map((level) => (
          <li key={level.name}><i style={{ background: level.color }} />{level.name}</li>
        ))}
      </ul>
    </div>
  );
}
