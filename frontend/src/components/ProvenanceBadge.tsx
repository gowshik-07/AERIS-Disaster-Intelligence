import type { ProvenanceTag } from '../types';

const BADGE_STYLES: Record<string, string> = {
  SIMULATED: 'bg-amber-950/70 text-amber-300 border-amber-700/60',
  MODEL_PREDICTION: 'bg-cyan-950/70 text-cyan-300 border-cyan-700/60',
  HEURISTIC_ESTIMATE: 'bg-orange-950/70 text-orange-300 border-orange-700/60',
  DIRECT_OBSERVATION: 'bg-emerald-950/70 text-emerald-300 border-emerald-700/60',
  CALCULATED_GEO: 'bg-sky-950/70 text-sky-300 border-sky-700/60',
  MANUALLY_ASSIGNED: 'bg-indigo-950/70 text-indigo-300 border-indigo-700/60',
  HUMAN_VERIFIED: 'bg-emerald-900/70 text-emerald-200 border-emerald-500/70',
  AI_REASONING: 'bg-violet-950/70 text-violet-300 border-violet-700/60',
};

export function ProvenanceBadge({ value }: { value: ProvenanceTag }) {
  const style = BADGE_STYLES[value] || 'bg-slate-800 text-slate-300 border-slate-700';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider rounded border ${style}`}>
      {value.replace(/_/g, ' ')}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = status.toLowerCase();
  let cls = 'bg-slate-800 text-slate-300 border-slate-700';
  if (['critical', 'destroyed', 'blocked', 'impassable', 'failed', 'rejected'].includes(s)) {
    cls = 'bg-red-950/80 text-red-300 border-red-700/70';
  } else if (['high', 'severe', 'restricted', 'disrupted', 'damaged', 'flagged', 'partially_completed'].includes(s)) {
    cls = 'bg-amber-950/80 text-amber-300 border-amber-700/70';
  } else if (['confirmed', 'completed', 'operational', 'open', 'available', 'operator_approved', 'ready'].includes(s)) {
    cls = 'bg-emerald-950/80 text-emerald-300 border-emerald-700/70';
  } else if (['moderate', 'minor', 'partially_operational', 'processing', 'analysing', 'validating', 'verifying', 'running'].includes(s)) {
    cls = 'bg-cyan-950/80 text-cyan-300 border-cyan-700/70';
  } else if (['unverified', 'uncertain', 'unknown_unverified', 'pending_operator_approval', 'pending'].includes(s)) {
    cls = 'bg-yellow-950/60 text-yellow-200 border-yellow-700/60';
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider rounded border ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
}
