import { ExternalLink, GraduationCap, Tag } from 'lucide-react'
import type { InstitutionReport } from '../../api/college'
import { BlindSpotsTable } from '../BlindSpotsTable'
import { CollegeAnalyticsDashboard } from './CollegeAnalyticsDashboard'
import { CollegeGrowthTable } from '../CollegeGrowthTable'

interface Props {
  report: InstitutionReport
  onSelectYear: (year: number) => void
}

export function CollegeOverviewTab({ report, onSelectYear }: Props) {
  return (
    <div className="space-y-6">
      {/* Comprehensive Analytics Dashboard: KPIs, Output, Citations, Venues, Departments */}
      <CollegeAnalyticsDashboard report={report} onSelectYear={onSelectYear} />

      {/* Matching Raw Affiliation Strings (Top 20) */}
      {report.common_affiliation_strings && report.common_affiliation_strings.length > 0 && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Tag className="h-4 w-4 text-purple-400" />
              <span>Matching Raw Affiliation Strings (Top 20 Found)</span>
            </h3>
            <span className="text-[11px] text-slate-500">Indexed OpenAlex variants</span>
          </div>
          <div className="overflow-x-auto rounded-xl border border-slate-800">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/80 text-[11px] font-semibold text-slate-400 uppercase tracking-wider border-b border-slate-800">
                <tr>
                  <th className="py-2 px-3 w-10 text-center">#</th>
                  <th className="py-2 px-3">Raw Affiliation String</th>
                  <th className="py-2 px-3 text-right">Works Count</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 bg-slate-950/40">
                {report.common_affiliation_strings.map((a, i) => (
                  <tr key={i} className="hover:bg-slate-900/50">
                    <td className="py-2 px-3 text-center text-slate-500 font-mono text-[11px]">{i + 1}</td>
                    <td className="py-2 px-3 font-medium text-slate-200">{a.affiliation}</td>
                    <td className="py-2 px-3 text-right font-mono font-semibold text-indigo-300">
                      {a.count.toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Subfield Growth Table */}
      <CollegeGrowthTable growth={report.growth} />

      {/* Blind Spots Table */}
      <BlindSpotsTable
        blindSpots={report.blind_spots}
        baselineCountry={report.baseline_country}
      />

      {/* Most Cited Works */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-3">
        <h3 className="text-sm font-bold text-white flex items-center gap-2">
          <GraduationCap className="h-4 w-4 text-indigo-400" />
          <span>Most Cited Works</span>
        </h3>
        <div className="space-y-2">
          {report.most_cited_works.map((w) => (
            <div
              key={w.id}
              className="rounded-xl border border-slate-800/80 bg-slate-950/40 p-3 flex items-start justify-between gap-3"
            >
              <div className="min-w-0 flex-1 space-y-1">
                <p className="text-xs font-semibold text-white leading-snug">{w.title}</p>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                  {w.year && <span>{w.year}</span>}
                  {w.venue && <span className="italic text-slate-300">• {w.venue}</span>}
                  {w.authors.length > 0 && <span>• {w.authors.join(', ')}</span>}
                </div>
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <span className="font-mono text-xs font-bold text-indigo-300">
                  {w.cited_by_count.toLocaleString()} citations
                </span>
                {w.doi && (
                  <a
                    href={`https://doi.org/${w.doi}`}
                    target="_blank"
                    rel="noreferrer"
                    className="text-slate-400 hover:text-indigo-400"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
