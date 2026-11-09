import React, { useEffect, useState } from 'react';

type StudySummary = {
  study_id: string;
  status: string;
  outcome: string | null;
  limitations?: string;
  sealed_evaluation?: string;
  scoreboard_rows?: number;
};

type DiscoveryRow = {
  line_id: number;
  injection_step: number;
  planner_survived: boolean;
  planner_survival_steps: number;
  noop_survived: boolean;
  noop_survival_steps: number;
  classification: string;
  planner_peak_rho: number;
  noop_peak_rho: number;
};

const outcomeLabel = (outcome: string | null, status: string) => {
  if (outcome === 'negative_result') return 'Negative result: no qualifying non-trivial failure';
  if (outcome === 'unexplained_by_single_action') return 'Unexplained by a single action swap';
  if (outcome === 'positive_intervention') return 'Positive intervention recorded';
  if (status === 'failed') return 'Incomplete: a discovery episode failed';
  if (!outcome) return 'No sealed result. Diagnosis, if any, is not a completed evaluation.';
  return outcome;
};

export const StudyView: React.FC = () => {
  const [studies, setStudies] = useState<StudySummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [rows, setRows] = useState<DiscoveryRow[]>([]);
  const [message, setMessage] = useState('Loading studies...');

  useEffect(() => {
    let cancelled = false;
    fetch('/api/studies')
      .then(async (response) => {
        if (!response.ok) throw new Error(`Study list returned ${response.status}`);
        return response.json();
      })
      .then((data: StudySummary[]) => {
        if (cancelled) return;
        setStudies(data);
        setSelectedId(data[0]?.study_id ?? '');
        setMessage(data.length ? 'Study archive loaded.' : 'No finalized studies yet.');
      })
      .catch(() => {
        if (!cancelled) setMessage('Study API unavailable. The live demo is unchanged.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedId) {
      setRows([]);
      return;
    }
    let cancelled = false;
    fetch(`/api/studies/${selectedId}/discovery`)
      .then(async (response) => {
        if (!response.ok) throw new Error(`Discovery rows returned ${response.status}`);
        return response.json();
      })
      .then((data: { rows: DiscoveryRow[] }) => {
        if (!cancelled) setRows(data.rows ?? []);
      })
      .catch(() => {
        if (!cancelled) setRows([]);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const selected = studies.find((study) => study.study_id === selectedId) ?? null;

  return (
    <section className="bg-slate-900/70 border border-slate-800 rounded-2xl p-5 space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-white">Discovery studies</h2>
          <p className="text-sm text-slate-400">{message}</p>
        </div>
        <label className="text-xs text-slate-400">
          Study
          <select
            className="mt-1 block bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
            value={selectedId}
            onChange={(event) => setSelectedId(event.target.value)}
          >
            {studies.length === 0 && <option value="">None</option>}
            {studies.map((study) => (
              <option key={study.study_id} value={study.study_id}>{study.study_id}</option>
            ))}
          </select>
        </label>
      </div>

      {selected && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-100">
          <div className="font-medium">{outcomeLabel(selected.outcome, selected.status)}</div>
          <div className="mt-1 text-amber-200/80">
            Status {selected.status}. Sealed evaluation: {selected.sealed_evaluation ?? 'not_run'}.
            Scoreboard rows: {selected.scoreboard_rows ?? 0}.
          </div>
          {selected.limitations && (
            <p className="mt-2 text-xs leading-5 text-slate-300">{selected.limitations}</p>
          )}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-slate-400">
            <tr>
              <th className="py-2 pr-3">Line</th>
              <th className="py-2 pr-3">Step</th>
              <th className="py-2 pr-3">Planner</th>
              <th className="py-2 pr-3">Do-nothing</th>
              <th className="py-2 pr-3">Class</th>
              <th className="py-2">Peak rho</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr>
                <td className="py-3 text-slate-500" colSpan={6}>No discovery rows stored.</td>
              </tr>
            )}
            {rows.map((row) => (
              <tr key={`${row.line_id}-${row.injection_step}`} className="border-t border-slate-800 text-slate-200">
                <td className="py-2 pr-3 font-mono">{row.line_id}</td>
                <td className="py-2 pr-3 font-mono">{row.injection_step}</td>
                <td className="py-2 pr-3">{row.planner_survived ? `survived ${row.planner_survival_steps}` : `failed at ${row.planner_survival_steps}`}</td>
                <td className="py-2 pr-3">{row.noop_survived ? `survived ${row.noop_survival_steps}` : `failed at ${row.noop_survival_steps}`}</td>
                <td className="py-2 pr-3">{row.classification}</td>
                <td className="py-2 font-mono">{row.planner_peak_rho.toFixed(3)} / {row.noop_peak_rho.toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
};
