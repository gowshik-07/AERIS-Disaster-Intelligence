import { useState } from 'react';
import { Building2, Plus, Route, Upload } from 'lucide-react';
import { api } from '../services/api';
import type { CriticalFacility, RoadBlockage, RoadSegment } from '../types';
import { ProvenanceBadge, StatusBadge } from '../components/ProvenanceBadge';

interface RoadAnalysisProps {
  disasterId: number | null;
  segments: RoadSegment[];
  blockages: RoadBlockage[];
  facilities: CriticalFacility[];
  onRefresh: () => void;
  onNotify: (msg: string, kind?: 'ok' | 'err') => void;
}

export function RoadAnalysisPage({
  disasterId,
  segments,
  blockages,
  facilities,
  onRefresh,
  onNotify,
}: RoadAnalysisProps) {
  const [roadName, setRoadName] = useState('');
  const [blkType, setBlkType] = useState('floodwater');
  const [blkSeverity, setBlkSeverity] = useState('uncertain');
  const [blkLat, setBlkLat] = useState('10.8055');
  const [blkLon, setBlkLon] = useState('78.6855');

  const [facName, setFacName] = useState('');
  const [facType, setFacType] = useState('hospital');
  const [facLat, setFacLat] = useState('10.8120');
  const [facLon, setFacLon] = useState('78.6820');
  const [facSearch, setFacSearch] = useState('');

  if (!disasterId) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-sm text-slate-400">
        Select an incident to inspect road accessibility and critical facilities.
      </div>
    );
  }

  const handleReportBlockage = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createRoadBlockage({
        disaster_id: disasterId,
        road_name: roadName,
        blockage_type: blkType,
        severity: blkSeverity,
        latitude: Number(blkLat),
        longitude: Number(blkLon),
      });
      setRoadName('');
      onNotify('Road blockage report logged (marked unverified until confirmed).');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Failed to report blockage', 'err');
    }
  };

  const handleAddFacility = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createFacility({
        disaster_id: disasterId,
        name: facName,
        facility_type: facType,
        latitude: Number(facLat),
        longitude: Number(facLon),
        operational_status: 'unverified',
      });
      setFacName('');
      onNotify('Critical facility added (operational status defaults to unverified).');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Failed to add facility', 'err');
    }
  };

  const handleImportFacilities = async (file?: File) => {
    if (!file) return;
    try {
      const res = await api.importFacilities(disasterId, file);
      onNotify(`Imported ${res.imported_count} critical facility/ies (unverified).`);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Import failed', 'err');
    }
  };

  const handleStatusChange = async (facId: number, status: string) => {
    try {
      await api.updateFacilityStatus(facId, {
        operational_status: status,
        verification_status: 'confirmed',
      });
      onNotify('Facility operational status updated and human-verified.');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Failed to update facility', 'err');
    }
  };

  const filteredFacilities = facilities.filter((f) =>
    facSearch ? f.name.toLowerCase().includes(facSearch.toLowerCase()) || f.facility_type.includes(facSearch.toLowerCase()) : true
  );

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <form onSubmit={handleReportBlockage} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
            <Route className="w-4 h-4 text-red-400" /> Report Road Blockage / Obstacle
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <input
              required
              value={roadName}
              onChange={(e) => setRoadName(e.target.value)}
              placeholder="Road Name"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <select
              value={blkType}
              onChange={(e) => setBlkType(e.target.value)}
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            >
              <option value="floodwater">Floodwater</option>
              <option value="debris">Debris</option>
              <option value="bridge_damage">Bridge Damage</option>
              <option value="landslide">Landslide</option>
              <option value="obstacle_unconfirmed">Obstacle (Unconfirmed)</option>
            </select>
            <select
              value={blkSeverity}
              onChange={(e) => setBlkSeverity(e.target.value)}
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            >
              <option value="uncertain">Uncertain</option>
              <option value="passable_with_caution">Passable with Caution</option>
              <option value="restricted">Restricted</option>
              <option value="impassable">Impassable</option>
            </select>
            <div className="flex gap-2">
              <input
                type="number"
                step="any"
                required
                value={blkLat}
                onChange={(e) => setBlkLat(e.target.value)}
                placeholder="Lat"
                className="w-1/2 bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
              />
              <input
                type="number"
                step="any"
                required
                value={blkLon}
                onChange={(e) => setBlkLon(e.target.value)}
                placeholder="Lon"
                className="w-1/2 bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
              />
            </div>
          </div>
          <button type="submit" className="px-3.5 py-1.5 rounded bg-red-600/80 hover:bg-red-600 text-xs font-semibold text-white">
            Log Road Blockage
          </button>
        </form>

        <form onSubmit={handleAddFacility} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
              <Building2 className="w-4 h-4 text-cyan-400" /> Add / Import Critical Facilities
            </h3>
            <label className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#111c32] border border-[#24385c] text-xs text-cyan-300 cursor-pointer hover:bg-[#182644]">
              <Upload className="w-3.5 h-3.5" />
              Import CSV / GeoJSON
              <input
                type="file"
                accept=".csv,.geojson,.json"
                className="hidden"
                onChange={(e) => handleImportFacilities(e.target.files?.[0])}
              />
            </label>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <input
              required
              value={facName}
              onChange={(e) => setFacName(e.target.value)}
              placeholder="Facility Name"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <select
              value={facType}
              onChange={(e) => setFacType(e.target.value)}
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            >
              <option value="hospital">Hospital</option>
              <option value="clinic">Clinic</option>
              <option value="fire_station">Fire Station</option>
              <option value="police_station">Police Station</option>
              <option value="shelter">Shelter</option>
              <option value="eoc">Emergency Response Centre</option>
              <option value="water">Water Facility</option>
              <option value="power">Power Infrastructure</option>
            </select>
            <input
              type="number"
              step="any"
              required
              value={facLat}
              onChange={(e) => setFacLat(e.target.value)}
              placeholder="Latitude"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              required
              value={facLon}
              onChange={(e) => setFacLon(e.target.value)}
              placeholder="Longitude"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
          </div>
          <button type="submit" className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white">
            <Plus className="w-3.5 h-3.5" /> Add Facility
          </button>
        </form>
      </div>

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Critical Facilities ({filteredFacilities.length})
          </h3>
          <input
            value={facSearch}
            onChange={(e) => setFacSearch(e.target.value)}
            placeholder="Search facilities..."
            className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1 text-xs text-slate-200"
          />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[11px] uppercase text-slate-400 border-b border-[#1e2e4d]">
              <tr>
                <th className="py-2 pr-3">Name</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Nearest Hazard</th>
                <th className="py-2 pr-3">Operational Status</th>
                <th className="py-2 pr-3">Verification</th>
                <th className="py-2">Update Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2e4d]">
              {filteredFacilities.map((f) => (
                <tr key={f.id}>
                  <td className="py-2 pr-3 font-medium text-slate-100">{f.name}</td>
                  <td className="py-2 pr-3 capitalize text-slate-300">{f.facility_type.replace('_', ' ')}</td>
                  <td className="py-2 pr-3 tabular-nums text-slate-300">
                    {f.distance_to_nearest_hazard_km != null ? `${f.distance_to_nearest_hazard_km} km` : '—'}
                  </td>
                  <td className="py-2 pr-3"><StatusBadge status={f.operational_status} /></td>
                  <td className="py-2 pr-3"><StatusBadge status={f.verification_status} /></td>
                  <td className="py-2">
                    <select
                      aria-label={`Status for ${f.name}`}
                      value={f.operational_status}
                      onChange={(e) => handleStatusChange(f.id, e.target.value)}
                      className="bg-[#111c32] border border-[#24385c] rounded px-2 py-1 text-xs text-slate-200"
                    >
                      <option value="unverified">Unverified</option>
                      <option value="operational">Operational</option>
                      <option value="partially_operational">Partially Operational</option>
                      <option value="disrupted">Disrupted</option>
                      <option value="damaged">Damaged</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 mb-3">
            Road Network Segments ({segments.length})
          </h3>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {segments.map((s) => (
              <div key={s.id} className="bg-[#111c32] border border-[#1e2e4d] rounded p-2.5 flex items-center justify-between gap-2 text-xs">
                <div>
                  <div className="font-medium text-slate-100">{s.name} ({s.segment_code})</div>
                  <div className="text-[11px] text-slate-400">{s.length_km} km • {s.source}</div>
                </div>
                <div className="flex items-center gap-1.5">
                  <StatusBadge status={s.status} />
                  <StatusBadge status={s.verification_status} />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 mb-3">
            Road Blockage Reports ({blockages.length})
          </h3>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {blockages.map((b) => (
              <div key={b.id} className="bg-[#111c32] border border-[#1e2e4d] rounded p-2.5 space-y-1 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-100">{b.road_name}</span>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge status={b.severity} />
                    <ProvenanceBadge value={b.provenance} />
                  </div>
                </div>
                <div className="text-[11px] text-slate-400">
                  {b.blockage_type} • Conf {(b.confidence * 100).toFixed(0)}% • Verification: {b.verification_status}
                </div>
                {b.notes && <div className="text-[11px] text-slate-300">{b.notes}</div>}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
