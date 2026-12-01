import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  FileText,
  Layers,
  Map as MapIcon,
  Radio,
  Route,
  Settings,
  ShieldAlert,
  Truck,
  Upload,
} from 'lucide-react';

export type NavTab =
  | 'dashboard'
  | 'upload'
  | 'map'
  | 'damage'
  | 'roads'
  | 'prioritisation'
  | 'resources'
  | 'verification'
  | 'reports'
  | 'settings';

const NAV_ITEMS: { id: NavTab; label: string; icon: any }[] = [
  { id: 'dashboard', label: 'Command Dashboard', icon: Activity },
  { id: 'upload', label: 'Upload & CV Analysis', icon: Upload },
  { id: 'map', label: 'Geospatial Command Map', icon: MapIcon },
  { id: 'damage', label: 'Damage Assessment', icon: AlertTriangle },
  { id: 'roads', label: 'Roads & Critical Facilities', icon: Route },
  { id: 'prioritisation', label: 'Prioritisation Engine', icon: Layers },
  { id: 'resources', label: 'Resources & Routing', icon: Truck },
  { id: 'verification', label: 'Human Verification & Active ID', icon: CheckCircle2 },
  { id: 'reports', label: 'Reports & Geo Exports', icon: FileText },
  { id: 'settings', label: 'Geo Validation & Settings', icon: Settings },
];

interface SidebarProps {
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
}

export function Sidebar({ activeTab, onSelect }: SidebarProps) {
  return (
    <aside className="w-64 shrink-0 bg-[#09101f] border-r border-[#1e2e4d] flex flex-col min-h-screen">
      <div className="px-4 py-4 border-b border-[#1e2e4d]">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
            <Radio className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-wide text-slate-100">AERIS</h1>
            <p className="text-[10px] text-cyan-400 uppercase tracking-wider">Command Intelligence</p>
          </div>
        </div>
        <p className="mt-2 text-[11px] text-slate-400 leading-snug">
          From Disaster Data to Response Decisions.
        </p>
      </div>

      <nav className="flex-1 px-2.5 py-3 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelect(item.id)}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors text-left ${
                active
                  ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/40'
                  : 'text-slate-400 hover:bg-[#111c32] hover:text-slate-200 border border-transparent'
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-3 border-t border-[#1e2e4d] bg-[#070c16]/70">
        <div className="flex items-start gap-2 text-[11px] text-amber-300/90">
          <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-amber-400" />
          <span>Decision-support only. Human review required; no autonomous dispatch.</span>
        </div>
      </div>
    </aside>
  );
}
