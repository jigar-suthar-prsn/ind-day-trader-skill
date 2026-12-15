import { Card, Pill, inr } from './ui';

export default function RulesTab({ state }) {
  const c = state.config || {};
  const tr = state.trial || {};
  const lr = state.learning || {};
  const syms = Object.entries(lr.symbols || {});

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card className="col-span-12 lg:col-span-6" title="30-Day Mock Trial Rules (INR)">
        <dl className="grid grid-cols-2 gap-y-2 text-sm">
          <dt className="text-[var(--muted-fg)]">Trial Window</dt>
          <dd className="text-right mono m-0">{tr.start_date} → {tr.end_date} ({tr.days}d)</dd>
          <dt className="text-[var(--muted-fg)]">Budget</dt>
          <dd className="text-right mono m-0">{inr(c.budget)}</dd>
          <dt className="text-[var(--muted-fg)]">Max Loss / Trade</dt>
          <dd className="text-right mono m-0">{inr(c.max_loss_per_trade_usd)}</dd>
          <dt className="text-[var(--muted-fg)]">Max Daily Loss</dt>
          <dd className="text-right mono m-0">{inr(c.max_daily_loss_usd)}</dd>
          <dt className="text-[var(--muted-fg)]">Max Trades / Day</dt>
          <dd className="text-right mono m-0">{c.max_trades_per_day}</dd>
          <dt className="text-[var(--muted-fg)]">Min Reward:Risk</dt>
          <dd className="text-right mono m-0">{c.min_reward_risk}</dd>
          <dt className="text-[var(--muted-fg)]">Entry Window (IST)</dt>
          <dd className="text-right mono m-0">{c.no_entries_before} – {c.no_entries_after}</dd>
          <dt className="text-[var(--muted-fg)]">Flat By (IST)</dt>
          <dd className="text-right mono m-0">{c.flat_by}</dd>
        </dl>
      </Card>

      <Card
        className="col-span-12 lg:col-span-6"
        title="Adaptive Learner"
        right={
          <Pill tone={(lr.risk_multiplier || 1) < 1 ? 'amber' : 'green'} className="mono">
            {Math.round((lr.risk_multiplier || 1) * 100)}% Size
          </Pill>
        }
      >
        <dl className="grid grid-cols-2 gap-y-2 text-sm">
          <dt className="text-[var(--muted-fg)]">Status</dt>
          <dd className="text-right m-0">{lr.reason || 'Normal sizing (100%)'}</dd>
          <dt className="text-[var(--muted-fg)]">Global Loss Streak</dt>
          <dd className="text-right mono m-0">{lr.global_loss_streak || 0}</dd>
          <dt className="text-[var(--muted-fg)]">Cooldown Symbols</dt>
          <dd className="text-right mono m-0">
            {(lr.cooldown_symbols || []).length ? lr.cooldown_symbols.join(', ') : 'None'}
          </dd>
        </dl>
        {syms.length ? (
          <div className="overflow-x-auto mt-3">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-1.5 pr-2">Symbol</th>
                  <th className="py-1.5 pr-2">W / L</th>
                  <th className="py-1.5 pr-2">Net P&amp;L</th>
                  <th className="py-1.5 pr-2">Score</th>
                  <th className="py-1.5">Cooldown</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {syms.map(([s, st]) => (
                  <tr key={s}>
                    <td className="py-1.5 pr-2 mono font-bold">{s}</td>
                    <td className="py-1.5 pr-2 mono">{st.wins}W / {st.losses}L</td>
                    <td className="py-1.5 pr-2 mono" style={{ color: st.pnl >= 0 ? 'var(--green)' : 'var(--red)' }}>
                      {st.pnl >= 0 ? '+' : ''}{inr(st.pnl)}
                    </td>
                    <td className="py-1.5 pr-2 mono">{st.score}</td>
                    <td className="py-1.5 mono">{st.cooldown_until || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No closed trades learned from yet.</div>
        )}
      </Card>

      <Card className="col-span-12" title="Mobile App API Contract">
        <p className="text-xs text-[var(--muted-fg)] mt-0 mb-3">
          Point any future mobile app (React Native / Flutter / Android) at these local REST endpoints:
        </p>
        <dl className="grid grid-cols-2 gap-y-2 text-sm">
          <dt className="text-[var(--muted-fg)]">Full Desk State</dt>
          <dd className="text-right mono m-0">GET /api/state</dd>
          <dt className="text-[var(--muted-fg)]">Universe Live Feed / Candles</dt>
          <dd className="text-right mono m-0">GET /api/feed · /api/candles</dd>
          <dt className="text-[var(--muted-fg)]">Daily / ORB / Monitor</dt>
          <dd className="text-right mono m-0">POST /api/run/daily · /api/run/orb · /api/run/monitor</dd>
          <dt className="text-[var(--muted-fg)]">Mock Preview</dt>
          <dd className="text-right mono m-0">POST /api/seed-mock · /api/clear-mock</dd>
        </dl>
      </Card>
    </div>
  );
}
