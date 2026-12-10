import { AlertTriangle, Download, Info, ShieldAlert } from 'lucide-react'
import type { InstitutionReport } from '../../api/college'

interface Props {
  report: InstitutionReport
  onDownloadPdf: () => void
}

export function CollegeReportHeader({ report, onDownloadPdf }: Props) {
  return (
    <div className="space-y-4">
      {/* Coverage Note Card */}
      <div className="rounded-2xl border border-indigo-800/60 bg-indigo-950/30 p-4 text-xs text-indigo-200 shadow-lg space-y-1.5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 font-bold text-indigo-300">
            <Info className="h-4 w-4 text-indigo-400 shrink-0" />
            <span>Targeted Search Coverage &amp; Source Indexing</span>
          </div>
          <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
            Mode: {report.coverage_mode.replace('_', ' ')}
          </span>
        </div>
        <p className="leading-relaxed text-slate-300">{report.coverage_note}</p>
      </div>

      {/* Data Quality Warning Alert */}
      {report.warning && (
        <div className="rounded-2xl border border-amber-800/80 bg-amber-950/40 p-4 text-xs text-amber-200 flex items-start gap-3 shadow-lg">
          <AlertTriangle className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold text-amber-300">Data-Quality Notice</p>
            <p className="mt-1 leading-relaxed text-amber-200/90">{report.warning}</p>
          </div>
        </div>
      )}

      {/* Department Proxy Explanation */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 text-xs text-slate-300 flex items-start gap-2.5">
        <ShieldAlert className="h-4 w-4 text-slate-400 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-white">Department Architecture: </span>
          <span className="text-slate-400">
            Extracted directly from raw affiliation strings and mapped to verified departments alongside OpenAlex field taxonomy.
          </span>
        </div>
      </div>

      {/* Report Summary Header & PDF Export */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-800 bg-slate-900/50 p-6">
        <div>
          <h2 className="text-xl font-bold text-white">{report.name}</h2>
          <p className="text-xs text-slate-400 mt-1">
            Period: {report.year_from}–{report.year_to} • Baseline: {report.baseline_country} •{' '}
            {report.total_works.toLocaleString()} works analyzed •{' '}
            {report.total_citations.toLocaleString()} citations
          </p>
        </div>
        <button
          type="button"
          onClick={onDownloadPdf}
          className="flex items-center gap-2 rounded-xl border border-indigo-500/40 bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-indigo-600/20 transition-all cursor-pointer"
        >
          <Download className="h-4 w-4" /> Export PDF Brief
        </button>
      </div>
    </div>
  )
}
