import { useState } from 'react';
import { Check, Compass, Flag, RefreshCw, X } from 'lucide-react';
import { api } from '../services/api';
import type {
  ActiveVerificationTarget,
  DamageAssessment,
  Detection,
  PriorityZone,
  ResourceAssignment,
  RoadBlockage,
  VerificationRecord,
} from '../types';
import { StatusBadge } from '../components/ProvenanceBadge';

interface VerificationProps {
  disasterId: number | null;
  detections: Detection[];
  damages: DamageAssessment[];
  blockages: RoadBlockage[];
  zones: PriorityZone[];
  assignments: ResourceAssignment[];
  verifications: VerificationRecord[];
  activeTargets: ActiveVerificationTarget[];
  onRefresh: () => void;
  onNotify: (msg: string, kind?: 'ok' | 'err') => void;
}

export function VerificationPage({
  disasterId,
  detections,
  damages,
  blockages,
  zones,
  assignments,
  verifications,
  activeTargets,
  onRefresh,
  onNotify,
}: VerificationProps) {
  const [reviewer, setReviewer] = useState('Command Operator');
  const [notes, setNotes] = useState('');
  const [entityTab, setEntityTab] = useState<'damage_assessment' | 'detection' | 'road_blockage' | 'resource_assignment' | 'priority_zone'>('damage_assessment');

  if (!disasterId) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-sm text-slate-400">
        Select an incident to review AI findings and rank active verification targets.
      </div>
    );
  }

  const submitAction = async (entityType: string, entityId: number, action: string, reviewedPayload?: any) => {
    try {
      await api.submitVerification({
        disaster_id: disasterId,
        entity_type: entityType,
        entity_id: entityId,
        action,
        reviewed_payload: reviewedPayload,
        reviewer_name: reviewer,
        notes: notes || `${action} via verification console`,
      });
      setNotes('');
      onNotify(`${action} logged in audit history (original AI output preserved).`);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Verification failed', 'err');
    }
  };

  const handleTaskTarget = async (targetId: number, method: string, status: string) => {
    try {
      await api.updateActiveTarget(targetId, {
        assigned_method: method,
        task_status: status,
      });
      onNotify(`Target marked for ${method.replace('_', ' ')} (${status}).`);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Failed to update target', 'err');
    }
  };

  const handleRecompute = async () => {
    try {
      await api.recomputeActiveTargets(disasterId);
      onNotify('Active verification targets recomputed.');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Recompute failed', 'err');
    }
  };

  const renderQueue = () => {
    let items: { id: number; title: string; detail: string; status: string }[] = [];
    if (entityTab === 'damage_assessment') {
      items = damages.map((d) => ({
        id: d.id,
        title: `${d.asset_name} (${d.reviewed_damage_level || d.damage_level})`,
        detail: `${d.model_used} • Conf ${(d.confidence * 100).toFixed(0)}%`,
        status: d.verification_status,
      }));
    } else if (entityTab === 'detection') {
      items = detections.slice(0, 20).map((d) => ({
        id: d.id,
        title: `${d.label} (${(d.confidence * 100).toFixed(0)}%)`,
        detail: `${d.model_mode} • ${d.georeferenced ? 'Georeferenced' : 'Ungeoreferenced'}`,
        status: d.verification_status,
      }));
    } else if (entityTab === 'road_blockage') {
      items = blockages.map((b) => ({
        id: b.id,
        title: `${b.road_name} (${b.severity})`,
        detail: `${b.blockage_type} • ${b.source}`,
        status: b.verification_status,
      }));
    } else if (entityTab === 'resource_assignment') {
      items = assignments.map((a) => ({
        id: a.id,
        title: `Resource #${a.resource_id} → Zone #${a.priority_zone_id}`,
        detail: a.rationale,
        status: a.verification_status,
      }));
    } else {
      items = zones.map((z) => ({
        id: z.id,
        title: `${z.name} (${z.manual_override_level || z.priority_level} ${z.manual_override_score ?? z.priority_score})`,
        detail: z.rationale,
        status: z.verification_status,
      }));
    }

    return items.map((item) => (
      <div key={item.id} className="bg-[#111c32] border border-[#1e2e4d] rounded p-3 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-[220px] flex-1">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-100">{item.title}</span>
            <StatusBadge status={item.status} />
          </div>
          <p className="text-[11px] text-slate-400 mt-0.5">{item.detail}</p>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            onClick={() => submitAction(entityTab, item.id, 'CONFIRM')}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-700/70 hover:bg-emerald-600 text-xs text-white"
          >
            <Check className="w-3 h-3" /> Confirm
          </button>
          <button
            onClick={() => submitAction(entityTab, item.id, 'FLAG_INVESTIGATION')}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-amber-700/70 hover:bg-amber-600 text-xs text-white"
          >
            <Flag className="w-3 h-3" /> Flag
          </button>
          <button
            onClick={() => submitAction(entityTab, item.id, 'REJECT')}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-red-800/70 hover:bg-red-700 text-xs text-white"
          >
            <X className="w-3 h-3" /> Reject
          </button>
        </div>
      </div>
    ));
  };

  return (
    <div className="space-y-5">
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-100 flex items-center gap-1.5">
              <Compass className="w-4 h-4 text-amber-400" /> Active Verification Priority Ranking ("Verify Next")
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Transparent Verification Priority Score combining uncertainty, potential impact, and decision relevance (heuristic ranking; manual drone/field tasking only).
            </p>
          </div>
          <button
            onClick={handleRecompute}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#111c32] border border-[#24385c] text-xs text-cyan-300 hover:bg-[#182644]"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Recompute Ranking
          </button>
        </div>

        <div className="space-y-2.5">
          {activeTargets.map((t) => (
            <div key={t.id} className="bg-[#111c32] border border-[#1e2e4d] rounded p-3 flex flex-wrap items-center justify-between gap-3">
              <div className="flex-1 min-w-[260px] space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-bold text-slate-100">{t.target_name}</span>
                  <span className="px-2 py-0.5 rounded bg-amber-950 border border-amber-700/60 text-amber-300 text-[10px] font-bold">
                    VPS {t.verification_priority_score}/100
                  </span>
                  <StatusBadge status={t.task_status} />
                </div>
                <p className="text-xs text-slate-300">{t.explanation}</p>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <button
                  onClick={() => handleTaskTarget(t.id, 'drone_observation', 'TASKED_MANUAL')}
                  className="px-2.5 py-1 rounded bg-cyan-700/60 hover:bg-cyan-600 text-xs text-white"
                >
                  Mark for Drone Check
                </button>
                <button
                  onClick={() => handleTaskTarget(t.id, 'field_verification', 'TASKED_MANUAL')}
                  className="px-2.5 py-1 rounded bg-indigo-700/60 hover:bg-indigo-600 text-xs text-white"
                >
                  Mark for Field Team
                </button>
                <button
                  onClick={() => handleTaskTarget(t.id, t.assigned_method === 'unassigned' ? 'field_verification' : t.assigned_method, 'COMPLETED')}
                  className="px-2.5 py-1 rounded bg-emerald-700/60 hover:bg-emerald-600 text-xs text-white"
                >
                  Mark Verified
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Human-in-the-Loop Verification Queue
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            <input
              value={reviewer}
              onChange={(e) => setReviewer(e.target.value)}
              placeholder="Reviewer Name"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1 text-xs text-slate-100"
            />
            <input
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Review notes..."
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1 text-xs text-slate-100 w-52"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5 border-b border-[#1e2e4d] pb-2">
          {(['damage_assessment', 'detection', 'road_blockage', 'priority_zone', 'resource_assignment'] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setEntityTab(tab)}
              className={`px-3 py-1 rounded text-xs font-medium capitalize ${
                entityTab === tab ? 'bg-cyan-600 text-white' : 'bg-[#111c32] text-slate-400 hover:text-slate-200'
              }`}
            >
              {tab.replace('_', ' ')}
            </button>
          ))}
        </div>

        <div className="space-y-2 max-h-80 overflow-y-auto">{renderQueue()}</div>
      </div>

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 mb-3">
          Verification Audit Log ({verifications.length})
        </h3>
        <div className="space-y-2 max-h-56 overflow-y-auto text-xs">
          {verifications.map((v) => (
            <div key={v.id} className="bg-[#111c32] border border-[#1e2e4d] rounded p-2.5 flex flex-wrap justify-between gap-2">
              <div>
                <span className="font-semibold text-slate-100">
                  {v.action} {v.entity_type} #{v.entity_id}
                </span>{' '}
                by <span className="text-cyan-300">{v.reviewer_name}</span>
                {v.notes && <p className="text-slate-400 mt-0.5">{v.notes}</p>}
              </div>
              <span className="text-[11px] text-slate-500">{new Date(v.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
