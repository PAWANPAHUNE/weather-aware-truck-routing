import { LEVELS, stripSegments } from "../lib/risk";
import type { Checkpoint } from "../lib/types";

/** Risk along the trip, left (origin) to right (destination), drawn to scale. */
export function StripMap({ checkpoints }: { checkpoints: Checkpoint[] }) {
  const segments = stripSegments(checkpoints);
  const summary = segments.map((s) => `${LEVELS[s.level].name} ${Math.round(s.share * 100)}%`).join(", ");
  return (
    <span className="strip" role="img" aria-label={`Risk from origin to destination: ${summary}`}>
      {segments.map((s, i) => (
        <span key={i} style={{ flexGrow: s.share, background: LEVELS[s.level].color }} />
      ))}
    </span>
  );
}
