import { useState } from 'react';
import { Btn, Card, Pill, inr } from './ui';

function CandleSvg({ bars, orHigh, orLow, loading }) {
  if (!bars || !bars.length) {
    return <div className="text-sm text-[var(--muted-fg)] py-8">{loading ? 'Loading 5m candles...' : 'No intraday 5m bars yet.'}</div>;
  }
  const W = 720, H = 210, pad = 28;
  const lo = Math.min(...bars.map((b) => b.l), orLow ?? Infinity);
  let hi = Math.max(...bars.map((b) => b.h), orHigh ?? -Infinity);
  if (hi <= lo) hi = lo + 1;
  const y = (v) => pad + ((hi - v) / (hi - lo)) * (H - pad * 2);
  const step = (W - 24) / bars.length;
  const cw = Math.max(3, Math.min(10, step * 0.62));

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-[210px] block" aria-label="5m candlestick chart">
      {[0.25, 0.5, 0.75].map((f) => {
        const gy = pad + f * (H - pad * 2);
        return <line key={f} x1="10" y1={gy} x2={W - 10} y2={gy} stroke="var(--border)" strokeOpacity="0.35" strokeDasharray="2 4" />;
      })}
      {orHigh != null && orLow != null && (
        <>
          <line x1="10" y1={y(orHigh)} x2={W - 10} y2={y(orHigh)} stroke="var(--amber)" strokeDasharray="4 3" strokeWidth="1.2" />
          <line x1="10" y1={y(orLow)} x2={W - 10} y2={y(orLow)} stroke="var(--blue)" strokeDasharray="4 3" strokeWidth="1.2" />
        </>
      )}
      {bars.map((b, i) => {
        const x = 12 + i * step + step / 2;
        const col = b.c >= b.o ? 'var(--green)' : 'var(--red)';
        const top = y(Math.max(b.o, b.c));
        const bot = y(Math.min(b.o, b.c));
        return (
          <g key={b.t + i}>
            <line x1={x} y1={y(b.h)} x2={x} y2={y(b.l)} stroke={col} strokeWidth="1.3" />
            <rect x={x - cw / 2} y={top} width={cw} height={Math.max(2, bot - top)} fill={col} rx="1" />
          </g>
        );
      })}
      <text x="10" y="16" fill="var(--muted-fg)" fontSize="11" className="mono">
        H {inr(hi)} · L {inr(lo)} ({bars[0].t}–{bars[bars.length - 1].t} IST)
      </text>
    </svg>
  );
}

