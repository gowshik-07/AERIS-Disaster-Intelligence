import {
  Activity,
  AlertTriangle,
  Building2,
  Cpu,
  MapPin,
  Route,
  ShieldCheck,
  Truck,
  Users,
} from 'lucide-react';
import type { AnalysisJob, DashboardSummary, PriorityZone } from '../types';
import { AgentStatusPanel } from '../components/AgentStatus';
import { DashboardCharts } from '../components/Charts';
import { DashboardCard } from '../components/DashboardCard';
import { ProvenanceBadge, StatusBadge } from '../components/ProvenanceBadge';

interface DashboardProps {
  summary: DashboardSummary | null;
  latestJob: AnalysisJob | null;
  zones: PriorityZone[];
  onSeedDemo: () => void;
  onNavigate: (tab: any) => void;
}

export function DashboardPage({ summary, latestJob, zones, onSeedDemo, onNavigate }: DashboardProps) {
  if (!summary || !summary.has_active_scenario) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-8 text-center space-y-4">
        <Activity className="w-10 h-10 text-cyan-400 mx-auto" />
        <h2 className="text-lg font-semibold text-slate-100">No Active Disaster Scenario Loaded</h2>
        <p className="text-sm text-slate-400 max-w-xl mx-auto">
          Create a new live disaster incident in the top bar or load the explicitly labelled synthetic flood demonstration scenario to explore the full 9-agent pipeline.
        </p>
        <button
          onClick={onSeedDemo}
          className="px-4 py-2 rounded-md bg-amber-600/25 hover:bg-amber-600/35 border border-amber-500/50 text-amber-200 text-sm font-medium"
        >
          Load Simulated Flood Demo Scenario
        </button>
      </div>
    );
  }

  const d = summary.disaster!;
  const k = summary.kpis || {};
  const rt = summary.vision_runtime;

  return (
    <div className="space-y-5">
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h2 className="text-lg font-bold text-slate-100">{d.name}</h2>
            <ProvenanceBadge value={d.provenance} />
            <StatusBadge status={d.status} />
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Type: <span className="text-slate-200 capitalize">{d.disaster_type}</span> • Location:{' '}
            <span className="text-slate-200">{d.location_name}</span> • Updated:{' '}
            <span className="text-slate-300">{new Date(d.updated_at).toLocaleString()}</span>
          </p>
        </div>

        <div className="flex items-center gap-3 text-xs">
          <div className="bg-[#111c32] border border-[#1e2e4d] rounded px-3 py-2">
            <div className="text-[10px] uppercase text-slate-400 flex items-center gap-1">
              <Cpu className="w-3 h-3 text-cyan-400" /> CV Engine
            </div>
            <div className="font-semibold text-slate-200 mt-0.5">
              {rt.yolo_loaded ? `YOLOv8 (${rt.device.toUpperCase()})` : 'OpenCV Fallback (CPU)'}
            </div>
          </div>
          <div className="bg-[#111c32] border border-[#1e2e4d] rounded px-3 py-2">
            <div className="text-[10px] uppercase text-slate-400">Mean Confidence / Uncertainty</div>
            <div className="font-semibold text-slate-200 mt-0.5">
              {((k.avg_confidence ?? 0) * 100).toFixed(0)}% / {((k.avg_uncertainty ?? 1) * 100).toFixed(0)}%
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3.5">
        <DashboardCard
          title="Priority Zones"
          value={k.total_affected_zones ?? 0}
          subtitle={`${k.critical_high_zones ?? 0} Critical / High priority sectors`}
          icon={<MapPin className="w-5 h-5 text-red-400" />}
          accent="red"
        />
        <DashboardCard
          title="CV Detections"
          value={k.total_detections ?? 0}
          subtitle={`People detected: ${k.detected_people ?? 0} (detection count only)`}
          icon={<Users className="w-5 h-5 text-cyan-400" />}
          accent="cyan"
        />
        <DashboardCard
          title="Damage & Road Alerts"
          value={`${k.total_damage_assessments ?? 0} / ${k.road_blockages ?? 0}`}
          subtitle="Damage records / Road blockage reports"
          icon={<AlertTriangle className="w-5 h-5 text-amber-400" />}
          accent="amber"
        />
        <DashboardCard
          title="Resources & Facilities"
          value={`${k.available_resources ?? 0} units`}
          subtitle={`${k.recommended_deployments ?? 0} pending recommendations • ${k.affected_facilities ?? 0}/${k.critical_facilities ?? 0} facilities affected`}
          icon={<Truck className="w-5 h-5 text-emerald-400" />}
          accent="green"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
        <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-3.5 flex items-center justify-between">
          <div>
            <p className="text-[11px] uppercase text-slate-400">Georeferenced Inputs</p>
            <p className="text-base font-semibold text-slate-100 mt-0.5">
              {k.georeferenced_files ?? 0} / {k.total_files ?? 0} files
            </p>
          </div>
          <Building2 className="w-5 h-5 text-cyan-400" />
        </div>
        <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-3.5 flex items-center justify-between">
          <div>
            <p className="text-[11px] uppercase text-slate-400">Latest Analysis Job</p>
            <div className="mt-1">
              {summary.latest_job ? (
                <StatusBadge status={summary.latest_job.state} />
              ) : (
                <span className="text-xs text-slate-400">Not run yet</span>
              )}
            </div>
          </div>
          <Route className="w-5 h-5 text-amber-400" />
        </div>
        <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-3.5 flex items-center justify-between">
          <div>
            <p className="text-[11px] uppercase text-slate-400">Human Review Status</p>
            <button
              onClick={() => onNavigate('verification')}
              className="text-xs text-cyan-400 hover:underline mt-1"
            >
              Open Verification & Audit Queue →
            </button>
          </div>
          <ShieldCheck className="w-5 h-5 text-emerald-400" />
        </div>
      </div>

      <DashboardCharts charts={summary.charts} />

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Top Priority Locations
          </h3>
          <button onClick={() => onNavigate('prioritisation')} className="text-xs text-cyan-400 hover:underline">
            View Full Scoring Breakdown →
          </button>
        </div>
        {zones.length === 0 ? (
          <p className="text-xs text-slate-400">No priority zones computed yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[11px] uppercase text-slate-400 border-b border-[#1e2e4d]">
                <tr>
                  <th className="py-2 pr-3">Zone</th>
                  <th className="py-2 pr-3">Score</th>
                  <th className="py-2 pr-3">Level</th>
                  <th className="py-2 pr-3">Confidence</th>
                  <th className="py-2 pr-3">Missing Factors</th>
                  <th className="py-2">Verification</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1e2e4d]">
                {zones.slice(0, 5).map((z) => (
                  <tr key={z.id} className="hover:bg-[#111c32]/60">
                    <td className="py-2 pr-3 font-medium text-slate-100">{z.name}</td>
                    <td className="py-2 pr-3 font-bold tabular-nums text-slate-100">
                      {z.manual_override_score ?? z.priority_score}
                    </td>
                    <td className="py-2 pr-3">
                      <StatusBadge status={z.manual_override_level || z.priority_level} />
                    </td>
                    <td className="py-2 pr-3 tabular-nums text-slate-300">
                      {(z.confidence * 100).toFixed(0)}%
                    </td>
                    <td className="py-2 pr-3 text-slate-400">
                      {z.missing_factors.length > 0 ? z.missing_factors.join(', ') : 'None'}
                    </td>
                    <td className="py-2">
                      <StatusBadge status={z.verification_status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <AgentStatusPanel job={latestJob} />
    </div>
  );
}
