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
} from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      msg = errBody?.error?.message || errBody?.detail || msg;
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  health: () => request<any>('/api/health'),
  listDisasters: () => request<Disaster[]>('/api/disasters'),
  createDisaster: (payload: Partial<Disaster>) =>
    request<Disaster>('/api/disasters', { method: 'POST', body: JSON.stringify(payload) }),
  updateWeights: (disasterId: number, weights: Record<string, number>) =>
    request<Disaster>(`/api/disasters/${disasterId}/weights`, { method: 'PUT', body: JSON.stringify(weights) }),
  seedDemo: () => request<any>('/api/demo/seed', { method: 'POST' }),
  resetDemo: (reseed = true) => request<any>(`/api/demo/reset?reseed=${reseed}`, { method: 'POST' }),
  getDashboardSummary: (disasterId?: number) =>
    request<DashboardSummary>(`/api/dashboard/summary${disasterId ? `?disaster_id=${disasterId}` : ''}`),

  uploadFiles: async (disasterId: number, files: File[]) => {
    const fd = new FormData();
    fd.append('disaster_id', String(disasterId));
    files.forEach((f) => fd.append('files', f));
    return request<{ uploaded: UploadedFile[]; errors: any[] }>('/api/upload', { method: 'POST', body: fd });
  },
  listFiles: (disasterId: number) => request<UploadedFile[]>(`/api/files?disaster_id=${disasterId}`),
  assignFileGeoref: (fileId: number, payload: { latitude: number; longitude: number; uncertainty_m: number; notes: string }) =>
    request<UploadedFile>(`/api/files/${fileId}/georeference`, { method: 'POST', body: JSON.stringify(payload) }),

  startAnalysis: (disasterId: number, fileIds: number[], forceRerun = true, useLlmReasoning = false) =>
    request<AnalysisJob>('/api/analysis/start', {
      method: 'POST',
      body: JSON.stringify({
        disaster_id: disasterId,
        file_ids: fileIds,
        force_rerun: forceRerun,
        use_llm_reasoning: useLlmReasoning,
      }),
    }),
  listAnalysisJobs: (disasterId: number) => request<AnalysisJob[]>(`/api/analysis?disaster_id=${disasterId}`),
  getAnalysisJob: (jobId: number) => request<AnalysisJob>(`/api/analysis/${jobId}`),

  listDetections: (disasterId: number, params?: Record<string, string | number>) => {
    const qs = new URLSearchParams({ disaster_id: String(disasterId) });
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== '' && v !== undefined && v !== null) qs.set(k, String(v));
      });
    }
    return request<Detection[]>(`/api/detections?${qs.toString()}`);
  },
  listDamageAssessments: (disasterId: number) =>
    request<DamageAssessment[]>(`/api/damage-assessments?disaster_id=${disasterId}`),
  createManualDamage: (payload: any) =>
    request<DamageAssessment>('/api/damage-assessments', { method: 'POST', body: JSON.stringify(payload) }),

  getMapData: (disasterId: number, filters?: Record<string, string | number>) => {
    const qs = new URLSearchParams({ disaster_id: String(disasterId) });
    if (filters) {
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== '' && v !== undefined && v !== null) qs.set(k, String(v));
      });
    }
    return request<any>(`/api/map-data?${qs.toString()}`);
  },
  validateGeorefGcp: (payload: any) =>
    request<any>('/api/georeferencing/validate', { method: 'POST', body: JSON.stringify(payload) }),

  listRoadSegments: (disasterId: number) => request<RoadSegment[]>(`/api/roads/segments?disaster_id=${disasterId}`),
  listRoadBlockages: (disasterId: number) => request<RoadBlockage[]>(`/api/roads/blockages?disaster_id=${disasterId}`),
  createRoadBlockage: (payload: any) =>
    request<RoadBlockage>('/api/roads/blockages', { method: 'POST', body: JSON.stringify(payload) }),

  listFacilities: (disasterId: number, search = '') =>
    request<CriticalFacility[]>(`/api/facilities?disaster_id=${disasterId}${search ? `&search=${encodeURIComponent(search)}` : ''}`),
  createFacility: (payload: any) =>
    request<CriticalFacility>('/api/facilities', { method: 'POST', body: JSON.stringify(payload) }),
  updateFacilityStatus: (facilityId: number, payload: any) =>
    request<CriticalFacility>(`/api/facilities/${facilityId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  importFacilities: async (disasterId: number, file: File) => {
    const fd = new FormData();
    fd.append('disaster_id', String(disasterId));
    fd.append('file', file);
    return request<any>('/api/facilities/import', { method: 'POST', body: fd });
  },

  listPriorityZones: (disasterId: number) => request<PriorityZone[]>(`/api/priority-zones?disaster_id=${disasterId}`),
  recalculatePriority: (disasterId: number) =>
    request<any>(`/api/priority-zones/recalculate?disaster_id=${disasterId}`, { method: 'POST' }),
  overridePriorityZone: (zoneId: number, payload: any) =>
    request<PriorityZone>(`/api/priority-zones/${zoneId}/override`, { method: 'POST', body: JSON.stringify(payload) }),

  listResources: (disasterId: number) => request<Resource[]>(`/api/resources?disaster_id=${disasterId}`),
  createResource: (payload: any) => request<Resource>('/api/resources', { method: 'POST', body: JSON.stringify(payload) }),
  updateResource: (id: number, payload: any) =>
    request<Resource>(`/api/resources/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteResource: (id: number) => request<void>(`/api/resources/${id}`, { method: 'DELETE' }),

  listAssignments: (disasterId: number) =>
    request<ResourceAssignment[]>(`/api/planning/assignments?disaster_id=${disasterId}`),
  recommendPlanning: (disasterId: number) =>
    request<any>(`/api/planning/recommend?disaster_id=${disasterId}`, { method: 'POST' }),
  listRoutes: (disasterId: number) => request<RouteRecommendation[]>(`/api/routes?disaster_id=${disasterId}`),
  calculateRoute: (payload: any) =>
    request<RouteRecommendation>('/api/routes/calculate', { method: 'POST', body: JSON.stringify(payload) }),

  listVerifications: (disasterId: number) =>
    request<VerificationRecord[]>(`/api/verification?disaster_id=${disasterId}`),
  submitVerification: (payload: any) =>
    request<VerificationRecord>('/api/verification', { method: 'POST', body: JSON.stringify(payload) }),
  listActiveTargets: (disasterId: number) =>
    request<ActiveVerificationTarget[]>(`/api/active-verification?disaster_id=${disasterId}`),
  recomputeActiveTargets: (disasterId: number) =>
    request<ActiveVerificationTarget[]>(`/api/active-verification/recompute?disaster_id=${disasterId}`, { method: 'POST' }),
  updateActiveTarget: (id: number, payload: any) =>
    request<ActiveVerificationTarget>(`/api/active-verification/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),

  listReports: (disasterId: number) => request<Report[]>(`/api/reports?disaster_id=${disasterId}`),
  generateReport: (disasterId: number, title?: string) =>
    request<Report>('/api/reports/generate', { method: 'POST', body: JSON.stringify({ disaster_id: disasterId, title }) }),

  annotatedImageUrl: (fileId: number, download = false) =>
    `${API_BASE}/api/files/${fileId}/annotated${download ? '?download=true' : ''}`,
  previewImageUrl: (fileId: number) => `${API_BASE}/api/files/${fileId}/preview`,
  exportGeoJsonUrl: (disasterId: number) => `${API_BASE}/api/export/geojson?disaster_id=${disasterId}`,
  exportCsvUrl: (disasterId: number) => `${API_BASE}/api/export/csv?disaster_id=${disasterId}`,
  reportPdfUrl: (reportId: number) => `${API_BASE}/api/reports/${reportId}/pdf`,
  reportZipUrl: (reportId: number) => `${API_BASE}/api/reports/${reportId}/zip`,
};
