import { Bot, Clock } from 'lucide-react';
import type { AnalysisJob } from '../types';
import { StatusBadge } from './ProvenanceBadge';

export function AgentStatusPanel({ job }: { job: AnalysisJob | null }) {
  if (!job) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 text-xs text-slate-400">
        No orchestrated agent run recorded for this incident yet. Upload data or run analysis to inspect the 9-agent execution trace.
      </div>
    );
  }

  return (
    <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Bot className="w-4 h-4 text-cyan-400" />
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Agentic Orchestration Trace (Job #{job.id})
          </h3>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={job.state} />
          <span className="text-xs text-slate-400 tabular-nums">{job.progress}%</span>
        </div>
      </div>

      {job.error_message && (
        <div className="text-xs bg-red-950/60 border border-red-800/60 text-red-200 rounded p-2">
          {job.error_message}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
        {job.agent_executions.map((ex) => (
          <div
            key={ex.id}
            className="bg-[#111c32] border border-[#1e2e4d] rounded p-3 flex flex-col justify-between gap-2 min-w-0"
          >
            <div className="flex items-start justify-between gap-2 min-w-0">
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-slate-100 truncate" title={`${ex.step_order}. ${ex.agent_name}`}>
                  {ex.step_order}. {ex.agent_name}
                </p>
                <p className="text-[10px] text-cyan-400 mt-0.5 truncate">{ex.execution_mode}</p>
              </div>
              <div className="shrink-0">
                <StatusBadge status={ex.status} />
              </div>
            </div>

            {ex.error_message && (
              <p className="text-[11px] text-red-300">{ex.error_message}</p>
            )}

            <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-[#1e2e4d]">
              <span className="inline-flex items-center gap-1">
                <Clock className="w-3 h-3" />
                {ex.duration_ms != null ? `${ex.duration_ms} ms` : '—'}
              </span>
              {ex.retry_count > 0 && <span>Retries: {ex.retry_count}</span>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
