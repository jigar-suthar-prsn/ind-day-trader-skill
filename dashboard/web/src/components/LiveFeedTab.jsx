import { useState } from 'react';
import { Btn, Card, Pill, inr } from './ui';

export default function LiveFeedTab({
  state,
  feed,
  universe,
  loading,
  auto,
  onToggleAuto,
  onFetchFeed,
}) {
  const [query, setQuery] = useState('');
  const [onlyHits, setOnlyHits] = useState(true);
  const unis = state.universes || [];
  const allRows = feed?.rows || [];
  const rows = allRows.filter((r) => {
    if (onlyHits && !(r.setups && r.setups.length)) return false;
    if (query.trim() && !r.symbol.toLowerCase().includes(query.trim().toLowerCase())) return false;
    return true;
  });
  const gainers = allRows.filter((r) => r.pct > 0).length;
  const losers = allRows.filter((r) => r.pct < 0).length;
  const hitsCnt = allRows.filter((r) => r.setups && r.setups.length).length;

  return (
    <Card
      title={
        <div className="flex flex-wrap items-center gap-2.5">
          <span>Live Universe Feed</span>
          <div className="inline-flex items-center gap-1 p-0.5 rounded-lg bg-[var(--muted)] border border-[var(--border)]">
            {unis.map((u) => (
              <button
                key={u.name}
                onClick={() => onFetchFeed(u.name)}
                className={`cursor-pointer px-2.5 py-1 rounded-md text-xs font-semibold mono transition ${
                  u.name === universe
                    ? 'bg-[var(--card)] text-[var(--fg)] shadow-xs border border-[var(--border-hi)]'
                    : 'text-[var(--muted-fg)] hover:text-[var(--fg)] border border-transparent'
                }`}
              >
                {u.name.replace('.txt', '')} ({u.count})
              </button>
            ))}
          </div>
          <Btn variant="primary" disabled={loading} onClick={() => onFetchFeed(universe)}>
            {loading ? 'Fetching...' : 'Fetch Live Feed'}
          </Btn>
          <Btn
            onClick={() => setOnlyHits((v) => !v)}
            className={`rounded-full text-xs py-1 ${onlyHits ? '!bg-[var(--blue-dim)] !text-[var(--blue)] !border-[color:rgba(56,189,248,0.48)]' : ''}`}
          >
            Setup hits only ({hitsCnt})
          </Btn>
          <Btn
            onClick={onToggleAuto}
            className={`rounded-full text-xs py-1 ${auto ? '!bg-[var(--blue-dim)] !text-[var(--blue)] !border-[color:rgba(56,189,248,0.48)]' : ''}`}
          >
            Auto 30s: {auto ? 'ON' : 'OFF'}
          </Btn>
        </div>
      }
      right={
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter symbol..."
          className="bg-[var(--muted)] text-[var(--fg)] border border-[var(--border)] rounded-lg px-2.5 py-1 text-xs w-44"
        />
      }
    >
      {feed && (
        <div className="flex flex-wrap items-center gap-2 mb-3">
          <Pill tone="blue" className="mono">{feed.live_count}/{feed.total} quotes</Pill>
          <Pill tone="green" className="mono">{gainers} up</Pill>
          <Pill tone="red" className="mono">{losers} down</Pill>
          <span className="text-xs text-[var(--muted-fg)] mono">Updated: {feed.fetched_at_ist}</span>
        </div>
      )}
      {rows.length ? (
        <div className="overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                <th className="py-2 pr-3">#</th>
                <th className="py-2 pr-3">Symbol</th>
                <th className="py-2 pr-3">Price</th>
                <th className="py-2 pr-3">Prev Close</th>
                <th className="py-2 pr-3">Change</th>
                <th className="py-2 pr-3">% Move</th>
                <th className="py-2">Watchlist Setups</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]/40">
              {rows.map((r, i) => (
                <tr key={r.symbol}>
                  <td className="py-2 pr-3 mono text-[var(--muted-fg)]">{i + 1}</td>
                  <td className="py-2 pr-3 mono font-bold">{r.symbol}</td>
                  <td className="py-2 pr-3 mono">{inr(r.price)}</td>
                  <td className="py-2 pr-3 mono">{inr(r.prev_close)}</td>
                  <td
                    className="py-2 pr-3 mono"
                    style={{ color: r.change > 0 ? 'var(--green)' : r.change < 0 ? 'var(--red)' : 'var(--muted-fg)' }}
                  >
                    {r.change == null ? '—' : `${r.change >= 0 ? '+' : ''}${inr(r.change)}`}
                  </td>
                  <td className="py-2 pr-3">
                    {r.pct == null ? '—' : (
                      <Pill tone={r.pct >= 0 ? 'green' : 'red'} className="mono">
                        {r.pct >= 0 ? '+' : ''}{r.pct.toFixed(2)}%
                      </Pill>
                    )}
                  </td>
                  <td className="py-2">
                    {(r.setups || []).length ? (
                      <div className="flex flex-wrap gap-1">
                        {r.setups.map((s) => <Pill key={s} tone="blue">{s}</Pill>)}
                      </div>
                    ) : (
                      <span className="text-[var(--muted-fg)]">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="text-sm text-[var(--muted-fg)] py-4">
          {loading ? 'Fetching live quotes from Yahoo Finance...' : 'No stocks match filter.'}
        </div>
      )}
    </Card>
  );
}
