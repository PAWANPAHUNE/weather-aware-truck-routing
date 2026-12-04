import { formatTime } from "../lib/format";
import { describeCause, LEVELS } from "../lib/risk";
import type { Checkpoint, Route } from "../lib/types";

interface Props {
  route: Route;
  onFocus: (checkpoint: Checkpoint) => void;
}

export function CheckpointList({ route, onFocus }: Props) {
  return (
    <section>
      <h2>Checkpoints on route {route.id}</h2>
      <ol className="checkpoints">
        {route.checkpoints.map((c) => (
          <li key={c.mile}>
            <button type="button" onClick={() => onFocus(c)}>
              <i style={{ background: LEVELS[c.level].color }} />
              <span>
                <b>Mile {Math.round(c.mile)}</b> {formatTime(c.eta)}
                <small>{LEVELS[c.level].name}. {describeCause(c)}{c.load_rule ? `. ${c.load_rule}` : ""}</small>
              </span>
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}
