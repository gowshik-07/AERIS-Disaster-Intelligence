import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const COLORS = ['#ef4444', '#f59e0b', '#06b6d4', '#10b981', '#8b5cf6', '#64748b'];

interface ChartsProps {
  charts?: {
    damage_distribution: { name: string; value: number }[];
    priority_distribution: { name: string; value: number }[];
    resource_allocation: { name: string; value: number }[];
    detection_confidence: { band: string; count: number }[];
    analysis_timeline: any[];
  };
}

export function DashboardCharts({ charts }: ChartsProps) {
  if (!charts) return null;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
          Damage Classification Distribution
        </h3>
        <div className="h-56">
          {charts.damage_distribution.length === 0 ? (
            <div className="h-full flex items-center justify-center text-xs text-slate-500">
              No damage records yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.damage_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e2e4d" />
                <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0d1526', borderColor: '#1e2e4d', fontSize: 12 }}
                />
                <Bar dataKey="value" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
          Priority-Zone Distribution
        </h3>
        <div className="h-56">
          {charts.priority_distribution.length === 0 ? (
            <div className="h-full flex items-center justify-center text-xs text-slate-500">
              No priority zones ranked yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.priority_distribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  outerRadius={78}
                  label={({ name, value }) => `${name}: ${value}`}
                >
                  {charts.priority_distribution.map((_, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#0d1526', borderColor: '#1e2e4d', fontSize: 12 }}
                />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
          Detection Confidence Bands
        </h3>
        <div className="h-52">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts.detection_confidence}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2e4d" />
              <XAxis dataKey="band" tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <Tooltip
                contentStyle={{ backgroundColor: '#0d1526', borderColor: '#1e2e4d', fontSize: 12 }}
              />
              <Bar dataKey="count" fill="#06b6d4" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
          Resource Capacity & Recommendations
        </h3>
        <div className="h-52">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts.resource_allocation}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2e4d" />
              <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <Tooltip
                contentStyle={{ backgroundColor: '#0d1526', borderColor: '#1e2e4d', fontSize: 12 }}
              />
              <Bar dataKey="value" fill="#10b981" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
