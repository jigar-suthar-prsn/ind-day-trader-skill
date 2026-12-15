import { useCallback, useEffect, useState } from 'react';
import HeaderBar from './components/HeaderBar';
import AgentDesk from './components/AgentDesk';
import OverviewTab from './components/OverviewTab';
import LiveFeedTab from './components/LiveFeedTab';
import OrdersRiskTab from './components/OrdersRiskTab';
import AlertsNewsTab from './components/AlertsNewsTab';
import LogsRunsTab from './components/LogsRunsTab';
import RulesTab from './components/RulesTab';
import { Btn, Pill } from './components/ui';

export default function App() {
  const [state, setState] = useState(null);
  const [tab, setTab] = useState('desk');
  const [theme, setTheme] = useState(() => localStorage.getItem('nse_theme') || 'dark');
  const [selectedDate, setSelectedDate] = useState('');
  const [toast, setToast] = useState('');
  const [runningAction, setRunningAction] = useState(null);

  const [feed, setFeed] = useState(null);
  const [feedUniverse, setFeedUniverse] = useState('nifty50.txt');
  const [feedLoading, setFeedLoading] = useState(false);
  const [feedAuto, setFeedAuto] = useState(true);

  const [posLoading, setPosLoading] = useState(false);
  const [posAuto, setPosAuto] = useState(true);

  const [candleSym, setCandleSym] = useState(null);
  const [candles, setCandles] = useState(null);
  const [candleLoading, setCandleLoading] = useState(false);

  const [modalRun, setModalRun] = useState(null);

  useEffect(() => {
    document.body.classList.toggle('light', theme === 'light');
    localStorage.setItem('nse_theme', theme);
  }, [theme]);

  const loadState = useCallback(async (dt = selectedDate) => {
    const q = dt ? `?date=${encodeURIComponent(dt)}` : '';
    const res = await fetch('/api/state' + q);
    const data = await res.json();
    setState(data);
  }, [selectedDate]);

  useEffect(() => {
    loadState();
  }, [loadState]);

  const loadFeed = useCallback(async (uni = feedUniverse) => {
    setFeedUniverse(uni);
    setFeedLoading(true);
    try {
      const res = await fetch('/api/feed?universe=' + encodeURIComponent(uni));
      setFeed(await res.json());
    } finally {
      setFeedLoading(false);
    }
  }, [feedUniverse]);

  const loadPositionsFeed = useCallback(async () => {
    setPosLoading(true);
    try {
      const res = await fetch('/api/positions/feed');
      const data = await res.json();
      if (data.portfolio) setState((prev) => (prev ? { ...prev, portfolio: data.portfolio } : prev));
      if (data.fetched_at_ist) setToast(`Updated open positions at ${data.fetched_at_ist}`);
    } finally {
      setPosLoading(false);
    }
  }, []);

  const loadCandles = useCallback(async (sym, force = false) => {
    if (!sym) return;
    setCandleSym(sym);
    if (!force && candles?.symbol === sym) return;
    setCandleLoading(true);
    try {
      const res = await fetch('/api/candles?symbol=' + encodeURIComponent(sym));
      setCandles(await res.json());
    } finally {
      setCandleLoading(false);
    }
  }, [candles]);

  useEffect(() => {
    if (tab === 'feed' && !feed && !feedLoading) loadFeed(feedUniverse);
  }, [tab, feed, feedLoading, feedUniverse, loadFeed]);

  useEffect(() => {
    if (!state || tab !== 'desk') return;
    const picks = ((state.watchlist || {}).hits || []).map((h) => h.symbol)
      .concat(((state.portfolio || {}).positions || []).map((p) => p.ticker || p.symbol));
    const defSym = candleSym || picks[0] || (state.plan || {}).symbol || 'RELIANCE.NS';
    if ((!candles || candles.symbol !== defSym) && !candleLoading) loadCandles(defSym);
  }, [tab, state, candleSym, candles, candleLoading, loadCandles]);

  useEffect(() => {
    const id = setInterval(() => {
      if (document.hidden) return;
      if (tab === 'feed' && feedAuto && !feedLoading) loadFeed(feedUniverse);
      if ((tab === 'orders' || tab === 'desk') && posAuto && !posLoading && (state?.portfolio?.positions || []).length) {
        loadPositionsFeed();
      }
    }, 30000);
    return () => clearInterval(id);
  }, [tab, feedAuto, feedLoading, feedUniverse, loadFeed, posAuto, posLoading, state, loadPositionsFeed]);

  async function runAction(kind) {
    setRunningAction(kind);
    setToast(`Running ${kind}...`);
    try {
      const res = await fetch('/api/run/' + kind, { method: 'POST' });
      const data = await res.json();
      if (data.state) setState(data.state);
      setToast((data.stdout || data.stderr || 'Done').trim().split('\n').slice(0, 2).join(' | '));
    } finally {
      setRunningAction(null);
    }
  }

  async function postAction(url) {
    const res = await fetch(url, { method: 'POST' });
    const data = await res.json();
    setState(data);
    setToast(url.includes('seed') ? 'Loaded sample Nifty 50 mock data.' : url.includes('runs/clear') ? 'Cleared run history.' : 'Cleared mock files.');
  }

  if (!state) {
    return <div className="max-w-[1360px] mx-auto p-6 text-sm text-[var(--muted-fg)] mono">Loading NSE Day Trader Desk...</div>;
  }

  const runs = (state.automation || {}).runs || [];
  const errCount = runs.filter((r) => r.status === 'error').length;
  const totalUni = ((state.universes || [])[0] || {}).count || 0;
  const navItems = [
    { id: 'desk', label: 'Agent Desk', cnt: runs.length },
    { id: 'overview', label: 'Overview', cnt: ((state.watchlist || {}).hits || []).length },
    { id: 'feed', label: 'Live Feed', cnt: feed ? feed.live_count : totalUni },
    { id: 'orders', label: 'Orders & Risk', cnt: ((state.portfolio || {}).positions || []).length + ((state.orders || {}).orders || []).length },
    { id: 'alerts', label: 'Alerts & News', cnt: ((state.alerts || {}).rules || []).length },
    { id: 'logs', label: 'Logs & Runs', cnt: errCount ? `${errCount} err` : runs.length },
    { id: 'config', label: '30-Day Rules', cnt: null },
  ];

  const activeSym =
    candleSym ||
    ((state.watchlist || {}).hits || [])[0]?.symbol ||
    ((state.portfolio || {}).positions || [])[0]?.ticker ||
    (state.plan || {}).symbol ||
    'RELIANCE.NS';

  return (
    <div className="max-w-[1360px] mx-auto px-5 py-5 pb-16">
      <HeaderBar
        state={state}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
        selectedDate={selectedDate}
        onSelectDate={(d) => { setSelectedDate(d); loadState(d); }}
        onRunAction={runAction}
        onPostAction={postAction}
        onRefresh={() => loadState()}
        runningAction={runningAction}
      />

      {toast && (
        <div className="mb-3.5 px-3.5 py-2.5 rounded-lg bg-[var(--muted)] border border-[var(--border)] text-xs mono">
          {toast}
        </div>
      )}

      <nav className="flex gap-1.5 overflow-x-auto p-1.5 mb-4 bg-[var(--card)] border border-[var(--border)] rounded-xl" role="tablist">
        {navItems.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            className={`cursor-pointer inline-flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] font-semibold whitespace-nowrap border transition ${
              tab === t.id
                ? 'bg-[var(--muted)] text-[var(--fg)] border-[var(--border-hi)]'
                : 'bg-transparent text-[var(--muted-fg)] border-transparent hover:text-[var(--fg)] hover:bg-[var(--muted)]'
            }`}
          >
            {t.label}
            {t.cnt !== null && (
              <span
                className={`text-[11px] px-1.5 py-0.5 rounded-full mono ${
                  tab === t.id ? 'bg-[var(--blue-dim)] text-[var(--blue)]' : 'bg-[var(--muted)] text-[var(--muted-fg)]'
                }`}
              >
                {t.cnt}
              </span>
            )}
          </button>
        ))}
      </nav>

      <main>
        {tab === 'desk' && (
          <AgentDesk
            state={state}
            activeSym={activeSym}
            candles={candles}
            candleLoading={candleLoading}
            onSelectSymbol={loadCandles}
            posLoading={posLoading}
            onRefreshPositions={loadPositionsFeed}
          />
        )}
        {tab === 'overview' && <OverviewTab state={state} />}
        {tab === 'feed' && (
          <LiveFeedTab
            state={state}
            feed={feed}
            universe={feedUniverse}
            loading={feedLoading}
            auto={feedAuto}
            onToggleAuto={() => setFeedAuto((a) => !a)}
            onFetchFeed={loadFeed}
          />
        )}
        {tab === 'orders' && (
          <OrdersRiskTab
            state={state}
            posLoading={posLoading}
            posAuto={posAuto}
            onTogglePosAuto={() => setPosAuto((a) => !a)}
            onRefreshPositions={loadPositionsFeed}
          />
        )}
        {tab === 'alerts' && <AlertsNewsTab state={state} />}
        {tab === 'logs' && (
          <LogsRunsTab
            state={state}
            onClearHistory={() => postAction('/api/runs/clear')}
            onOpenRun={setModalRun}
          />
        )}
        {tab === 'config' && <RulesTab state={state} />}
      </main>

      {modalRun && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-xs grid place-items-center p-4"
          onClick={() => setModalRun(null)}
        >
          <div
            className="w-full max-w-3xl max-h-[85vh] rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5 shadow-2xl flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 mb-3">
              <div>
                <h2 className="text-base font-bold m-0">{modalRun.job.toUpperCase()} · {modalRun.summary}</h2>
                <div className="text-xs text-[var(--muted-fg)] mono mt-0.5">
                  {modalRun.started_at} ({modalRun.duration_s}s) · slot {modalRun.slot}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Pill tone={modalRun.status === 'ok' ? 'green' : 'red'}>{modalRun.status.toUpperCase()}</Pill>
                <Btn onClick={() => setModalRun(null)}>Close</Btn>
              </div>
            </div>
            <pre className="m-0 p-3 rounded-lg bg-[#050814] text-slate-300 border border-[var(--border)] text-xs mono overflow-auto whitespace-pre-wrap break-words">
              {modalRun.output || '(no output)'}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
