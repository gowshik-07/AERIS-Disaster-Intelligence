import { AlertOctagon, Plus, RefreshCw, RotateCcw, Sparkles } from 'lucide-react';
import type { Disaster } from '../types';

interface NavbarProps {
  disasters: Disaster[];
  selectedDisasterId: number | null;
  onSelectDisaster: (id: number) => void;
  onNewIncident: () => void;
  onSeedDemo: () => void;
  onResetDemo: () => void;
  onRefresh: () => void;
  loading: boolean;
}

export function Navbar({
  disasters,
  selectedDisasterId,
  onSelectDisaster,
  onNewIncident,
  onSeedDemo,
  onResetDemo,
  onRefresh,
  loading,
}: NavbarProps) {
  const active = disasters.find((d) => d.id === selectedDisasterId);

  return (
    <header className="bg-[#0a1222] border-b border-[#1e2e4d]">
      {active?.is_demo && (
        <div className="bg-amber-950/90 border-b border-amber-700/70 px-4 py-1.5 flex items-center justify-center gap-2 text-xs font-semibold text-amber-200">
          <AlertOctagon className="w-4 h-4 text-amber-400 shrink-0" />
          <span>SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS.</span>
        </div>
      )}
      <div className="px-5 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 flex-wrap">
          <label className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Active Incident
          </label>
          <select
            aria-label="Active Incident"
            value={selectedDisasterId ?? ''}
            onChange={(e) => onSelectDisaster(Number(e.target.value))}
            className="bg-[#111c32] border border-[#24385c] text-slate-100 text-xs rounded-md px-3 py-1.5 min-w-[260px] focus:outline-none focus:border-cyan-500"
          >
            {disasters.length === 0 && <option value="">No incident loaded</option>}
            {disasters.map((d) => (
              <option key={d.id} value={d.id}>
                {d.is_demo ? '[SIMULATED] ' : '[LIVE] '}
                {d.name} ({d.disaster_type})
              </option>
            ))}
          </select>

          <button
            onClick={onNewIncident}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-cyan-600 hover:bg-cyan-500 text-white transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            New Incident
          </button>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={onSeedDemo}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-amber-600/20 hover:bg-amber-600/30 border border-amber-500/40 text-amber-300 transition-colors disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Load Demo Scenario
          </button>
          <button
            onClick={onResetDemo}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-[#111c32] hover:bg-[#182644] border border-[#24385c] text-slate-300 transition-colors disabled:opacity-50"
            title="Resets only simulated demo records; live user incidents are preserved"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Demo
          </button>
          <button
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium bg-[#111c32] hover:bg-[#182644] border border-[#24385c] text-slate-300 transition-colors"
            title="Refresh backend state"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Sync
          </button>
        </div>
      </div>
    </header>
  );
}
