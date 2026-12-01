import { useState } from 'react';
import { Download, FileArchive, FileJson, FileSpreadsheet, FileText } from 'lucide-react';
import { api } from '../services/api';
import type { Report } from '../types';
import { ProvenanceBadge } from '../components/ProvenanceBadge';

interface ReportsPageProps {
  disasterId: number | null;
  reports: Report[];
  onRefresh: () => void;
  onNotify: (msg: string, kind?: 'ok' | 'err') => void;
}

export function ReportsPage({ disasterId, reports, onRefresh, onNotify }: ReportsPageProps) {
  const [generating, setGenerating] = useState(false);

  if (!disasterId) {
    return (
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-sm text-slate-400">
        Select an incident to generate disaster assessment reports and georeferenced exports.
      </div>
    );
  }

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      await api.generateReport(disasterId);
      onNotify('Assessment report, PDF, and ZIP package generated.');
      onRefresh();
    } catch (err: any) {
      onNotify(err.message || 'Report generation failed', 'err');
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-100">
            Assessment Reports & Geospatial Exports
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            GeoJSON exports omit ungeoreferenced records rather than fabricating coordinates. Reports clearly label simulated demo scenarios.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={api.exportGeoJsonUrl(disasterId)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#111c32] border border-[#24385c] text-xs text-cyan-300 hover:bg-[#182644]"
          >
            <FileJson className="w-3.5 h-3.5" /> Export GeoJSON
          </a>
          <a
            href={api.exportCsvUrl(disasterId)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#111c32] border border-[#24385c] text-xs text-emerald-300 hover:bg-[#182644]"
          >
            <FileSpreadsheet className="w-3.5 h-3.5" /> Export CSV
          </a>
          <button
            onClick={handleGenerate}
            disabled={generating}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-white disabled:opacity-50"
          >
            <FileText className="w-3.5 h-3.5" />
            {generating ? 'Generating...' : 'Generate PDF & ZIP Report'}
          </button>
        </div>
      </div>

      <div className="space-y-3">
        {reports.length === 0 ? (
          <div className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-6 text-xs text-slate-400">
            No reports generated yet. Click "Generate PDF & ZIP Report" above.
          </div>
        ) : (
          reports.map((rep) => (
            <div key={rep.id} className="bg-[#0d1526] border border-[#1e2e4d] rounded-lg p-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-slate-100">{rep.title}</h3>
                  <ProvenanceBadge value={rep.provenance} />
                </div>
                <div className="flex items-center gap-2">
                  <a
                    href={api.reportPdfUrl(rep.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#111c32] border border-[#24385c] text-xs text-slate-200 hover:bg-[#182644]"
                  >
                    <Download className="w-3.5 h-3.5" /> PDF
                  </a>
                  <a
                    href={api.reportZipUrl(rep.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#111c32] border border-[#24385c] text-xs text-cyan-300 hover:bg-[#182644]"
                  >
                    <FileArchive className="w-3.5 h-3.5" /> Full ZIP Package
                  </a>
                </div>
              </div>
              <p className="text-xs text-slate-300">{rep.summary_text}</p>
              <div className="text-[11px] text-slate-400">
                Generated: {new Date(rep.created_at).toLocaleString()} • Priority zones:{' '}
                {rep.report_json?.priority_zones?.length ?? 0} • Limitations disclosed:{' '}
                {rep.report_json?.system_limitations?.length ?? 0}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
