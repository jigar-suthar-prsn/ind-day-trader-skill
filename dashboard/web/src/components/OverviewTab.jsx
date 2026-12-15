import { Card, Pill, inr } from './ui';

export default function OverviewTab({ state }) {
  const wl = state.watchlist || {};
  const hits = wl.hits || [];
  const plan = state.plan;
  const entry = state.entry;
  const tm = state.timemachine;

  let tmHead = null;
  let tmBody = <div className="text-sm text-[var(--muted-fg)] py-3">No Time Machine replay yet.</div>;
  if (tm && tm.mc) {
    const mc = tm.mc;
    const tp = tm.plan || {};
    const pt = (mc.p_target * 100).toFixed(1);
    const ps = (mc.p_stop * 100).toFixed(1);
    const pn = (mc.p_neither * 100).toFixed(1);
    const rMult = Number(tp.target_r || 2);
    const bePct = (100 / (1 + rMult)).toFixed(1);
    const resTotal = mc.p_target + mc.p_stop;
    const winShare = resTotal > 0 ? ((mc.p_target / resTotal) * 100).toFixed(1) : '0.0';
    const hasEdge = Number(winShare) >= Number(bePct) && mc.avg_R > 0;

    tmHead = (
      <div className="flex flex-wrap gap-2">
        {tp.symbol && <Pill tone="blue" className="mono">{tp.symbol}</Pill>}
        <Pill tone={hasEdge ? 'green' : 'amber'} className="mono">
          {hasEdge ? 'Positive Edge' : 'Below Breakeven'} ({winShare}% vs {bePct}% min)
        </Pill>
      </div>
    );
    tmBody = (
      <>
        {tp.symbol && (
          <div className="text-xs text-[var(--muted-fg)] mono mb-2">
            Plan: <strong>{tp.symbol}</strong> · Entry {inr(tp.entry)} · Stop {inr(tp.stop)} · Target {inr(tp.target)} ({rMult}R)
          </div>
        )}
        <p className="font-semibold text-sm m-0 mb-2">{tm.verdict}</p>
        <div className="flex h-2.5 rounded-full overflow-hidden bg-[var(--muted)] my-2.5">
          <div style={{ width: `${pt}%`, background: 'var(--green)' }} />
          <div style={{ width: `${ps}%`, background: 'var(--red)' }} />
          <div style={{ width: `${pn}%`, background: '#475569' }} />
        </div>
        <dl className="grid grid-cols-2 gap-y-2 text-sm">
          <dt className="text-[var(--muted-fg)]">Target First (Resolved: {winShare}% vs {bePct}% breakeven)</dt>
          <dd className="text-right mono m-0 text-[var(--green)]">{pt}%</dd>
          <dt className="text-[var(--muted-fg)]">Stop First</dt>
          <dd className="text-right mono m-0 text-[var(--red)]">{ps}%</dd>
          <dt className="text-[var(--muted-fg)]">Neither by {mc.until} IST</dt>
          <dd className="text-right mono m-0">{pn}%</dd>
          <dt className="text-[var(--muted-fg)]">Average R ({mc.replays} replays)</dt>
          <dd className="text-right mono m-0" style={{ color: mc.avg_R >= 0 ? 'var(--green)' : 'var(--red)' }}>
            {mc.avg_R >= 0 ? '+' : ''}{mc.avg_R}R
          </dd>
          <dt className="text-[var(--muted-fg)]">History ({(tm.history || {}).sessions || 0} sessions)</dt>
          <dd className="text-right mono m-0">{(tm.history || {}).triggered || 0} trades</dd>
        </dl>
      </>
    );
  }

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card
        className="col-span-12 lg:col-span-7"
        title="Scanner Watchlist"
        right={<span className="mono text-xs text-[var(--muted-fg)]">{wl.as_of || ''}</span>}
      >
        {hits.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3">Setups</th>
                  <th className="py-2 pr-3">Price</th>
                  <th className="py-2 pr-3">Time</th>
                  <th className="py-2">OR Range</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {hits.slice(0, 15).map((h) => (
                  <tr key={h.symbol}>
                    <td className="py-2.5 pr-3 mono font-bold">{h.symbol}</td>
                    <td className="py-2.5 pr-3">
                      <div className="flex flex-wrap gap-1">
                        {(h.setups || []).map((s) => <Pill key={s} tone="blue">{s}</Pill>)}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3 mono">{inr(h.price)}</td>
                    <td className="py-2.5 pr-3 mono">{h.at || h.close_date || '—'}</td>
                    <td className="py-2.5 mono">{h.or_low != null ? `${inr(h.or_low)} – ${inr(h.or_high)}` : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No watchlist yet. Click Run Daily Scan or Mock Preview.</div>
        )}
      </Card>

      <Card className="col-span-12 lg:col-span-5" title="Active Plan & Exit">
        {plan ? (
          <>
            <div className="h-2 rounded-full bg-gradient-to-r from-[var(--red)] via-[var(--amber)] to-[var(--green)] opacity-80 mb-3" />
            <dl className="grid grid-cols-2 gap-y-2 text-sm">
              <dt className="text-[var(--muted-fg)]">Symbol</dt>
              <dd className="text-right mono m-0"><strong>{plan.symbol}</strong> ({plan.setup})</dd>
              <dt className="text-[var(--muted-fg)]">Entry ({plan.entry_time || 'level'})</dt>
              <dd className="text-right mono m-0">{inr(plan.entry)}</dd>
              <dt className="text-[var(--muted-fg)]">Stop-Loss ({plan.stop_rule})</dt>
              <dd className="text-right mono m-0 text-[var(--red)]">{inr(plan.stop)}</dd>
              <dt className="text-[var(--muted-fg)]">Target ({plan.target_r}R)</dt>
              <dd className="text-right mono m-0 text-[var(--green)]">{inr(plan.target)}</dd>
              <dt className="text-[var(--muted-fg)]">Risk / Share</dt>
              <dd className="text-right mono m-0">{inr(plan.risk_per_share)}</dd>
              <dt className="text-[var(--muted-fg)]">Flat By</dt>
              <dd className="text-right mono m-0">{plan.flat_by} IST</dd>
            </dl>
          </>
        ) : entry ? (
          <div className="text-sm text-[var(--muted-fg)] py-3">Entry {entry.symbol}: {entry.status} ({entry.reason || ''}).</div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No active entry or exit plan yet.</div>
        )}
      </Card>

      <Card className="col-span-12" title="Time Machine Simulation" right={tmHead}>
        {tmBody}
      </Card>
    </div>
  );
}
