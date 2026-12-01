import { useCallback, useEffect, useState } from 'react';
import { api } from './services/api';
import type {
  ActiveVerificationTarget,
  AnalysisJob,
  CriticalFacility,
  DamageAssessment,
  DashboardSummary,
  Detection,
  Disaster,
  PriorityZone,
  Report,
  Resource,
  ResourceAssignment,
  RoadBlockage,
  RoadSegment,
  RouteRecommendation,
  UploadedFile,
  VerificationRecord,
} from './types';
import { Navbar } from './components/Navbar';
import { Sidebar, type NavTab } from './components/Sidebar';
import { DamageAssessmentPage } from './pages/DamageAssessment';
import { DashboardPage } from './pages/Dashboard';
import { MapIntelligencePage } from './pages/MapIntelligence';
import { PrioritisationPage } from './pages/Prioritisation';
import { ReportsPage } from './pages/Reports';
import { ResourcePlanningPage } from './pages/ResourcePlanning';
import { RoadAnalysisPage } from './pages/RoadAnalysis';
import { SettingsPage } from './pages/Settings';
import { UploadAnalysisPage } from './pages/UploadAnalysis';
import { VerificationPage } from './pages/Verification';

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard');
  const [disasters, setDisasters] = useState<Disaster[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState<{ msg: string; kind: 'ok' | 'err' } | null>(null);

  // New Incident modal
  const [showNewModal, setShowNewModal] = useState(false);
  const [newName, setNewName] = useState('');
  const [newType, setNewType] = useState('flood');
  const [newLoc, setNewLoc] = useState('');
  const [newLat, setNewLat] = useState('');
  const [newLon, setNewLon] = useState('');

  // Active scenario state
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [jobs, setJobs] = useState<AnalysisJob[]>([]);
  const [detections, setDetections] = useState<Detection[]>([]);
  const [damages, setDamages] = useState<DamageAssessment[]>([]);
  const [segments, setSegments] = useState<RoadSegment[]>([]);
  const [blockages, setBlockages] = useState<RoadBlockage[]>([]);
  const [facilities, setFacilities] = useState<CriticalFacility[]>([]);
  const [zones, setZones] = useState<PriorityZone[]>([]);
  const [resources, setResources] = useState<Resource[]>([]);
  const [assignments, setAssignments] = useState<ResourceAssignment[]>([]);
  const [routes, setRoutes] = useState<RouteRecommendation[]>([]);
  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [activeTargets, setActiveTargets] = useState<ActiveVerificationTarget[]>([]);
  const [reports, setReports] = useState<Report[]>([]);

  const notify = useCallback((msg: string, kind: 'ok' | 'err' = 'ok') => {
    setToast({ msg, kind });
    setTimeout(() => setToast(null), 5000);
  }, []);

  const loadDisasters = useCallback(async (preferId?: number) => {
    const list = await api.listDisasters();
    setDisasters(list);
    if (preferId && list.some((d) => d.id === preferId)) {
      setSelectedId(preferId);
      return preferId;
    }
    if (selectedId && list.some((d) => d.id === selectedId)) {
      return selectedId;
    }
    const firstId = list[0]?.id ?? null;
    setSelectedId(firstId);
    return firstId;
  }, [selectedId]);

  const loadScenarioData = useCallback(async (did: number | null) => {
    setLoading(true);
    try {
      const sum = await api.getDashboardSummary(did ?? undefined);
      setSummary(sum);
      if (!did) {
        setFiles([]);
        setJobs([]);
        setDetections([]);
        setDamages([]);
        setSegments([]);
        setBlockages([]);
        setFacilities([]);
        setZones([]);
        setResources([]);
        setAssignments([]);
        setRoutes([]);
        setVerifications([]);
        setActiveTargets([]);
        setReports([]);
        return;
      }

      const [f, j, det, dmg, seg, blk, fac, pz, res, asg, rt, ver, act, rep] = await Promise.all([
        api.listFiles(did),
        api.listAnalysisJobs(did),
        api.listDetections(did),
        api.listDamageAssessments(did),
        api.listRoadSegments(did),
        api.listRoadBlockages(did),
        api.listFacilities(did),
        api.listPriorityZones(did),
        api.listResources(did),
        api.listAssignments(did),
        api.listRoutes(did),
        api.listVerifications(did),
        api.listActiveTargets(did),
        api.listReports(did),
      ]);
      setFiles(f);
      setJobs(j);
      setDetections(det);
      setDamages(dmg);
      setSegments(seg);
      setBlockages(blk);
      setFacilities(fac);
      setZones(pz);
      setResources(res);
      setAssignments(asg);
      setRoutes(rt);
      setVerifications(ver);
      setActiveTargets(act);
      setReports(rep);
    } catch (err: any) {
      notify(err.message || 'Failed to sync backend state', 'err');
    } finally {
      setLoading(false);
    }
  }, [notify]);

  const refreshAll = useCallback(async () => {
    const did = await loadDisasters();
    await loadScenarioData(did);
  }, [loadDisasters, loadScenarioData]);

  useEffect(() => {
    loadDisasters().then((did) => loadScenarioData(did));
  }, []);

  useEffect(() => {
    if (selectedId !== null) {
      loadScenarioData(selectedId);
    }
  }, [selectedId]);

  const handleSeedDemo = async () => {
    setLoading(true);
    try {
      const res = await api.seedDemo();
      const did = await loadDisasters(res.disaster_id);
      await loadScenarioData(did);
      notify('Simulated flood demonstration scenario ready.');
    } catch (err: any) {
      notify(err.message || 'Demo seed failed', 'err');
    } finally {
      setLoading(false);
    }
  };

  const handleResetDemo = async () => {
    setLoading(true);
    try {
      const res = await api.resetDemo(true);
      const nextId = res.reseeded?.disaster_id;
      const did = await loadDisasters(nextId);
      await loadScenarioData(did);
      notify('Demo scenario reset cleanly (live user incidents preserved).');
    } catch (err: any) {
      notify(err.message || 'Demo reset failed', 'err');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateIncident = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await api.createDisaster({
        name: newName,
        disaster_type: newType,
        location_name: newLoc,
        center_lat: newLat ? Number(newLat) : null,
        center_lon: newLon ? Number(newLon) : null,
      });
      setShowNewModal(false);
      setNewName('');
      setNewLoc('');
      const did = await loadDisasters(created.id);
      await loadScenarioData(did);
      notify(`Created live incident "${created.name}".`);
    } catch (err: any) {
      notify(err.message || 'Failed to create incident', 'err');
    }
  };

  const activeDisaster = disasters.find((d) => d.id === selectedId) || null;
  const latestJob = jobs[0] || null;

  return (
    <div className="min-h-screen flex bg-[#070c16] text-slate-100">
      <Sidebar activeTab={activeTab} onSelect={setActiveTab} />

      <div className="flex-1 flex flex-col min-w-0">
        <Navbar
          disasters={disasters}
          selectedDisasterId={selectedId}
          onSelectDisaster={setSelectedId}
          onNewIncident={() => setShowNewModal(true)}
          onSeedDemo={handleSeedDemo}
          onResetDemo={handleResetDemo}
          onRefresh={refreshAll}
          loading={loading}
        />

        {toast && (
          <div
            className={`mx-5 mt-3 px-4 py-2 rounded border text-xs font-medium ${
              toast.kind === 'err'
                ? 'bg-red-950/90 border-red-700 text-red-200'
                : 'bg-emerald-950/90 border-emerald-700 text-emerald-200'
            }`}
          >
            {toast.msg}
          </div>
        )}

        <main className="flex-1 p-5 overflow-y-auto">
          {activeTab === 'dashboard' && (
            <DashboardPage
              summary={summary}
              latestJob={latestJob}
              zones={zones}
              onSeedDemo={handleSeedDemo}
              onNavigate={setActiveTab}
            />
          )}
          {activeTab === 'upload' && (
            <UploadAnalysisPage
              disasterId={selectedId}
              files={files}
              detections={detections}
              latestJob={latestJob}
              onRefresh={refreshAll}
              onNotify={notify}
            />
          )}
          {activeTab === 'map' && <MapIntelligencePage disasterId={selectedId} />}
          {activeTab === 'damage' && (
            <DamageAssessmentPage
              disasterId={selectedId}
              damages={damages}
              onRefresh={refreshAll}
              onNotify={notify}
            />
          )}
          {activeTab === 'roads' && (
            <RoadAnalysisPage
              disasterId={selectedId}
              segments={segments}
              blockages={blockages}
              facilities={facilities}
              onRefresh={refreshAll}
              onNotify={notify}
            />
          )}
          {activeTab === 'prioritisation' && (
            <PrioritisationPage
              disaster={activeDisaster}
              zones={zones}
              onRefresh={refreshAll}
              onNotify={notify}
            />
          )}
          {activeTab === 'resources' && (
            <ResourcePlanningPage
              disasterId={selectedId}
              resources={resources}
              assignments={assignments}
              routes={routes}
              zones={zones}
              onRefresh={refreshAll}
              onNotify={notify}
            />
          )}
          {activeTab === 'verification' && (
            <VerificationPage
              disasterId={selectedId}
              detections={detections}
              damages={damages}
              blockages={blockages}
              zones={zones}
              assignments={assignments}
              verifications={verifications}
              activeTargets={activeTargets}
              onRefresh={refreshAll}
              onNotify={notify}
            />
          )}
          {activeTab === 'reports' && (
            <ReportsPage
              disasterId={selectedId}
              reports={reports}
              onRefresh={refreshAll}
              onNotify={notify}
            />
          )}
          {activeTab === 'settings' && (
            <SettingsPage disasterId={selectedId} summary={summary} onNotify={notify} />
          )}
        </main>
      </div>

      {showNewModal && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <form
            onSubmit={handleCreateIncident}
            className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-5 w-full max-w-md space-y-3"
          >
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-100">
              Create Live Disaster Incident
            </h3>
            <input
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Incident Name (e.g. River Basin Flood 2026)"
              className="w-full bg-[#111c32] border border-[#24385c] rounded px-3 py-2 text-xs text-slate-100"
            />
            <select
              value={newType}
              onChange={(e) => setNewType(e.target.value)}
              className="w-full bg-[#111c32] border border-[#24385c] rounded px-3 py-2 text-xs text-slate-100"
            >
              <option value="flood">Flood</option>
              <option value="earthquake">Earthquake</option>
              <option value="cyclone">Cyclone</option>
              <option value="landslide">Landslide</option>
              <option value="other">Other</option>
            </select>
            <input
              required
              value={newLoc}
              onChange={(e) => setNewLoc(e.target.value)}
              placeholder="Location Name"
              className="w-full bg-[#111c32] border border-[#24385c] rounded px-3 py-2 text-xs text-slate-100"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                step="any"
                value={newLat}
                onChange={(e) => setNewLat(e.target.value)}
                placeholder="Center Lat (optional)"
                className="bg-[#111c32] border border-[#24385c] rounded px-3 py-2 text-xs text-slate-100"
              />
              <input
                type="number"
                step="any"
                value={newLon}
                onChange={(e) => setNewLon(e.target.value)}
                placeholder="Center Lon (optional)"
                className="bg-[#111c32] border border-[#24385c] rounded px-3 py-2 text-xs text-slate-100"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowNewModal(false)}
                className="px-3 py-1.5 rounded bg-[#111c32] text-xs text-slate-300"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white"
              >
                Create Incident
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

export default App;