function EquitySvg({ trades }) {
  let cur = 0;
  const pts = [0];
  (trades || []).forEach((t) => {
    cur += Number(t.pnl || 0);
    pts.push(cur);
  });
  const W = 320, H = 115, pad = 12;
  const lo = Math.min(...pts, 0);
  const hi = Math.max(...pts, 100);
  const span = Math.max(1, hi - lo);
  const coords = pts
    .map((v, i) => {
      const x = pad + (i / Math.max(1, pts.length - 1)) * (W - pad * 2);
      const y = H - pad - ((v - lo) / span) * (H - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
  const area = `${pad},${H - pad} ${coords} ${W - pad},${H - pad}`;
  const col = cur >= 0 ? 'var(--green)' : 'var(--red)';
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-[115px] block">
      <polygon fill={col} fillOpacity="0.12" points={area} />
      <polyline fill="none" stroke={col} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" points={coords} />
    </svg>
  );
}

function AgentNode({ node }) {
  const tone = node.cls === 'hot' ? 'green' : node.cls === 'warn' ? 'amber' : 'blue';
  const border =
    node.cls === 'hot'
      ? 'border-[var(--green)]'
      : node.cls === 'warn'
        ? 'border-[var(--amber)]'
        : 'border-[var(--border)]';
  return (
    <div className={`bg-[var(--muted)] border ${border} rounded-[10px] px-3 py-2 flex items-center justify-between gap-2`}>
      <div>
        <div className="text-xs font-bold tracking-wide uppercase">{node.t}</div>
        <div className="text-[11px] text-[var(--muted-fg)] mono mt-0.5">{node.s}</div>
      </div>
      <Pill tone={tone} className="mono">{node.b}</Pill>
    </div>
  );
}

export default function AgentDesk({
  state,
  activeSym,
  candles,
  candleLoading,
  onSelectSymbol,
  posLoading,
  onRefreshPositions,
}) {
  const [pickQuery, setPickQuery] = useState('');
  const wl = state.watchlist || {};
  const hits = wl.hits || [];
  const entry = state.entry || {};
  const plan = state.plan || {};
  const tm = state.timemachine || {};
  const lr = state.learning || {};
  const pf = state.portfolio || {};
  const positions = pf.positions || [];
  const cfg = state.config || {};
  const rRes = (state.risk || {}).results || [];
  const rules = (state.alerts || {}).rules || [];
  const rung = (state.alerts_state || {}).rung || {};
  const runs = (state.automation || {}).runs || [];
  const broker = (state.broker || {}).orders || [];
  const newsItems = (state.news || {}).latest_items || [];
  const lastRun = runs[0];

  const leftNodes = [
    { t: 'DAILY SCAN', s: `${hits.length} setup(s) · ${wl.mode || 'idle'}`, b: wl.mode === 'daily' ? 'ACTIVE' : 'READY', cls: hits.length ? 'hot' : '' },
    { t: 'ORB 15M SCAN', s: '51 stocks · 09:15–09:30 range', b: wl.mode === 'orb' ? `${hits.length} HITS` : 'WATCH', cls: wl.mode === 'orb' && hits.length ? 'hot' : '' },
    { t: 'NEWS MONITOR', s: `${newsItems.length} headlines / NSE filings`, b: newsItems.length ? 'LIVE' : 'IDLE', cls: '' },
    { t: 'ENTRY TIMER', s: entry.symbol ? `${entry.symbol} · ${entry.status}` : 'Waiting trigger bar', b: entry.status === 'triggered' ? 'TRIG' : 'WAIT', cls: entry.status === 'triggered' ? 'hot' : '' },
    { t: 'ADAPTIVE LEARNER', s: lr.reason || 'Normal sizing (100%)', b: `${Math.round((lr.risk_multiplier || 1) * 100)}%`, cls: (lr.risk_multiplier || 1) < 1 ? 'warn' : '' },
  ];
  const rightNodes = [
    { t: 'TIME MACHINE', s: tm.mc ? `${(tm.plan || {}).symbol || ''} · ${(tm.mc.p_target * 100).toFixed(0)}% vs ${(tm.mc.p_stop * 100).toFixed(0)}%` : '10,000 replays', b: tm.mc ? `${tm.mc.avg_R >= 0 ? '+' : ''}${tm.mc.avg_R}R` : 'IDLE', cls: tm.mc && tm.mc.avg_R > 0 ? 'hot' : '' },
    { t: 'SIZER', s: `Max loss ${inr(cfg.max_loss_per_trade_usd)} · Cap ${cfg.max_position_pct || 75}%`, b: `${((state.orders || {}).orders || []).length} ORD`, cls: '' },
    { t: 'RISK GUARD', s: rRes[0] ? `${rRes[0].symbol} · ${rRes[0].verdict}` : 'Daily loss & window check', b: rRes[0] ? rRes[0].verdict : 'ARMED', cls: rRes[0]?.verdict === 'PASS' ? 'hot' : rRes[0] ? 'warn' : '' },
    { t: 'TAKE PROFIT / ALERTS', s: `${Object.keys(rung).length} rung · ${rules.length} armed`, b: Object.keys(rung).length ? 'RUNG' : 'ARMED', cls: Object.keys(rung).length ? 'hot' : '' },
    { t: 'STOP & 15:15 GUARD', s: `Every 5m · flat by ${cfg.flat_by || '15:15'} IST`, b: `${positions.length} OPEN`, cls: positions.length ? 'hot' : '' },
  ];

  const pickMap = {};
  hits.forEach((h) => { pickMap[h.symbol] = h; });
  positions.forEach((p) => {
    const s = p.ticker || p.symbol;
    if (!pickMap[s]) pickMap[s] = { symbol: s, price: p.current_price || p.avg_price, setups: ['open'] };
  });
  const topPicks = Object.values(pickMap);
  const otherSyms = (state.universe_symbols || []).filter((s) => !pickMap[s]);
  const q = pickQuery.trim().toLowerCase();
  const visTop = topPicks.filter((p) => !q || p.symbol.toLowerCase().includes(q));
  const visOther = otherSyms.filter((s) => !q || s.toLowerCase().includes(q));

  const selHit = hits.find((h) => h.symbol === activeSym) || {};
  const orH = selHit.or_high ?? (plan.symbol === activeSym && plan.opening_range ? plan.opening_range.high : null);
  const orL = selHit.or_low ?? (plan.symbol === activeSym && plan.opening_range ? plan.opening_range.low : null);
  const curPx = (candles?.symbol === activeSym && candles.price) || selHit.price;
  const curPct = candles?.symbol === activeSym && candles.pct != null ? candles.pct : null;

  const totalPnlDoc = state.paper_pnl_total || state.paper_pnl || {};
  const trades = totalPnlDoc.trades || [];
  const realPnl = Number(totalPnlDoc.realized_pnl || 0);
  const wins = totalPnlDoc.wins || 0;
  const losses = totalPnlDoc.losses || 0;
  const bestTrade = trades.length ? Math.max(...trades.map((t) => Number(t.pnl || 0))) : 0;

  const todayStr = state.selected_date || (state.market || {}).date || '';
  const todayBroker = broker.filter((b) => !todayStr || b.date === todayStr || (b.at || '').startsWith(todayStr));

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card
        className="col-span-12"
        title="10 Agents · Live Signals"
        right={<Pill tone="green" className="mono">{runs.length ? 'PIPELINE ACTIVE' : 'READY'}</Pill>}
      >
        <div className="grid grid-cols-1 lg:grid-cols-[270px_1fr_270px] gap-4 items-center py-2">
          <div className="flex flex-col gap-2.5">{leftNodes.map((n) => <AgentNode key={n.t} node={n} />)}</div>

          <div className="relative min-h-[280px] flex flex-col items-center justify-center text-center">
            <svg className="absolute inset-0 w-full h-full pointer-events-none" viewBox="0 0 400 300" preserveAspectRatio="none">
              <circle cx="200" cy="150" r="68" fill="none" stroke="var(--border)" strokeDasharray="3 4" />
              <circle cx="200" cy="150" r="115" fill="none" stroke="var(--border)" strokeOpacity="0.5" />
              <path d="M 0 32 C 95 32, 115 150, 200 150" fill="none" stroke="var(--green)" strokeOpacity="0.45" strokeWidth="1.5" />
              <path d="M 0 92 C 95 92, 120 150, 200 150" fill="none" stroke="var(--blue)" strokeOpacity="0.45" strokeWidth="1.5" />
              <path d="M 0 150 L 200 150" fill="none" stroke="var(--border)" strokeWidth="1.2" />
              <path d="M 0 208 C 95 208, 120 150, 200 150" fill="none" stroke="var(--green)" strokeOpacity="0.45" strokeWidth="1.5" />
              <path d="M 0 268 C 95 268, 115 150, 200 150" fill="none" stroke="var(--amber)" strokeOpacity="0.45" strokeWidth="1.5" />
              <path d="M 200 150 C 285 150, 305 32, 400 32" fill="none" stroke="var(--green)" strokeOpacity="0.45" strokeWidth="1.5" />
              <path d="M 200 150 C 280 150, 305 92, 400 92" fill="none" stroke="var(--blue)" strokeOpacity="0.45" strokeWidth="1.5" />
              <path d="M 200 150 L 400 150" fill="none" stroke="var(--green)" strokeOpacity="0.5" strokeWidth="1.5" />
              <path d="M 200 150 C 280 150, 305 208, 400 208" fill="none" stroke="var(--amber)" strokeOpacity="0.45" strokeWidth="1.5" />
              <path d="M 200 150 C 285 150, 305 268, 400 268" fill="none" stroke="var(--green)" strokeOpacity="0.45" strokeWidth="1.5" />
            </svg>
            <div className="radar-pulse absolute w-24 h-24 rounded-full border border-[var(--green)]" />
            <div className="relative z-10 w-24 h-24 rounded-full bg-[var(--card)] border-2 border-[var(--green)] flex flex-col items-center justify-center shadow-lg">
              <span className="mono text-[11px] text-[var(--muted-fg)]">NSE DESK</span>
              <strong className="mono text-sm">{positions.length} OPEN</strong>
            </div>
            <Pill tone={lastRun?.status === 'error' ? 'red' : 'blue'} className="mono mt-4 relative z-10">
              {lastRun ? `${lastRun.job.toUpperCase()} · ${lastRun.summary}` : 'Waiting for next IST slot'}
            </Pill>
          </div>

          <div className="flex flex-col gap-2.5">{rightNodes.map((n) => <AgentNode key={n.t} node={n} />)}</div>
        </div>
      </Card>

      <Card
        className="col-span-12 lg:col-span-7"
        title={
          <span className="flex items-center gap-2 flex-wrap">
            <span>Chart · 5m</span>
            <Pill tone="blue" className="mono">{activeSym}</Pill>
            {curPx != null && <span className="mono font-bold">{inr(curPx)}</span>}
            {curPct != null && (
              <Pill tone={curPct >= 0 ? 'green' : 'red'} className="mono">
                {curPct >= 0 ? '+' : ''}{curPct}%
              </Pill>
            )}
          </span>
        }
        right={
          <Btn disabled={candleLoading} onClick={() => onSelectSymbol(activeSym, true)}>
            {candleLoading ? 'Loading...' : 'Reload Bars'}
          </Btn>
        }
      >
        <CandleSvg bars={candles?.symbol === activeSym ? candles.bars : null} orHigh={orH} orLow={orL} loading={candleLoading} />
        {orH != null && (
          <div className="text-xs text-[var(--muted-fg)] mono mt-1.5">
            OR High {inr(orH)} · OR Low {inr(orL)}
          </div>
        )}
      </Card>

      <Card
        className="col-span-12 lg:col-span-5"
        title="Scanner & Nifty 50 Picks"
        right={
          <input
            type="search"
            value={pickQuery}
            onChange={(e) => setPickQuery(e.target.value)}
            placeholder="Search stock..."
            className="bg-[var(--muted)] text-[var(--fg)] border border-[var(--border)] rounded-lg px-2.5 py-1 text-xs w-36"
          />
        }
      >
        <div className="flex flex-col gap-1.5 max-h-[240px] overflow-y-auto pr-1">
          {visTop.map((p) => (
            <button
              key={p.symbol}
              onClick={() => onSelectSymbol(p.symbol)}
              className={`cursor-pointer w-full flex items-center justify-between px-2.5 py-2 rounded-lg border text-left transition ${
                p.symbol === activeSym
                  ? 'border-[var(--green)] bg-[var(--green-dim)]'
                  : 'border-[var(--border)] bg-[var(--muted)] hover:border-[var(--border-hi)]'
              }`}
            >
              <span className="mono text-xs flex items-center gap-2">
                <strong>{p.symbol}</strong>
                <Pill tone="blue">{(p.setups || []).join(', ')}</Pill>
              </span>
              <span className="mono text-xs">{inr(p.price)}</span>
            </button>
          ))}
          {visOther.length > 0 && (
            <div className="border-t border-dashed border-[var(--border)] my-1.5 pt-1.5 text-[11px] text-[var(--muted-fg)] mono">
              Other Nifty 50 ({visOther.length})
            </div>
          )}
          {visOther.map((s) => (
            <button
              key={s}
              onClick={() => onSelectSymbol(s)}
              className={`cursor-pointer w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg border text-left transition ${
                s === activeSym
                  ? 'border-[var(--green)] bg-[var(--green-dim)]'
                  : 'border-[var(--border)] bg-[var(--muted)] hover:border-[var(--border-hi)]'
              }`}
            >
              <span className="mono text-xs">{s}</span>
              <span className="text-[11px] text-[var(--muted-fg)] mono">Chart</span>
            </button>
          ))}
          {!visTop.length && !visOther.length && (
            <div className="text-xs text-[var(--muted-fg)] py-4">No stock matches "{pickQuery}".</div>
          )}
        </div>
      </Card>

      <Card
        className="col-span-12 lg:col-span-4"
        title={`Open Positions (${positions.length}/${cfg.max_trades_per_day || 3})`}
        right={
          <Btn className="rounded-full text-xs py-1" disabled={posLoading || !positions.length} onClick={onRefreshPositions}>
            {posLoading ? '...' : 'Live'}
          </Btn>
        }
      >
        {positions.length ? (
          <div className="divide-y divide-[var(--border)]/40">
            {positions.map((p) => {
              const sym = p.ticker || p.symbol;
              return (
                <div key={sym} className="py-2 flex items-center justify-between gap-2 text-xs">
                  <div>
                    <div className="mono font-bold">{sym} ({p.shares})</div>
                    <div className="text-[var(--muted-fg)] mono">{inr(p.avg_price)} → {inr(p.current_price)}</div>
                  </div>
                  <div className="text-right">
                    {p.unrealized_pnl != null ? (
                      <>
                        <Pill tone={p.unrealized_pnl >= 0 ? 'green' : 'red'} className="mono">
                          {p.unrealized_pnl >= 0 ? '+' : ''}{p.unrealized_pct}%
                        </Pill>
                        <div className="text-[var(--muted-fg)] mono mt-0.5">
                          {p.unrealized_pnl >= 0 ? '+' : ''}{inr(p.unrealized_pnl)}
                        </div>
                      </>
                    ) : (
                      <span className="text-[var(--muted-fg)]">—</span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-4">No open positions.</div>
        )}
      </Card>

      <Card
        className="col-span-12 lg:col-span-4"
        title="Balance · 30D"
        right={<Pill tone={realPnl >= 0 ? 'green' : 'red'} className="mono">{realPnl >= 0 ? '+' : ''}{inr(realPnl)}</Pill>}
      >
        <EquitySvg trades={trades} />
        <dl className="grid grid-cols-2 gap-y-1.5 text-xs mt-2">
          <dt className="text-[var(--muted-fg)]">Closed Trades</dt>
          <dd className="text-right mono m-0">{trades.length} ({wins}W / {losses}L)</dd>
          <dt className="text-[var(--muted-fg)]">Best Trade</dt>
          <dd className="text-right mono m-0 text-[var(--green)]">{inr(bestTrade)}</dd>
          <dt className="text-[var(--muted-fg)]">Cash Left</dt>
          <dd className="text-right mono m-0">{inr(pf.cash ?? cfg.budget)}</dd>
        </dl>
      </Card>

      <Card
        className="col-span-12 lg:col-span-4"
        title="Live Feed (Today)"
        right={<span className="text-xs text-[var(--muted-fg)] mono">{todayBroker.length} fills</span>}
      >
        {todayBroker.length ? (
          <div className="divide-y divide-[var(--border)]/40 max-h-[220px] overflow-y-auto">
            {todayBroker.slice(-12).reverse().map((b, i) => (
              <div key={i} className="py-2 text-xs">
                <Pill tone={b.side === 'buy' ? 'green' : 'blue'}>{b.side === 'buy' ? 'Bought' : 'Sold'}</Pill>
                <span className="mono ml-2">{b.plain}</span>
                <div className="text-[var(--muted-fg)] mono mt-0.5">{b.at}</div>
              </div>
            ))}
          </div>
        ) : (
          <div className="text-sm text-[var(--muted-fg)] py-4">No bought/sold fills today.</div>
        )}
      </Card>
    </div>
  );
}
