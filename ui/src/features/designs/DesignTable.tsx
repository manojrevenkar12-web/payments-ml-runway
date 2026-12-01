import type { Design } from "../../data/types";
import { eur, pct } from "../../data/format";

export function DesignTable({ designs }: { designs: Design[] }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Design</th>
            <th className="num">Fraud let through</th>
            <th className="num">Good payments declined</th>
            <th className="num">Fraud caught</th>
            <th className="num">Decline rate</th>
            <th className="num">Promoted</th>
            <th className="num">Worse than production</th>
            <th className="num">Days of skewed features</th>
            <th className="num">Weeks to production</th>
          </tr>
        </thead>
        <tbody>
          {designs.map((d) => (
            <tr key={d.name} className={d.name === "PLATFORM" ? "is-runway" : undefined}>
              <td>{d.label}</td>
              <td className="num">{eur(d.fraud_loss)}</td>
              <td className="num">{eur(d.false_decline)}</td>
              <td className="num">{pct(d.recall)}</td>
              <td className="num">{pct(d.decline_rate, 2)}</td>
              <td className="num">{d.promoted.toFixed(1)}</td>
              <td className="num">{d.bad_promoted.toFixed(1)}</td>
              <td className="num">{d.skew_days.toFixed(0)}</td>
              <td className="num">{d.weeks_to_prod == null ? "—" : d.weeks_to_prod.toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
