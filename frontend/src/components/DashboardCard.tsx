import type { ReactNode } from 'react';

interface DashboardCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: ReactNode;
  accent?: 'red' | 'amber' | 'green' | 'cyan' | 'slate';
}

const ACCENT_MAP = {
  red: 'border-l-red-500 text-red-400',
  amber: 'border-l-amber-500 text-amber-400',
  green: 'border-l-emerald-500 text-emerald-400',
  cyan: 'border-l-cyan-500 text-cyan-400',
  slate: 'border-l-slate-500 text-slate-300',
};

export function DashboardCard({ title, value, subtitle, icon, accent = 'cyan' }: DashboardCardProps) {
  return (
    <div className={`bg-[#0d1526] border border-[#1e2e4d] border-l-4 ${ACCENT_MAP[accent]} rounded-lg p-4`}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">{title}</p>
          <p className="mt-1.5 text-2xl font-bold text-slate-100 tabular-nums">{value}</p>
        </div>
        {icon && <div className="p-2 rounded bg-[#111c32] text-slate-300">{icon}</div>}
      </div>
      {subtitle && <p className="mt-2 text-xs text-slate-400">{subtitle}</p>}
    </div>
  );
}
