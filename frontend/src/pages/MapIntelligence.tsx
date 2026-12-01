import { useEffect, useState } from 'react';
import { Filter } from 'lucide-react';
import { api } from '../services/api';
import { MapView } from '../components/MapView';

export function MapIntelligencePage({ disasterId }: { disasterId: number | null }) {
  const [mapData, setMapData] = useState<any>(null);
  const [detectionType, setDetectionType] = useState('');
  const [damageSeverity, setDamageSeverity] = useState('');
  const [priorityLevel, setPriorityLevel] = useState('');
  const [verificationStatus, setVerificationStatus] = useState('');
  const [minConfidence, setMinConfidence] = useState('0');

  const loadMap = async () => {
    if (!disasterId) return;
    const data = await api.getMapData(disasterId, {
      detection_type: detectionType,
      damage_severity: damageSeverity,
      priority_level: priorityLevel,
      verification_status: verificationStatus,
      min_confidence: minConfidence,
    });
    setMapData(data);
  };

  useEffect(() => {
    loadMap();
  }, [disasterId, detectionType, damageSeverity, priorityLevel, verificationStatus, minConfidence]);

  if (!disasterId) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-sm text-slate-400">
        Select or load an incident to inspect the geospatial command map.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-3.5 flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-cyan-300 uppercase">
          <Filter className="w-3.5 h-3.5" /> Filters
        </div>
        <input
          type="text"
          value={detectionType}
          onChange={(e) => setDetectionType(e.target.value)}
          placeholder="Detection class (e.g. person)"
          className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1 text-xs text-slate-200"
        />
        <select
          value={damageSeverity}
          onChange={(e) => setDamageSeverity(e.target.value)}
          className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1 text-xs text-slate-200"
        >
          <option value="">All Damage Severities</option>
          <option value="destroyed">Destroyed</option>
          <option value="severe">Severe</option>
          <option value="moderate">Moderate</option>
          <option value="minor">Minor</option>
          <option value="unknown_unverified">Unknown / Unverified</option>
        </select>
        <select
          value={priorityLevel}
          onChange={(e) => setPriorityLevel(e.target.value)}
          className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1 text-xs text-slate-200"
        >
          <option value="">All Priority Levels</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="HIGH">HIGH</option>
          <option value="MODERATE">MODERATE</option>
          <option value="LOW">LOW</option>
        </select>
        <select
          value={verificationStatus}
          onChange={(e) => setVerificationStatus(e.target.value)}
          className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1 text-xs text-slate-200"
        >
          <option value="">All Verification States</option>
          <option value="confirmed">Confirmed</option>
          <option value="unverified">Unverified</option>
          <option value="modified">Modified</option>
          <option value="flagged">Flagged</option>
        </select>
        <label className="text-xs text-slate-300 flex items-center gap-1.5">
          Min Conf:
          <input
            type="number"
            step="0.1"
            min="0"
            max="1"
            value={minConfidence}
            onChange={(e) => setMinConfidence(e.target.value)}
            className="w-16 bg-[#111c32] border border-[#24385c] rounded px-2 py-1 text-xs"
          />
        </label>
      </div>

      <MapView mapData={mapData} heightClass="h-[580px]" />
    </div>
  );
}
