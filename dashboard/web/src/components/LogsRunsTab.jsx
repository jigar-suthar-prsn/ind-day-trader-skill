import { useState } from 'react';
import { Btn, Card, Pill } from './ui';

export default function LogsRunsTab({ state, onClearHistory, onOpenRun }) {
  const [filter, setFilter] = useState('all');
  const auto = state.automation || {};
  const runs = auto.runs || [];
  const services = auto.services || [];
  const rState = auto.runner_state || {};

  const jobs = [
    { id: 'daily', title: 'Daily Scan + News', sched: '08:45 IST · Mon–Fri', last: rState.daily_date || '—' },
    { id: 'orb', title: 'ORB 15m Desk', sched: 'Every 15m · 09:30–14:45 IST', last: rState.orb_slot || '—' },
    { id: 'monitor', title: 'Paper Exit Monitor', sched: 'Every 5m · 09:15–15:35 IST', last: rState.monitor_slot || '—' },
  ];

  const filtered = runs.filter((r) =>
    filter === 'all' ? true : filter === 'error' ? r.status === 'error' : r.job === filter,
  );

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card
        className="col-span-12"
        title="LaunchAgent Services"
        right={
          <div className="flex flex-wrap gap-2">
            {services.map((s) => (
              <Pill key={s.label} tone={s.active ? 'green' : 'red'} dot>
                {s.label} {s.pid ? `(PID ${s.pid})` : `(exit ${s.exit_code ?? 'off'})`}
              </Pill>
            ))}
          </div>
        }
      />

      {jobs.map((j) => {
        const latest = runs.find((r) => r.job === j.id);
        const st = latest ? latest.status : 'idle';
        const tone = st === 'ok' ? 'green' : st === 'error' ? 'red' : 'amber';
        return (
          <Card key={j.id} className="col-span-12 lg:col-span-4" title={j.title} right={<Pill tone={tone}>{st.toUpperCase()}</Pill>}>
            <div className="text-xs text-[var(--muted-fg)]">{j.sched}</div>
            <div className="text-xs text-[var(--muted-fg)] mono mt-1.5">Last slot: {j.last}</div>
            <div className="text-xs mt-1">{latest ? latest.summary : 'No run recorded in runs.json yet.'}</div>
          </Card>
        );
      })}

      <Card
        className="col-span-12"
        title={`Run-by-Run History (${filtered.length})`}
        right={
          <div className="flex flex-wrap items-center gap-1.5">
            {[
              ['all', 'All'],
              ['daily', 'Daily'],
              ['orb', 'ORB'],
              ['monitor', 'Monitor'],
              ['error', 'Errors'],
            ].map(([k, lbl]) => (
              <Btn
                key={k}
                onClick={() => setFilter(k)}
                className={`rounded-full text-xs py-1 ${filter === k ? '!bg-[var(--blue-dim)] !text-[var(--blue)] !border-[color:rgba(56,189,248,0.48)]' : ''}`}
              >
                {lbl}
              </Btn>
            ))}
            <span className="w-px h-5 bg-[var(--border)] mx-1" />
            <Btn variant="ghost" onClick={onClearHistory}>Clear History</Btn>
          </div>
        }
      >
        {filtered.length ? (
          <div className="max-h-[460px] overflow-y-auto border border-[var(--border)] rounded-lg">
            <table className="w-full text-sm border-collapse">
              <thead className="sticky top-0 bg-[var(--card)] z-10">
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--muted-fg)] border-b border-[var(--border)]">
                  <th className="py-2.5 px-3">Started (IST)</th>
                  <th className="py-2.5 px-3">Job</th>
                  <th className="py-2.5 px-3">Slot</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Summary</th>
                  <th className="py-2.5 px-3">Output</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]/40">
                {filtered.map((r, i) => (
                  <tr key={i}>
                    <td className="py-2.5 px-3 mono whitespace-nowrap text-xs">
                      {r.started_at} <span className="text-[var(--muted-fg)]">({r.duration_s}s)</span>
                    </td>
                    <td className="py-2.5 px-3 mono font-bold text-xs">{r.job}</td>
                    <td className="py-2.5 px-3 mono text-xs">{r.slot}</td>
                    <td className="py-2.5 px-3"><Pill tone={r.status === 'ok' ? 'green' : 'red'}>{r.status.toUpperCase()}</Pill></td>
                    <td className="py-2.5 px-3 text-xs">{r.summary}</td>
                    <td className="py-2.5 px-3">
                      {r.output ? (
                        <Btn className="rounded-full text-xs py-1" onClick={() => onOpenRun(r)}>View output</Btn>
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
          <div className="text-sm text-[var(--muted-fg)] py-3">No runs match this filter yet.</div>
        )}
      </Card>

      <Card className="col-span-12" title="Raw runner.log">
        <pre className="m-0 p-3 rounded-lg bg-[#050814] text-slate-300 border border-[var(--border)] text-xs mono max-h-[280px] overflow-auto whitespace-pre-wrap break-words">
          {auto.runner_log || 'No runner.log output yet.'}
        </pre>
      </Card>
    </div>
  );
}
