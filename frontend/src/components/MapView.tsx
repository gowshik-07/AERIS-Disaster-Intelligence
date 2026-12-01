import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import { WifiOff } from 'lucide-react';

interface MapViewProps {
  mapData: any;
  heightClass?: string;
}

const PRIORITY_COLORS: Record<string, string> = {
  CRITICAL: '#ef4444',
  HIGH: '#f59e0b',
  MODERATE: '#06b6d4',
  LOW: '#10b981',
};

const ROAD_COLORS: Record<string, string> = {
  open: '#10b981',
  restricted: '#f59e0b',
  blocked: '#ef4444',
  uncertain: '#eab308',
};

export function MapView({ mapData, heightClass = 'h-[520px]' }: MapViewProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layersRef = useRef<Record<string, L.LayerGroup>>({});
  const [tileError, setTileError] = useState(false);

  const [visibleLayers, setVisibleLayers] = useState<Record<string, boolean>>({
    zones: true,
    roads: true,
    blockages: true,
    facilities: true,
    resources: true,
    routes: true,
    detections: true,
    damages: true,
    verification: true,
  });

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [10.805, 78.685],
      zoom: 13,
      zoomControl: true,
    });

    const tileLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
      className: 'aeris-dark-tiles',
    });
    tileLayer.on('tileerror', () => setTileError(true));
    tileLayer.addTo(map);

    const groups: Record<string, L.LayerGroup> = {
      zones: L.layerGroup().addTo(map),
      roads: L.layerGroup().addTo(map),
      routes: L.layerGroup().addTo(map),
      blockages: L.layerGroup().addTo(map),
      facilities: L.layerGroup().addTo(map),
      resources: L.layerGroup().addTo(map),
      detections: L.layerGroup().addTo(map),
      damages: L.layerGroup().addTo(map),
      verification: L.layerGroup().addTo(map),
    };

    mapRef.current = map;
    layersRef.current = groups;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    Object.entries(layersRef.current).forEach(([key, group]) => {
      if (visibleLayers[key]) {
        if (!map.hasLayer(group)) group.addTo(map);
      } else {
        if (map.hasLayer(group)) map.removeLayer(group);
      }
    });
  }, [visibleLayers]);

  useEffect(() => {
    const map = mapRef.current;
    const groups = layersRef.current;
    if (!map || !mapData || !mapData.has_active_scenario) return;

    Object.values(groups).forEach((g) => g.clearLayers());
    const boundsPoints: [number, number][] = [];

    if (mapData.disaster?.center_lat != null && mapData.disaster?.center_lon != null) {
      boundsPoints.push([mapData.disaster.center_lat, mapData.disaster.center_lon]);
    }

    // 1. Priority zones (circles)
    (mapData.priority_zones || []).forEach((z: any) => {
      const level = z.manual_override_level || z.priority_level;
      const score = z.manual_override_score ?? z.priority_score;
      const col = PRIORITY_COLORS[level] || '#06b6d4';
      boundsPoints.push([z.latitude, z.longitude]);
      L.circle([z.latitude, z.longitude], {
        radius: z.radius_m || 350,
        color: col,
        fillColor: col,
        fillOpacity: 0.18,
        weight: 2,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold text-slate-100">${z.name} (${z.zone_code})</div>
            <div>Priority: <b>${level}</b> (${score}/100)</div>
            <div>Confidence: ${(z.confidence * 100).toFixed(0)}% | Uncertainty: ${(z.uncertainty * 100).toFixed(0)}%</div>
            <div>Verification: <b>${z.verification_status}</b> | Provenance: ${z.provenance}</div>
            <div class="text-slate-300">${z.recommended_action}</div>
          </div>`
        )
        .addTo(groups.zones);
    });

    // 2. Road segments
    (mapData.road_segments || []).forEach((seg: any) => {
      const col = ROAD_COLORS[seg.status] || '#64748b';
      L.polyline(
        [
          [seg.from_lat, seg.from_lon],
          [seg.to_lat, seg.to_lon],
        ],
        {
          color: col,
          weight: seg.road_class === 'primary' ? 4 : 3,
          opacity: 0.8,
          dashArray: seg.status === 'uncertain' ? '6 6' : undefined,
        }
      )
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold">${seg.name} (${seg.segment_code})</div>
            <div>Status: <b>${seg.status}</b> (${seg.length_km} km)</div>
            <div>Source: ${seg.source} | Verification: ${seg.verification_status}</div>
          </div>`
        )
        .addTo(groups.roads);
    });

    // 3. Recommended routes
    (mapData.routes || []).forEach((r: any) => {
      const primaryCoords = r.primary_route_geojson?.geometry?.coordinates || [];
      if (primaryCoords.length >= 2) {
        L.polyline(
          primaryCoords.map((c: number[]) => [c[1], c[0]]),
          { color: '#38bdf8', weight: 4, opacity: 0.9 }
        )
          .bindPopup(
            `<div class="text-xs space-y-1">
              <div class="font-bold">Primary Route: ${r.origin_name} → ${r.destination_name}</div>
              <div>Distance: ${r.distance_km} km | Est Time: ${r.estimated_time_min ?? '—'} min</div>
              <div>Engine: ${r.routing_engine} | Verification: ${r.verification_status}</div>
            </div>`
          )
          .addTo(groups.routes);
      }
      const altCoords = r.alternative_route_geojson?.geometry?.coordinates || [];
      if (altCoords.length >= 2) {
        L.polyline(
          altCoords.map((c: number[]) => [c[1], c[0]]),
          { color: '#a855f7', weight: 3, opacity: 0.7, dashArray: '5 5' }
        )
          .bindPopup(`<div class="text-xs"><b>Alternative Route</b> (${r.alternative_distance_km} km)</div>`)
          .addTo(groups.routes);
      }
    });

    // 4. Road blockages
    (mapData.road_blockages || []).forEach((b: any) => {
      boundsPoints.push([b.latitude, b.longitude]);
      L.circleMarker([b.latitude, b.longitude], {
        radius: 8,
        color: '#ef4444',
        fillColor: '#b91c1c',
        fillOpacity: 0.9,
        weight: 2,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold text-red-300">Blockage: ${b.road_name}</div>
            <div>Type: ${b.blockage_type} | Severity: <b>${b.severity}</b></div>
            <div>Verification: ${b.verification_status} | Conf: ${(b.confidence * 100).toFixed(0)}%</div>
            <div>${b.notes}</div>
          </div>`
        )
        .addTo(groups.blockages);
    });

    // 5. Critical facilities
    (mapData.facilities || []).forEach((f: any) => {
      boundsPoints.push([f.latitude, f.longitude]);
      const col = f.operational_status === 'operational' ? '#10b981' : f.operational_status === 'unverified' ? '#eab308' : '#f59e0b';
      L.circleMarker([f.latitude, f.longitude], {
        radius: 7,
        color: '#ffffff',
        fillColor: col,
        fillOpacity: 0.95,
        weight: 2,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold">${f.name}</div>
            <div>Type: ${f.facility_type} | Status: <b>${f.operational_status}</b></div>
            <div>Verification: ${f.verification_status} | Provenance: ${f.provenance}</div>
            <div>Nearest hazard: ${f.distance_to_nearest_hazard_km != null ? `${f.distance_to_nearest_hazard_km} km` : 'N/A'}</div>
          </div>`
        )
        .addTo(groups.facilities);
    });

    // 6. Resources
    (mapData.resources || []).forEach((res: any) => {
      boundsPoints.push([res.latitude, res.longitude]);
      L.circleMarker([res.latitude, res.longitude], {
        radius: 6,
        color: '#06b6d4',
        fillColor: '#0284c7',
        fillOpacity: 0.95,
        weight: 2,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold text-cyan-300">${res.name}</div>
            <div>Type: ${res.resource_type} (${res.available_quantity}/${res.quantity} ${res.unit})</div>
            <div>Base: ${res.location_name} | Status: ${res.availability_status}</div>
          </div>`
        )
        .addTo(groups.resources);
    });

    // 7. Georeferenced Detections
    (mapData.detections || []).forEach((d: any) => {
      if (d.latitude == null || d.longitude == null) return;
      boundsPoints.push([d.latitude, d.longitude]);
      L.circleMarker([d.latitude, d.longitude], {
        radius: 5,
        color: '#38bdf8',
        fillColor: '#22d3ee',
        fillOpacity: 0.85,
        weight: 1.5,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold">Detection: ${d.label}</div>
            <div>Conf: ${(d.confidence * 100).toFixed(1)}% | Mode: ${d.model_mode}</div>
            <div>Verification: ${d.verification_status} | Provenance: ${d.provenance}</div>
          </div>`
        )
        .addTo(groups.detections);
    });

    // 8. Damage assessments
    (mapData.damage_assessments || []).forEach((dmg: any) => {
      if (dmg.latitude == null || dmg.longitude == null) return;
      boundsPoints.push([dmg.latitude, dmg.longitude]);
      L.circleMarker([dmg.latitude, dmg.longitude], {
        radius: 7,
        color: '#f97316',
        fillColor: '#ea580c',
        fillOpacity: 0.8,
        weight: 2,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold text-orange-300">${dmg.asset_name}</div>
            <div>Damage: <b>${dmg.reviewed_damage_level || dmg.damage_level}</b></div>
            <div>Model: ${dmg.model_used} (${dmg.provenance})</div>
            <div>Verification: ${dmg.verification_status}</div>
          </div>`
        )
        .addTo(groups.damages);
    });

    // 9. Active verification targets
    (mapData.verification_targets || []).forEach((t: any) => {
      boundsPoints.push([t.latitude, t.longitude]);
      L.circleMarker([t.latitude, t.longitude], {
        radius: 9,
        color: '#eab308',
        fillOpacity: 0.15,
        weight: 2,
        dashArray: '3 3',
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold text-yellow-300">Verify Target: ${t.target_name}</div>
            <div>VPS: ${t.verification_priority_score}/100 | Task: ${t.task_status} (${t.assigned_method})</div>
          </div>`
        )
        .addTo(groups.verification);
    });

    if (boundsPoints.length > 0) {
      map.fitBounds(L.latLngBounds(boundsPoints), { padding: [32, 32], maxZoom: 15 });
    }
  }, [mapData]);

  const toggle = (key: string) => setVisibleLayers((prev) => ({ ...prev, [key]: !prev[key] }));

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2 bg-[#0d1526] border border-[#1e2e4d] rounded-lg px-3 py-2">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {Object.keys(visibleLayers).map((k) => (
            <label key={k} className="inline-flex items-center gap-1.5 cursor-pointer text-slate-300 capitalize">
              <input
                type="checkbox"
                checked={visibleLayers[k]}
                onChange={() => toggle(k)}
                className="accent-cyan-500 rounded"
              />
              {k}
            </label>
          ))}
        </div>
        {tileError && (
          <div className="inline-flex items-center gap-1.5 text-xs text-amber-300">
            <WifiOff className="w-3.5 h-3.5" />
            Basemap tiles unavailable offline; vector intelligence layers remain active.
          </div>
        )}
      </div>

      <div className="relative rounded-lg overflow-hidden border border-[#1e2e4d]">
        <div ref={containerRef} className={`w-full ${heightClass}`} />
        <div className="absolute bottom-3 left-3 z-[400] bg-[#070c16]/90 border border-[#1e2e4d] rounded px-2.5 py-2 text-[10px] text-slate-300 space-y-1">
          <div className="font-semibold text-slate-200 uppercase">Legend</div>
          <div className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block" /> Critical / Blocked</div>
          <div className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-full bg-amber-500 inline-block" /> High / Restricted / Unverified</div>
          <div className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block" /> Open / Operational / Verified</div>
          <div className="flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-full bg-cyan-400 inline-block" /> Resource / Route / CV Detection</div>
        </div>
      </div>
    </div>
  );
}
