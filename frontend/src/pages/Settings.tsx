import { useState } from 'react';
import { CheckCircle2, Ruler, ShieldAlert } from 'lucide-react';
import { api } from '../services/api';
import type { DashboardSummary } from '../types';

export function SettingsPage({
  disasterId,
  summary,
  onNotify,
}: {
  disasterId: number | null;
  summary: DashboardSummary | null;
  onNotify: (msg: string, kind?: 'ok' | 'err') => void;
}) {
  const [label, setLabel] = useState('GCP-01');
  const [predLat, setPredLat] = useState('10.80500');
  const [predLon, setPredLon] = useState('78.68500');
  const [gtLat, setGtLat] = useState('10.80504');
  const [gtLon, setGtLon] = useState('78.68503');
  const [valResult, setValResult] = useState<any>(null);

  const handleValidate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!disasterId) return;
    try {
      const res = await api.validateGeorefGcp({
        disaster_id: disasterId,
        samples: [
          {
            label,
            predicted_lat: Number(predLat),
            predicted_lon: Number(predLon),
            ground_truth_lat: Number(gtLat),
            ground_truth_lon: Number(gtLon),
          },
        ],
      });
      setValResult(res);
      onNotify(`GCP validation computed: mean error ${res.mean_positional_error_m} m.`);
    } catch (err: any) {
      onNotify(err.message || 'Validation failed', 'err');
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-2 text-xs">
        <h2 className="text-sm font-bold uppercase tracking-wider text-slate-100 flex items-center gap-1.5">
          <ShieldAlert className="w-4 h-4 text-cyan-400" /> System Runtime & Epistemic Capabilities
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
          <div className="bg-[#111c32] p-3 rounded border border-[#1e2e4d] space-y-1">
            <div className="font-semibold text-slate-200">Computer Vision Runtime</div>
            <div className="text-slate-400">
              Ultralytics Installed: <b>{String(summary?.vision_runtime?.ultralytics_installed ?? false)}</b> • YOLO Loaded:{' '}
              <b>{String(summary?.vision_runtime?.yolo_loaded ?? false)}</b> • Fallback Active:{' '}
              <b>{String(summary?.vision_runtime?.fallback_active ?? true)}</b>
            </div>
            <div className="text-slate-400">{summary?.vision_runtime?.capability_note}</div>
          </div>
          <div className="bg-[#111c32] p-3 rounded border border-[#1e2e4d] space-y-1">
            <div className="font-semibold text-slate-200">10-Metre Georeferencing Target Policy</div>
            <div className="text-slate-400">
              AERIS never assumes NavIC positioning or claims 10-metre accuracy unless ground-truth Ground Control Points (GCPs) are submitted and measured below.
            </div>
          </div>
        </div>
      </div>

      {disasterId && (
        <form onSubmit={handleValidate} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
            <Ruler className="w-4 h-4 text-emerald-400" /> Georeferencing Positional Error Validator (WGS84 Geodesic)
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-5 gap-2.5">
            <input
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="GCP Label"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              value={predLat}
              onChange={(e) => setPredLat(e.target.value)}
              placeholder="Predicted Lat"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              value={predLon}
              onChange={(e) => setPredLon(e.target.value)}
              placeholder="Predicted Lon"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              value={gtLat}
              onChange={(e) => setGtLat(e.target.value)}
              placeholder="Ground Truth Lat"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              value={gtLon}
              onChange={(e) => setGtLon(e.target.value)}
              placeholder="Ground Truth Lon"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
          <button type="submit" className="px-3.5 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white">
            Measure Positional Error
          </button>

          {valResult && (
            <div className="bg-[#111c32] border border-[#1e2e4d] rounded p-3 text-xs space-y-1">
              <div className="flex items-center gap-2 font-semibold text-slate-100">
                <CheckCircle2 className={`w-4 h-4 ${valResult.target_10m_achieved ? 'text-emerald-400' : 'text-red-400'}`} />
                Mean Error: {valResult.mean_positional_error_m} m | Median: {valResult.median_positional_error_m} m | Samples:{' '}
                {valResult.sample_count} | 10m Target Achieved: {valResult.target_10m_achieved ? 'YES' : 'NO'}
              </div>
              <div className="text-slate-400">{valResult.validation_methodology}</div>
            </div>
          )}
        </form>
      )}
    </div>
  );
}
