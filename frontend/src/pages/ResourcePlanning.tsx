import { useState } from 'react';
import { Navigation, Plus, Sparkles, Trash2, Truck } from 'lucide-react';
import { api } from '../services/api';
import type { PriorityZone, Resource, ResourceAssignment, RouteRecommendation } from '../types';
import { ProvenanceBadge, StatusBadge } from '../components/ProvenanceBadge';

interface ResourcePlanningProps {
  disasterId: number | null;
  resources: Resource[];
  assignments: ResourceAssignment[];
  routes: RouteRecommendation[];
  zones: PriorityZone[];
  onRefresh: () => void;
  onNotify: (msg: string, kind?: 'ok' | 'err') => void;
}

export function ResourcePlanningPage({
  disasterId,
  resources,
  assignments,
  routes,
  zones,
  onRefresh,
  onNotify,
}: ResourcePlanningProps) {
  const [name, setName] = useState('');
  const [resType, setResType] = useState('rescue_team');
  const [qty, setQty] = useState('1');
  const [locName, setLocName] = useState('Staging Base');
  const [lat, setLat] = useState('10.7880');
  const [lon, setLon] = useState('78.6650');
  const [cap, setCap] = useState('');

  // Custom route calculation
  const [originName, setOriginName] = useState('West Staging Base');
  const [origLat, setOrigLat] = useState('10.7880');
  const [origLon, setOrigLon] = useState('78.6650');
  const [destName, setDestName] = useState('Target Zone');
  const [destLat, setDestLat] = useState('10.8185');
  const [destLon, setDestLon] = useState('78.6780');
  const [avoidUncertain, setAvoidUncertain] = useState(false);

  if (!disasterId) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-sm text-slate-400">
        Select an incident to manage resources and compute deployment routes.
      </div>
    );
  }

  const handleAddResource = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createResource({
        disaster_id: disasterId,
        name,
        resource_type: resType,
        quantity: Number(qty),
        location_name: locName,
        latitude: Number(lat),
        longitude: Number(lon),
        capability: cap,
      });
      setName('');
      setCap('');
      onNotify('Resource unit added to inventory.');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Failed to add resource', 'err');
    }
  };

  const handleDeleteResource = async (id: number) => {
    try {
      await api.deleteResource(id);
      onNotify('Resource removed.');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Delete failed', 'err');
    }
  };

  const handleRecommend = async () => {
    try {
      const res = await api.recommendPlanning(disasterId);
      onNotify(
        `Recommended ${res.total_allocated} resource allocation(s); ${res.total_shortage_zones} shortage zone(s) flagged.`
      );
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Planning failed', 'err');
    }
  };

  const handleCalcRoute = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.calculateRoute({
        disaster_id: disasterId,
        origin_name: originName,
        origin_lat: Number(origLat),
        origin_lon: Number(origLon),
        destination_name: destName,
        destination_lat: Number(destLat),
        destination_lon: Number(destLon),
        avoid_uncertain_blockages: avoidUncertain,
      });
      onNotify('Route calculated (review route warnings and confidence).');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Route calculation failed', 'err');
    }
  };

  const zoneName = (zid: number) => zones.find((z) => z.id === zid)?.name || `Zone #${zid}`;
  const resName = (rid: number) => resources.find((r) => r.id === rid)?.name || `Resource #${rid}`;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <form onSubmit={handleAddResource} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
            <Truck className="w-4 h-4 text-cyan-400" /> Add Rescue Resource Unit
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Resource Name"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <select
              value={resType}
              onChange={(e) => setResType(e.target.value)}
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            >
              <option value="rescue_team">Rescue Team</option>
              <option value="ambulance">Ambulance</option>
              <option value="boat">Boat</option>
              <option value="medical_supplies">Medical Supplies</option>
              <option value="rescue_equipment">Rescue Equipment</option>
              <option value="drone">Drone</option>
              <option value="emergency_vehicle">Emergency Vehicle</option>
              <option value="shelter_capacity">Temporary Shelter Capacity</option>
            </select>
            <input
              type="number"
              min="1"
              required
              value={qty}
              onChange={(e) => setQty(e.target.value)}
              placeholder="Quantity"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <input
              required
              value={locName}
              onChange={(e) => setLocName(e.target.value)}
              placeholder="Staging Location"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              required
              value={lat}
              onChange={(e) => setLat(e.target.value)}
              placeholder="Latitude"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              required
              value={lon}
              onChange={(e) => setLon(e.target.value)}
              placeholder="Longitude"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div className="flex gap-2">
            <input
              value={cap}
              onChange={(e) => setCap(e.target.value)}
              placeholder="Capability notes..."
              className="flex-1 bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <button type="submit" className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white">
              <Plus className="w-3.5 h-3.5" /> Add Resource
            </button>
          </div>
        </form>

        <form onSubmit={handleCalcRoute} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
            <Navigation className="w-4 h-4 text-emerald-400" /> Route & Deployment Calculator
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <input
              value={originName}
              onChange={(e) => setOriginName(e.target.value)}
              placeholder="Origin Name"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              value={origLat}
              onChange={(e) => setOrigLat(e.target.value)}
              placeholder="Origin Lat"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              value={origLon}
              onChange={(e) => setOrigLon(e.target.value)}
              placeholder="Origin Lon"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              value={destName}
              onChange={(e) => setDestName(e.target.value)}
              placeholder="Destination Name"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              value={destLat}
              onChange={(e) => setDestLat(e.target.value)}
              placeholder="Dest Lat"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              value={destLon}
              onChange={(e) => setDestLon(e.target.value)}
              placeholder="Dest Lon"
              className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="inline-flex items-center gap-1.5 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={avoidUncertain}
                onChange={(e) => setAvoidUncertain(e.target.checked)}
                className="accent-cyan-500"
              />
              Avoid unverified/uncertain blockages
            </label>
            <button type="submit" className="px-3.5 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white">
              Calculate Primary & Alt Route
            </button>
          </div>
        </form>
      </div>

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Resource Inventory ({resources.length})
          </h3>
          <button
            onClick={handleRecommend}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white"
          >
            <Sparkles className="w-3.5 h-3.5" /> Generate Allocation Recommendations
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[11px] uppercase text-slate-400 border-b border-[#1e2e4d]">
              <tr>
                <th className="py-2 pr-3">Code / Name</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Available</th>
                <th className="py-2 pr-3">Staging Base</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Remove</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2e4d]">
              {resources.map((r) => (
                <tr key={r.id}>
                  <td className="py-2 pr-3 font-medium text-slate-100">{r.resource_code} — {r.name}</td>
                  <td className="py-2 pr-3 capitalize text-slate-300">{r.resource_type.replace('_', ' ')}</td>
                  <td className="py-2 pr-3 tabular-nums">{r.available_quantity} / {r.quantity} {r.unit}</td>
                  <td className="py-2 pr-3 text-slate-300">{r.location_name}</td>
                  <td className="py-2 pr-3"><StatusBadge status={r.availability_status} /></td>
                  <td className="py-2">
                    <button
                      onClick={() => handleDeleteResource(r.id)}
                      className="text-red-400 hover:text-red-300"
                      title="Delete resource"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-2.5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Recommended Resource Assignments ({assignments.length})
          </h3>
          {assignments.map((a) => (
            <div key={a.id} className="bg-[#111c32] border border-[#1e2e4d] rounded p-3 text-xs space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-100">
                  {resName(a.resource_id)} → {zoneName(a.priority_zone_id)}
                </span>
                <div className="flex items-center gap-1.5">
                  <StatusBadge status={a.status} />
                  <ProvenanceBadge value={a.provenance} />
                </div>
              </div>
              <p className="text-slate-300">{a.rationale}</p>
              <div className="text-[11px] text-slate-400">
                Distance: {a.distance_km ?? '—'} km • Access: {a.accessibility_status} • {a.alternative_note}
              </div>
            </div>
          ))}
        </div>

        <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-2.5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Calculated Deployment Routes ({routes.length})
          </h3>
          {routes.map((rt) => (
            <div key={rt.id} className="bg-[#111c32] border border-[#1e2e4d] rounded p-3 text-xs space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-100">
                  {rt.origin_name} → {rt.destination_name}
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded bg-sky-950 border border-sky-700/60 text-sky-300">
                  {rt.routing_engine}
                </span>
              </div>
              <div className="text-slate-300">
                Primary: <b>{rt.distance_km} km</b> ({rt.estimated_time_min ?? '—'} min est.) • Confidence: {(rt.route_confidence * 100).toFixed(0)}%
                {rt.alternative_distance_km != null && (
                  <> • Alt: <b>{rt.alternative_distance_km} km</b> ({rt.alternative_time_min ?? '—'} min)</>
                )}
              </div>
              {rt.warnings.length > 0 && (
                <ul className="text-[11px] text-amber-300 list-disc pl-4 space-y-0.5">
                  {rt.warnings.map((w, i) => <li key={i}>{w}</li>)}
                </ul>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
