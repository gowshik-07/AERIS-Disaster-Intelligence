import { useState } from 'react';
import { Download, Eye, MapPin, Play, UploadCloud } from 'lucide-react';
import { api } from '../services/api';
import type { AnalysisJob, Detection, UploadedFile } from '../types';
import { AgentStatusPanel } from '../components/AgentStatus';
import { ProvenanceBadge, StatusBadge } from '../components/ProvenanceBadge';

interface UploadPageProps {
  disasterId: number | null;
  files: UploadedFile[];
  detections: Detection[];
  latestJob: AnalysisJob | null;
  onRefresh: () => void;
  onNotify: (msg: string, kind?: 'ok' | 'err') => void;
}

export function UploadAnalysisPage({
  disasterId,
  files,
  detections,
  latestJob,
  onRefresh,
  onNotify,
}: UploadPageProps) {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [useLlm, setUseLlm] = useState(false);
  const [previewFileId, setPreviewFileId] = useState<number | null>(null);
  const [labelFilter, setLabelFilter] = useState('');

  // Manual georef modal state
  const [georefTarget, setGeorefTarget] = useState<UploadedFile | null>(null);
  const [latInput, setLatInput] = useState('10.8050');
  const [lonInput, setLonInput] = useState('78.6850');
  const [uncInput, setUncInput] = useState('30');

  if (!disasterId) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-sm text-slate-400">
        Select or create an incident first to upload imagery, video, GeoTIFF, CSV, or GeoJSON data.
      </div>
    );
  }

  const handleUpload = async () => {
    if (selectedFiles.length === 0) return;
    setUploading(true);
    try {
      const res = await api.uploadFiles(disasterId, selectedFiles);
      onNotify(`Uploaded ${res.uploaded.length} file(s).${res.errors.length ? ` ${res.errors.length} error(s).` : ''}`);
      setSelectedFiles([]);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Upload failed', 'err');
    } finally {
      setUploading(false);
    }
  };

  const handleRunAnalysis = async () => {
    setAnalyzing(true);
    try {
      await api.startAnalysis(disasterId, files.map((f) => f.id), true, useLlm);
      onNotify('9-agent analysis pipeline triggered. Refreshing status...');
      setTimeout(onRefresh, 1200);
    } catch (err: any) {
      onNotify(err.message || 'Failed to start analysis', 'err');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleAssignGeoref = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!georefTarget) return;
    try {
      await api.assignFileGeoref(georefTarget.id, {
        latitude: Number(latInput),
        longitude: Number(lonInput),
        uncertainty_m: Number(uncInput),
        notes: 'Manually assigned via operator console',
      });
      onNotify(`Manually assigned coordinates to ${georefTarget.original_filename}.`);
      setGeorefTarget(null);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Georeference assignment failed', 'err');
    }
  };

  const filteredDetections = detections.filter((d) =>
    labelFilter ? d.label.toLowerCase().includes(labelFilter.toLowerCase()) : true
  );

  return (
    <div className="space-y-5">
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-100">
              Disaster Data Ingestion & CV Queue
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Supports JPG, PNG, WebP, MP4/MOV/AVI, GeoTIFF, CSV, GeoJSON, and safe ZIP archives. Executables and spoofed headers are rejected.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <label className="inline-flex items-center gap-1.5 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={useLlm}
                onChange={(e) => setUseLlm(e.target.checked)}
                className="accent-cyan-500"
              />
              Enable optional LLM narrative (if backend key configured)
            </label>
            <button
              onClick={handleRunAnalysis}
              disabled={analyzing}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" />
              {analyzing ? 'Starting Pipeline...' : 'Run Full Agentic Analysis'}
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 bg-[#111c32] border border-dashed border-[#2b426d] rounded-lg p-4">
          <UploadCloud className="w-6 h-6 text-cyan-400 shrink-0" />
          <input
            type="file"
            multiple
            onChange={(e) => setSelectedFiles(Array.from(e.target.files || []))}
            className="text-xs text-slate-300 file:mr-3 file:py-1.5 file:px-3 file:rounded file:border-0 file:bg-cyan-600 file:text-white file:text-xs file:font-medium hover:file:bg-cyan-500"
          />
          <button
            onClick={handleUpload}
            disabled={uploading || selectedFiles.length === 0}
            className="ml-auto px-3.5 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold disabled:opacity-50"
          >
            {uploading ? 'Validating & Uploading...' : `Upload ${selectedFiles.length || ''} File(s)`}
          </button>
        </div>
      </div>

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 mb-3">
          Uploaded Files & Processing Queue ({files.length})
        </h3>
        {files.length === 0 ? (
          <p className="text-xs text-slate-400">No files uploaded for this incident yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[11px] uppercase text-slate-400 border-b border-[#1e2e4d]">
                <tr>
                  <th className="py-2 pr-3">Filename</th>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">Size</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Georeferencing</th>
                  <th className="py-2 pr-3">Provenance</th>
                  <th className="py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1e2e4d]">
                {files.map((f) => (
                  <tr key={f.id} className="hover:bg-[#111c32]/50">
                    <td className="py-2 pr-3 font-medium text-slate-100 max-w-[180px] truncate" title={f.original_filename}>{f.original_filename}</td>
                    <td className="py-2 pr-3 uppercase text-slate-300 whitespace-nowrap">{f.file_category}</td>
                    <td className="py-2 pr-3 tabular-nums text-slate-400 whitespace-nowrap">
                      {(f.file_size_bytes / 1024).toFixed(1)} KB
                    </td>
                    <td className="py-2 pr-3 whitespace-nowrap">
                      <StatusBadge status={f.processing_status} />
                      {f.error_message && <p className="text-[10px] text-red-400 mt-0.5">{f.error_message}</p>}
                    </td>
                    <td className="py-2 pr-3 text-slate-300 text-[11px]">
                      {f.georeferenced ? (
                        <span className="text-emerald-300">
                          {f.center_lat?.toFixed(4)}, {f.center_lon?.toFixed(4)} ({f.crs})
                        </span>
                      ) : (
                        <span className="text-amber-300">No geo metadata</span>
                      )}
                    </td>
                    <td className="py-2 pr-3 whitespace-nowrap">
                      <ProvenanceBadge value={f.provenance} />
                    </td>
                    <td className="py-2">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        {f.annotated_path && (
                          <>
                            <button
                              onClick={() => setPreviewFileId(f.id)}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#111c32] border border-[#24385c] text-cyan-300 hover:bg-[#182644] whitespace-nowrap"
                            >
                              <Eye className="w-3 h-3" /> Annotated
                            </button>
                            <a
                              href={api.annotatedImageUrl(f.id, true)}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#111c32] border border-[#24385c] text-slate-300 hover:bg-[#182644] whitespace-nowrap"
                            >
                              <Download className="w-3 h-3" /> PNG
                            </a>
                          </>
                        )}
                        {!f.georeferenced && (
                          <button
                            onClick={() => setGeorefTarget(f)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-indigo-950/60 border border-indigo-700/60 text-indigo-300 hover:bg-indigo-900/60 whitespace-nowrap"
                          >
                            <MapPin className="w-3 h-3" /> Assign Coords
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {previewFileId && (
        <div className="bg-[#0d1526] border border-cyan-500/40 rounded-lg p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-semibold uppercase text-cyan-300">
              Annotated Vision Output Preview (File #{previewFileId})
            </h4>
            <button onClick={() => setPreviewFileId(null)} className="text-xs text-slate-400 hover:text-slate-200">
              Close Preview
            </button>
          </div>
          <img
            src={api.annotatedImageUrl(previewFileId)}
            alt="Annotated CV detection output"
            className="max-h-[420px] rounded border border-[#1e2e4d] mx-auto"
          />
        </div>
      )}

      {georefTarget && (
        <form onSubmit={handleAssignGeoref} className="bg-[#0d1526] border border-indigo-500/50 rounded-lg p-4 space-y-3">
          <h4 className="text-xs font-semibold uppercase text-indigo-300">
            Manual Geographic Assignment for {georefTarget.original_filename}
          </h4>
          <p className="text-[11px] text-slate-400">
            Assigning coordinates manually marks this file and its detections as <b>MANUALLY_ASSIGNED</b> (never disguised as EXIF/NavIC telemetry).
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input
              type="number"
              step="any"
              required
              value={latInput}
              onChange={(e) => setLatInput(e.target.value)}
              placeholder="Latitude"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              required
              value={lonInput}
              onChange={(e) => setLonInput(e.target.value)}
              placeholder="Longitude"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              required
              value={uncInput}
              onChange={(e) => setUncInput(e.target.value)}
              placeholder="Uncertainty (m)"
              className="bg-[#111c32] border border-[#24385c] rounded px-3 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div className="flex gap-2">
            <button type="submit" className="px-3 py-1.5 rounded bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white">
              Save Manual Coordinates
            </button>
            <button type="button" onClick={() => setGeorefTarget(null)} className="px-3 py-1.5 rounded bg-[#111c32] text-xs text-slate-300">
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Detection Records ({filteredDetections.length})
          </h3>
          <input
            type="text"
            value={labelFilter}
            onChange={(e) => setLabelFilter(e.target.value)}
            placeholder="Filter by class label..."
            className="bg-[#111c32] border border-[#24385c] rounded px-2.5 py-1 text-xs text-slate-200"
          />
        </div>
        <div className="overflow-x-auto max-h-72 overflow-y-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[11px] uppercase text-slate-400 border-b border-[#1e2e4d]">
              <tr>
                <th className="py-2 pr-3">Class</th>
                <th className="py-2 pr-3">Conf</th>
                <th className="py-2 pr-3">Model / Mode</th>
                <th className="py-2 pr-3">Coordinates</th>
                <th className="py-2 pr-3">Provenance</th>
                <th className="py-2">Verification</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2e4d]">
              {filteredDetections.map((d) => (
                <tr key={d.id}>
                  <td className="py-1.5 pr-3 font-medium text-slate-100">{d.label}</td>
                  <td className="py-1.5 pr-3 tabular-nums">{(d.confidence * 100).toFixed(1)}%</td>
                  <td className="py-1.5 pr-3 text-slate-300">{d.model_name} ({d.model_mode})</td>
                  <td className="py-1.5 pr-3 text-slate-300">
                    {d.georeferenced && d.latitude != null
                      ? `${d.latitude.toFixed(4)}, ${d.longitude?.toFixed(4)}`
                      : 'Ungeoreferenced'}
                  </td>
                  <td className="py-1.5 pr-3"><ProvenanceBadge value={d.provenance} /></td>
                  <td className="py-1.5"><StatusBadge status={d.verification_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <AgentStatusPanel job={latestJob} />
    </div>
  );
}
