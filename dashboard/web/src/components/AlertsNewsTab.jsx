import { useState } from 'react';
import { Card, Pill, inr } from './ui';

export default function AlertsNewsTab({ state }) {
  const [query, setQuery] = useState('');
  const rules = (state.alerts || {}).rules || [];
  const rung = (state.alerts_state || {}).rung || {};
  const newsState = state.news || {};
  const seen = Object.keys(newsState.seen || {});
  const q = query.trim().toLowerCase();
  const items = (newsState.latest_items || []).filter(
    (it) => !q || (it.ticker || '').toLowerCase().includes(q) || (it.title || '').toLowerCase().includes(q),
  );
  const movesMap = {};
  (newsState.latest_moves || []).forEach((m) => { movesMap[m.ticker] = m; });
  const byTicker = {};
  items.forEach((it) => {
    const t = it.ticker || 'MARKET';
    (byTicker[t] = byTicker[t] || []).push(it);
  });
  const tickers = Object.keys(byTicker).sort();

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card className="col-span-12 lg:col-span-5" title="Price & Time Alerts">
        {rules.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-2 pr-2">ID</th>
                  <th className="py-2 pr-2">Symbol</th>
                  <th className="py-2 pr-2">Type</th>
                  <th className="py-2 pr-2">Trigger</th>
                  <th className="py-2">State</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {rules.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2 pr-2 mono text-xs">{r.id}</td>
                    <td className="py-2 pr-2 mono text-xs">{r.symbol || 'NSE'}</td>
                    <td className="py-2 pr-2 text-xs">{r.type}</td>
                    <td className="py-2 pr-2 mono text-xs">{r.price != null ? inr(r.price) : r.at || '09:15 IST'}</td>
                    <td className="py-2"><Pill tone={rung[r.id] ? 'green' : 'neutral'}>{rung[r.id] ? 'Rung' : 'Armed'}</Pill></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">No alert rules configured.</div>
        )}
      </Card>

      <Card
        className="col-span-12 lg:col-span-7"
        title="News Monitor (Stock-wise)"
        right={
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter ticker or headline..."
            className="bg-[var(--muted)] text-[var(--fg)] border border-[var(--border)] rounded-lg px-2.5 py-1 text-xs w-48"
          />
        }
      >
        {tickers.length ? (
          <div className="space-y-4">
            {tickers.map((t) => {
              const mv = movesMap[t];
              return (
                <div key={t}>
                  <div className="flex items-center gap-2 mb-1.5">
                    <strong className="mono text-sm">{t}</strong>
                    {mv && <Pill tone={mv.pct >= 0 ? 'green' : 'red'}>{mv.pct >= 0 ? '+' : ''}{mv.pct.toFixed(2)}%</Pill>}
                    <span className="text-xs text-[var(--muted-fg)]">{byTicker[t].length} item(s)</span>
                  </div>
                  <table className="w-full text-xs border-collapse">
                    <tbody className="divide-y divide-[var(--border)]/40">
                      {byTicker[t].slice(0, 8).map((it, idx) => {
                        const ts = it.time
                          ? new Date(it.time).toLocaleString('en-IN', {
                              timeZone: 'Asia/Kolkata',
                              month: 'short',
                              day: '2-digit',
                              hour: '2-digit',
                              minute: '2-digit',
                              hour12: false,
                            })
                          : '';
                        return (
                          <tr key={idx}>
                            <td className="py-1.5 pr-2 mono whitespace-nowrap text-[var(--muted-fg)]">{ts}</td>
                            <td className="py-1.5 pr-2"><Pill tone={it.important ? 'amber' : 'neutral'}>{it.important ? 'NSE' : it.source || 'News'}</Pill></td>
                            <td className="py-1.5">
                              {it.link ? (
                                <a href={it.link} target="_blank" rel="noopener noreferrer" className="underline hover:text-[var(--blue)]">
                                  {it.title}
                                </a>
                              ) : (
                                it.title
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-3">
            {seen.length ? `${seen.length} headline(s) tracked. No match for "${query}".` : 'No news checks run yet.'}
          </div>
        )}
      </Card>
    </div>
  );
}
