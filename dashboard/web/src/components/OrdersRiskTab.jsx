import { Btn, Card, Pill, inr } from './ui';

export default function OrdersRiskTab({
  state,
  posLoading,
  posAuto,
  onTogglePosAuto,
  onRefreshPositions,
}) {
  const positions = (state.portfolio || {}).positions || [];
  const orders = (state.orders || {}).orders || [];
  const risk = (state.risk || {}).results || [];
  const broker = (state.broker || {}).orders || [];
  const closed = (state.paper_pnl || {}).trades || [];
  const openPnl = positions.reduce((acc, p) => acc + (p.unrealized_pnl || 0), 0);
  const hasLive = positions.some((p) => p.current_price != null);

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card
        className="col-span-12"
        title="Open Paper Positions"
        right={
          <div className="flex flex-wrap items-center gap-2">
            <span className="mono text-xs text-[var(--muted-fg)]">{positions.length} active</span>
            {hasLive && (
              <Pill tone={openPnl >= 0 ? 'green' : 'red'} className="mono">
                Unrealized: {openPnl >= 0 ? '+' : ''}{inr(openPnl)}
              </Pill>
            )}
            <Btn variant="primary" disabled={posLoading || !positions.length} onClick={onRefreshPositions}>
              {posLoading ? 'Fetching...' : 'Fetch Live Feed'}
            </Btn>
            <Btn
              onClick={onTogglePosAuto}
              className={`rounded-full text-xs py-1 ${posAuto ? '!bg-[var(--blue-dim)] !text-[var(--blue)] !border-[color:rgba(56,189,248,0.48)]' : ''}`}
            >
              Auto 30s: {posAuto ? 'ON' : 'OFF'}
            </Btn>
          </div>
        }
      >
        {positions.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3">Qty</th>
                  <th className="py-2 pr-3">Bought @</th>
                  <th className="py-2 pr-3">Current</th>
                  <th className="py-2 pr-3">Gain / Loss</th>
                  <th className="py-2">Opened</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {positions.map((p) => {
                  const sym = p.ticker || p.symbol;
                  return (
                    <tr key={sym}>
                      <td className="py-2.5 pr-3 mono font-bold">{sym}</td>
                      <td className="py-2.5 pr-3 mono">{p.shares ?? p.qty}</td>
                      <td className="py-2.5 pr-3 mono">{inr(p.avg_price ?? p.entry)}</td>
                      <td className="py-2.5 pr-3 mono">{inr(p.current_price)}</td>
                      <td
                        className="py-2.5 pr-3 mono"
                        style={{ color: p.unrealized_pnl > 0 ? 'var(--green)' : p.unrealized_pnl < 0 ? 'var(--red)' : 'var(--muted-fg)' }}
                      >
                        {p.unrealized_pnl == null ? '—' : (
                          <span className="inline-flex items-center gap-1.5">
                            {p.unrealized_pnl >= 0 ? '+' : ''}{inr(p.unrealized_pnl)}
                            <Pill tone={p.unrealized_pct >= 0 ? 'green' : 'red'}>
                              {p.unrealized_pct >= 0 ? '+' : ''}{p.unrealized_pct}%
                            </Pill>
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 mono">{p.opened_at || p.date || '—'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No open paper positions right now.</div>
        )}
      </Card>

      <Card
        className="col-span-12"
        title="Closed Paper Trades (30-Day Eval)"
        right={<span className="mono text-xs text-[var(--muted-fg)]">{closed.length} closed</span>}
      >
        {closed.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-2 pr-3">Date</th>
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3">Entry / Exit</th>
                  <th className="py-2 pr-3">P&amp;L</th>
                  <th className="py-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {closed.map((t, i) => (
                  <tr key={i}>
                    <td className="py-2.5 pr-3 mono">{t.date} {t.at}</td>
                    <td className="py-2.5 pr-3 mono"><strong>{t.symbol}</strong> ({t.qty})</td>
                    <td className="py-2.5 pr-3 mono">{inr(t.entry)} → {inr(t.exit)}</td>
                    <td className="py-2.5 pr-3 mono" style={{ color: t.pnl >= 0 ? 'var(--green)' : 'var(--red)' }}>
                      {t.pnl >= 0 ? '+' : ''}{inr(t.pnl)}
                    </td>
                    <td className="py-2.5">{t.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No closed paper trades yet.</div>
        )}
      </Card>

      <Card className="col-span-12 lg:col-span-6" title="Proposed Bracket Orders">
        {orders.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3">Qty</th>
                  <th className="py-2 pr-3">Entry</th>
                  <th className="py-2 pr-3">Stop / Target</th>
                  <th className="py-2">Max Loss</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {orders.map((o, i) => (
                  <tr key={i}>
                    <td className="py-2 pr-3 mono font-bold">{o.symbol}</td>
                    <td className="py-2 pr-3 mono">{o.qty}</td>
                    <td className="py-2 pr-3 mono">{inr((o.plan || {}).entry)}</td>
                    <td className="py-2 pr-3 mono">{inr(o.stop_loss_stop_price)} / {inr(o.take_profit_limit_price)}</td>
                    <td className="py-2 mono">{inr((o.plan || {}).max_loss)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No proposed orders.</div>
        )}
      </Card>

      <Card className="col-span-12 lg:col-span-6" title="Risk Manager Verdicts">
        {risk.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-2 pr-3">#</th>
                  <th className="py-2 pr-3">Order</th>
                  <th className="py-2 pr-3">Verdict</th>
                  <th className="py-2">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {risk.map((r) => (
                  <tr key={r.index}>
                    <td className="py-2 pr-3 mono">{r.index}</td>
                    <td className="py-2 pr-3 mono">{r.side} {r.symbol} ({r.amount})</td>
                    <td className="py-2 pr-3"><Pill tone={r.verdict === 'PASS' ? 'green' : 'red'}>{r.verdict}</Pill></td>
                    <td className="py-2">{(r.reasons || []).join('; ') || 'Passed all rules'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No risk checks recorded yet.</div>
        )}
      </Card>

      <Card className="col-span-12" title="Paper Fill Log">
        {broker.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-2 pr-3">Time</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Order</th>
                  <th className="py-2">Max Loss</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {broker.map((b, i) => (
                  <tr key={i}>
                    <td className="py-2 pr-3 mono">{b.at}</td>
                    <td className="py-2 pr-3"><Pill tone="blue">{b.status}</Pill></td>
                    <td className="py-2 pr-3 mono">{b.plain}</td>
                    <td className="py-2 mono">{inr(b.max_loss)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No fills logged yet.</div>
        )}
      </Card>
    </div>
  );
}
