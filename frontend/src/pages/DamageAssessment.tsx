import { useState } from 'react';
import { AlertTriangle, Info, Plus } from 'lucide-react';
import { api } from '../services/api';
import type { DamageAssessment } from '../types';
import { ProvenanceBadge, StatusBadge } from '../components/ProvenanceBadge';

interface DamagePageProps {
  disasterId: number | null;
  damages: DamageAssessment[];
  onRefresh: () => void;
  onNotify: (msg: string, kind?: 'ok' | 'err') => void;
}

export function DamageAssessmentPage({ disasterId, damages, onRefresh, onNotify }: DamagePageProps) {
  const [assetName, setAssetName] = useState('');
  const [assetType, setAssetType] = useState('building');
  const [damageLevel, setDamageLevel] = useState('moderate');
  const [lat, setLat] = useState('10.8050');
  const [lon, setLon] = useState('78.6850');
  const [evidence, setEvidence] = useState('');

  if (!disasterId) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-sm text-slate-400">
        Select an incident to inspect or log infrastructure damage assessments.
      </div>
    );
  }

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createManualDamage({
        disaster_id: disasterId,
        asset_type: assetType,
        asset_name: assetName,
        damage_level: damageLevel,
        confidence: 0.9,
        latitude: lat ? Number(lat) : null,
        longitude: lon ? Number(lon) : null,
        evidence_summary: evidence,
      });
      setAssetName('');
      setEvidence('');
      onNotify('Manual damage assessment recorded.');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Failed to record damage assessment', 'err');
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-amber-950/40 border border-amber-700/60 rounded-lg p-3.5 flex items-start gap-2.5 text-xs text-amber-200">
        <Info className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <b>Model Capability & Limitation Disclosure:</b> Generic COCO YOLOv8 detects people and vehicles, NOT structural damage. When no validated structural damage weights are configured via <code>DAMAGE_MODEL_PATH</code>, AERIS uses an explicit visual flood/texture heuristic (<code>HEURISTIC_ESTIMATE</code>) and marks records unverified for operator review.
        </div>
      </div>

      <form onSubmit={handleAdd} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
          <Plus className="w-4 h-4 text-cyan-400" /> Record Verified Field / Manual Damage Observation
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
          <input
            required
            value={assetName}
            onChange={(e) => setAssetName(e.target.value)}
            placeholder="Asset Name (e.g. Ward 4 School)"
            className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
          />
          <select
            value={assetType}
            onChange={(e) => setAssetType(e.target.value)}
            className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
          >
            <option value="building">Building</option>
            <option value="road">Road</option>
            <option value="flood_impact">Flood Impact</option>
            <option value="infrastructure">Infrastructure</option>
          </select>
          <select
            value={damageLevel}
            onChange={(e) => setDamageLevel(e.target.value)}
            className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
          >
            <option value="no_visible_damage">No Visible Damage</option>
            <option value="minor">Minor</option>
            <option value="moderate">Moderate</option>
            <option value="severe">Severe</option>
            <option value="destroyed">Destroyed</option>
            <option value="unknown_unverified">Unknown / Unverified</option>
          </select>
          <input
            type="number"
            step="any"
            value={lat}
            onChange={(e) => setLat(e.target.value)}
            placeholder="Latitude"
            className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
          />
          <input
            type="number"
            step="any"
            value={lon}
            onChange={(e) => setLon(e.target.value)}
            placeholder="Longitude"
            className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <input
            value={evidence}
            onChange={(e) => setEvidence(e.target.value)}
            placeholder="Field observation / evidence notes..."
            className="flex-1 min-w-[240px] bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
          />
          <button type="submit" className="px-4 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white">
            Save Assessment
          </button>
        </div>
      </form>

      <div className="space-y-3">
        {damages.length === 0 ? (
          <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-xs text-slate-400">
            No damage assessments recorded yet.
          </div>
        ) : (
          damages.map((dmg) => (
            <div key={dmg.id} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-400" />
                  <h4 className="text-sm font-semibold text-slate-100">{dmg.asset_name}</h4>
                  <span className="text-[11px] uppercase text-slate-400">({dmg.asset_type})</span>
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  <StatusBadge status={dmg.reviewed_damage_level || dmg.damage_level} />
                  <ProvenanceBadge value={dmg.provenance} />
                  <StatusBadge status={dmg.verification_status} />
                </div>
              </div>
              <p className="text-xs text-slate-300">{dmg.evidence_summary}</p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px] text-slate-400 bg-[#111c32] p-2.5 rounded">
                <div><b>Model Used:</b> {dmg.model_used} (Conf: {(dmg.confidence * 100).toFixed(0)}%, Unc: {(dmg.uncertainty * 100).toFixed(0)}%)</div>
                <div><b>Limitations:</b> {dmg.model_limitations}</div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
