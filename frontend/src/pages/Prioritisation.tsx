import { useState } from 'react';
import { RefreshCw, Sliders } from 'lucide-react';
import { api } from '../services/api';
import type { Disaster, PriorityZone } from '../types';
import { ProvenanceBadge, StatusBadge } from '../components/ProvenanceBadge';

interface PrioritisationProps {
  disaster: Disaster | null;
  zones: PriorityZone[];
  onRefresh: () => void;
  onNotify: (msg: string, kind?: 'ok' | 'err') => void;
}

const DEFAULT_W = {
  damage_severity: 0.25,
  population_exposure: 0.2,
  critical_infrastructure_proximity: 0.15,
  hazard_exposure: 0.15,
  road_inaccessibility: 0.1,
  resource_gap: 0.1,
  time_sensitivity: 0.05,
};

export function PrioritisationPage({ disaster, zones, onRefresh, onNotify }: PrioritisationProps) {
  const [weights, setWeights] = useState<Record<string, number>>(
    disaster?.prioritisation_weights || DEFAULT_W
  );
  const [overrideZone, setOverrideZone] = useState<PriorityZone | null>(null);
  const [overrideScore, setOverrideScore] = useState('85');
  const [overrideLevel, setOverrideLevel] = useState('CRITICAL');
  const [overrideReason, setOverrideReason] = useState('');

  if (!disaster) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-sm text-slate-400">
        Select an incident to configure scoring weights and inspect priority zone explanations.
      </div>
    );
  }

  const handleSaveAndRecalc = async () => {
    try {
      await api.updateWeights(disaster.id, weights);
      await api.recalculatePriority(disaster.id);
      onNotify('Weights saved and priority zones recalculated.');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Recalculation failed', 'err');
    }
  };

  const handleOverrideSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!overrideZone) return;
    try {
      await api.overridePriorityZone(overrideZone.id, {
        manual_override_score: Number(overrideScore),
        manual_override_level: overrideLevel,
        override_reason: overrideReason,
        reviewer_name: 'Command Operator',
      });
      setOverrideZone(null);
      setOverrideReason('');
      onNotify(`Priority override logged for ${overrideZone.name}.`);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Override failed', 'err');
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-100 flex items-center gap-1.5">
              <Sliders className="w-4 h-4 text-cyan-400" /> Configurable Priority Weights
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Missing factor groups are never treated as zero; effective weights re-normalize over observed factors and penalize confidence/completeness.
            </p>
          </div>
          <button
            onClick={handleSaveAndRecalc}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Save Weights & Recalculate
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {Object.entries(weights).map(([k, v]) => (
            <div key={k} className="bg-[#111c32] border border-[#1e2e4d] rounded p-2.5">
              <div className="flex justify-between text-[11px] text-slate-300 mb-1">
                <span className="capitalize">{k.replace(/_/g, ' ')}</span>
                <span className="font-mono text-cyan-300">{v.toFixed(2)}</span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={v}
                onChange={(e) => setWeights({ ...weights, [k]: Number(e.target.value) })}
                className="w-full accent-cyan-500"
              />
            </div>
          ))}
        </div>
      </div>

      {overrideZone && (
        <form onSubmit={handleOverrideSubmit} className="bg-[#0d1526] border border-amber-500/50 rounded-lg p-4 space-y-3">
          <h4 className="text-xs font-semibold uppercase text-amber-300">
            Operator Priority Override — {overrideZone.name}
          </h4>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <input
              type="number"
              min="0"
              max="100"
              step="0.5"
              required
              value={overrideScore}
              onChange={(e) => setOverrideScore(e.target.value)}
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <select
              value={overrideLevel}
              onChange={(e) => setOverrideLevel(e.target.value)}
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            >
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MODERATE">MODERATE</option>
              <option value="LOW">LOW</option>
            </select>
            <input
              required
              minLength={3}
              value={overrideReason}
              onChange={(e) => setOverrideReason(e.target.value)}
              placeholder="Audit reason for override..."
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div className="flex gap-2">
            <button type="submit" className="px-3 py-1.5 rounded bg-amber-600 text-xs font-semibold text-white">
              Apply Override & Log Audit
            </button>
            <button type="button" onClick={() => setOverrideZone(null)} className="px-3 py-1.5 rounded bg-[#111c32] text-xs text-slate-300">
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="space-y-3">
        {zones.map((z) => {
          const score = z.manual_override_score ?? z.priority_score;
          const level = z.manual_override_level || z.priority_level;
          return (
            <div key={z.id} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="text-sm font-bold text-slate-100">
                      {z.zone_code}: {z.name}
                    </h3>
                    <StatusBadge status={level} />
                    <ProvenanceBadge value={z.provenance} />
                    <StatusBadge status={z.verification_status} />
                  </div>
                  <p className="text-xs text-slate-400 mt-1">{z.rationale}</p>
                </div>

                <div className="flex items-center gap-3">
                  <div className="text-right">
                    <div className="text-2xl font-bold text-slate-100 tabular-nums">{score}</div>
                    <div className="text-[10px] text-slate-400 uppercase">
                      Conf {(z.confidence * 100).toFixed(0)}% • Unc {(z.uncertainty * 100).toFixed(0)}%
                    </div>
                  </div>
                  <button
                    onClick={() => {
                      setOverrideZone(z);
                      setOverrideScore(String(score));
                      setOverrideLevel(level);
                    }}
                    className="px-2.5 py-1.5 rounded bg-[#111c32] border border-[#24385c] text-xs text-amber-300 hover:bg-[#182644]"
                  >
                    Override
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
                {Object.entries(z.factor_breakdown || {}).map(([fk, fv]: [string, any]) => (
                  <div key={fk} className="bg-[#111c32] border border-[#1e2e4d] rounded p-2 text-[11px]">
                    <div className="text-slate-400 truncate capitalize">{fk.replace(/_/g, ' ')}</div>
                    <div className="font-semibold text-slate-100 mt-0.5">
                      {fv.status === 'MISSING' ? (
                        <span className="text-amber-400">MISSING</span>
                      ) : (
                        `${fv.points_contributed} pts`
                      )}
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs bg-[#09101f] p-2.5 rounded border border-[#1e2e4d]">
                <div>
                  <span className="text-cyan-400 font-semibold">Recommended Next Action: </span>
                  <span className="text-slate-200">{z.recommended_action}</span>
                </div>
                {z.evidence_summary.length > 0 && (
                  <span className="text-[11px] text-slate-400">{z.evidence_summary.join(' • ')}</span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
