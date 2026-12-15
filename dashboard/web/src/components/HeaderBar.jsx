import { TrendingUp, Sun, Moon, RefreshCw } from 'lucide-react';
import { Btn, Pill, inr } from './ui';

export default function HeaderBar({
  state,
  theme,
  onToggleTheme,
  selectedDate,
  onSelectDate,
  onRunAction,
  onPostAction,
  onRefresh,
  runningAction,
}) {
  const m = state.market || {};
  const tr = state.trial || {};
  const auto = state.automation || {};
  const services = auto.services || [];
  const runnerOk = (services.find((s) => s.label === 'com.inddaytrader.runner') || {}).active;
  const runs = auto.runs || [];
  const errRuns = runs.filter((r) => r.status === 'error').length;

  const cfg = state.config || {};
  const pf = state.portfolio || {};
  const risk = state.risk || {};
  const today = risk.today || {};
  const pnl = state.paper_pnl || {};
  const realPnl = Number(pnl.realized_pnl || 0);
  const totalClosed = (pnl.wins || 0) + (pnl.losses || 0);
  const winRate = totalClosed ? `${Math.round(((pnl.wins || 0) * 100) / totalClosed)}%` : '—';
  const dailyLimit = Number(cfg.max_daily_loss_usd || 1500);
  const riskPct = Math.min(100, Math.round((Number(today.loss_at_risk || 0) / Math.max(1, dailyLimit)) * 100));
  const openPos = (pf.positions || []).length;

  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-3.5 p-4 border border-[var(--border)] rounded-[14px] bg-[var(--card)] mb-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[var(--green-dim)] border border-[color:rgba(34,197,94,0.4)] grid place-items-center text-[var(--green)]">
            <TrendingUp className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight m-0">NSE Day Trader Desk</h1>
            <p className="text-xs text-[var(--muted-fg)] m-0">
              {m.now_ist || state.generated_at_ist} IST · {m.weekday || ''} · {m.reason || ''}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Pill tone={m.open ? 'green' : 'red'} dot>
            NSE {m.open ? 'OPEN' : 'CLOSED'}
          </Pill>
          <Pill tone="blue" className="mono">
            Day {tr.current_day}/{tr.days} Mock
          </Pill>
          {state.is_historical && (
            <Pill tone="amber" className="mono">
              History: {state.selected_date}
            </Pill>
          )}
          <Pill tone={runnerOk ? 'green' : 'amber'} dot>
            LaunchAgent {runnerOk ? 'ON' : 'OFF'}
          </Pill>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Btn variant="primary" disabled={runningAction === 'daily'} onClick={() => onRunAction('daily')}>
            Run Daily Scan
          </Btn>
          <Btn disabled={runningAction === 'orb'} onClick={() => onRunAction('orb')}>
            Run ORB Scan
          </Btn>
          <Btn disabled={runningAction === 'monitor'} onClick={() => onRunAction('monitor')}>
            Monitor Exits
          </Btn>
          <span className="w-px h-5 bg-[var(--border)] mx-0.5" />
          <Btn variant="ghost" onClick={() => onPostAction('/api/seed-mock')}>
            Mock Preview
          </Btn>
          <Btn variant="ghost" onClick={() => onPostAction('/api/clear-mock')}>
            Clear
          </Btn>
          <input
            type="date"
            min="2026-12-01"
            max={state.today || undefined}
            value={selectedDate || state.selected_date || state.today || ''}
            onChange={(e) => onSelectDate(e.target.value)}
            aria-label="Select trading day"
            className="bg-[var(--muted)] text-[var(--fg)] border border-[var(--border)] rounded-lg px-2.5 py-1 text-xs mono"
            style={{ colorScheme: theme === 'light' ? 'light' : 'dark' }}
          />
          <Btn variant="ghost" onClick={onToggleTheme} title="Toggle Light/Dark UI">
            {theme === 'light' ? <Moon className="w-3.5 h-3.5" /> : <Sun className="w-3.5 h-3.5" />}
            {theme === 'light' ? 'Dark UI' : 'Light UI'}
          </Btn>
          <Btn onClick={onRefresh}>
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </Btn>
        </div>
      </header>

      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 mb-4">
        <div className="bg-[var(--card)] border border-[var(--border)] rounded-[14px] p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--muted-fg)]">Capital &amp; Cash</div>
          <div className="text-2xl font-bold mono mt-1">{inr(pf.cash ?? cfg.budget ?? 100000)}</div>
          <div className="text-xs text-[var(--muted-fg)] mt-1">
            Budget <span className="mono">{inr(cfg.budget || 100000)}</span> · {openPos} open pos
          </div>
        </div>

        <div className="bg-[var(--card)] border border-[var(--border)] rounded-[14px] p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--muted-fg)]">
            {state.is_historical ? 'Day Paper P&L' : '30-Day Paper P&L'}
          </div>
          <div
            className="text-2xl font-bold mono mt-1"
            style={{ color: realPnl > 0 ? 'var(--green)' : realPnl < 0 ? 'var(--red)' : 'var(--fg)' }}
          >
            {realPnl >= 0 ? '+' : ''}
            {inr(realPnl)}
          </div>
          <div className="text-xs text-[var(--muted-fg)] mt-1">
            Win rate <span className="mono">{winRate}</span> · {totalClosed} closed
          </div>
        </div>

        <div className="bg-[var(--card)] border border-[var(--border)] rounded-[14px] p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--muted-fg)]">Daily Risk Used</div>
          <div className="text-2xl font-bold mono mt-1">{inr(today.loss_at_risk || 0)}</div>
          <div className="text-xs text-[var(--muted-fg)] mt-1">
            Cap <span className="mono">{inr(dailyLimit)}</span> · {today.entries_placed || 0}/{cfg.max_trades_per_day || 3} trades
          </div>
          <div className="h-1.5 rounded-full bg-[var(--muted)] overflow-hidden mt-2">
            <div
              className="h-full rounded-full transition-all"
              style={{ width: `${riskPct}%`, background: riskPct >= 80 ? 'var(--red)' : 'var(--green)' }}
            />
          </div>
        </div>

        <div className="bg-[var(--card)] border border-[var(--border)] rounded-[14px] p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--muted-fg)]">Automation Runs</div>
          <div className="text-2xl font-bold mono mt-1" style={{ color: errRuns ? 'var(--red)' : 'var(--green)' }}>
            {runs.length} logged
          </div>
          <div className="text-xs text-[var(--muted-fg)] mt-1">
            {errRuns
              ? `${errRuns} error(s) — check Logs tab`
              : runs[0]
                ? `Last: ${runs[0].job} (${runs[0].started_at.slice(11, 16)} IST)`
                : 'Waiting for first slot'}
          </div>
        </div>
      </section>
    </>
  );
}
