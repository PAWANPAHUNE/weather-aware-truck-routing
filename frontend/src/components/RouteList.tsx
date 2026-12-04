import { formatDuration, formatMiles, formatTime } from "../lib/format";
import { explainChoice, LEVELS } from "../lib/risk";
import type { Plan, Route } from "../lib/types";
import { StripMap } from "./StripMap";

interface Props {
  plan: Plan;
  selectedId: string;
  onSelect: (id: string) => void;
}

function MilesByLevel({ route }: { route: Route }) {
  return (
    <span className="levels">
      {LEVELS.map((level, i) =>
        route.miles_by_level[i] > 0 ? (
          <span key={level.name}>
            <i style={{ background: level.color }} />
            {level.name} {formatMiles(route.miles_by_level[i])}
          </span>
        ) : null,
      )}
    </span>
  );
}

export function RouteList({ plan, selectedId, onSelect }: Props) {
  return (
    <section aria-label="Routes">
      <p className="verdict">
        <strong>Take route {plan.recommended_id}.</strong> {explainChoice(plan)}
      </p>
      {plan.warnings.map((warning) => (
        <p key={warning} className="warning">{warning}</p>
      ))}
      <ul className="routes">
        {plan.routes.map((route) => (
          <li key={route.id}>
            <button type="button" aria-pressed={route.id === selectedId} onClick={() => onSelect(route.id)}>
              <span className="route-head">
                <b>Route {route.id}</b>
                {route.id === plan.recommended_id && <em>Recommended</em>}
                <span>{formatDuration(route.duration_s)}, {formatMiles(route.distance_miles)}</span>
              </span>
              <StripMap checkpoints={route.checkpoints} />
              <MilesByLevel route={route} />
              <span className="arrival">
                Arrives {formatTime(route.arrival)}. Average risk {route.average_risk.toFixed(2)} of 4.
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
