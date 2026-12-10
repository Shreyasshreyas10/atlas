import {
  Award,
  BookOpen,
  Calendar,
  Flame,
  Globe2,
  Layers,
  Sparkles,
  TrendingUp,
  Unlock,
  Users,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { InstitutionReport } from '../../api/college'

const C_LINE = '#334155'

interface Props {
  report: InstitutionReport
  onSelectYear?: (year: number) => void
}

export function CollegeAnalyticsDashboard({ report, onSelectYear }: Props) {
  const summary = report.analytics_summary
  const totalWorks = report.total_works || 1
  const hIndex = summary?.h_index ?? 0
  const avgCits = summary?.avg_citations ?? (report.total_citations / totalWorks).toFixed(1)
  const oaPct = summary?.open_access_pct ?? 0
  const interPct = summary?.interdisciplinary_pct ?? 0
  const totalAuthors = summary?.total_authors ?? (report.top_authors?.length ?? 0)
  const totalDepts = summary?.total_departments ?? (report.departments?.length ?? 0)
  const avgAuthorsPerPaper = summary?.avg_authors_per_paper ?? 0

  return (
    <div className="space-y-6">
      {/* 1. Hero KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            <BookOpen className="h-3.5 w-3.5 text-indigo-400" />
            <span>Total Works</span>
          </div>
          <p className="text-lg font-bold text-white font-mono">{report.total_works.toLocaleString()}</p>
          <p className="text-[10px] text-slate-500">{report.year_from}–{report.year_to}</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            <Award className="h-3.5 w-3.5 text-amber-400" />
            <span>Total Citations</span>
          </div>
          <p className="text-lg font-bold text-amber-300 font-mono">{report.total_citations.toLocaleString()}</p>
          <p className="text-[10px] text-slate-500">Indexed impact</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            <Flame className="h-3.5 w-3.5 text-rose-400" />
            <span>College h-Index</span>
          </div>
          <p className="text-lg font-bold text-rose-300 font-mono">h = {hIndex}</p>
          <p className="text-[10px] text-slate-500">{hIndex} works &ge; {hIndex} cits</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            <TrendingUp className="h-3.5 w-3.5 text-teal-400" />
            <span>Avg Citations</span>
          </div>
          <p className="text-lg font-bold text-teal-300 font-mono">{avgCits}</p>
          <p className="text-[10px] text-slate-500">per publication</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            <Users className="h-3.5 w-3.5 text-purple-400" />
            <span>Faculty Roster</span>
          </div>
          <p className="text-lg font-bold text-purple-300 font-mono">{totalAuthors.toLocaleString()}</p>
          <p className="text-[10px] text-slate-500">~{avgAuthorsPerPaper} auth/work</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            <Layers className="h-3.5 w-3.5 text-blue-400" />
            <span>Departments</span>
          </div>
          <p className="text-lg font-bold text-blue-300 font-mono">{totalDepts}</p>
          <p className="text-[10px] text-slate-500">verified units</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            <Unlock className="h-3.5 w-3.5 text-emerald-400" />
            <span>Open Access</span>
          </div>
          <p className="text-lg font-bold text-emerald-300 font-mono">{oaPct}%</p>
          <p className="text-[10px] text-slate-500">open research</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 space-y-1">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            <Sparkles className="h-3.5 w-3.5 text-cyan-400" />
            <span>Interdisciplinary</span>
          </div>
          <p className="text-lg font-bold text-cyan-300 font-mono">{interPct}%</p>
          <p className="text-[10px] text-slate-500">cross-department</p>
        </div>
      </div>

      {/* 2. Charts Row: Output & Citation Trajectory */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Research output over time */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Calendar className="h-4 w-4 text-indigo-400" />
              Annual Research Output &amp; Publications
            </h3>
            {onSelectYear && (
              <span className="text-[11px] text-indigo-400 italic">Click bar to filter papers</span>
            )}
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={report.works_per_year}
                onClick={(e: unknown) => {
                  const ev = e as { activePayload?: Array<{ payload: { year: number | string } }> }
                  if (ev?.activePayload?.[0]?.payload?.year && onSelectYear) {
                    onSelectYear(Number(ev.activePayload[0].payload.year))
                  }
                }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={C_LINE} />
                <XAxis dataKey="year" stroke="#94a3b8" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis stroke="#94a3b8" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                />
                <Bar
                  dataKey="count"
                  fill="#6366f1"
                  radius={[4, 4, 0, 0]}
                  name="Publications"
                  className={onSelectYear ? 'cursor-pointer hover:opacity-80 transition-opacity' : ''}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Annual Citations & Impact Trajectory */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-3">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-amber-400" />
            Citations Accrued by Publication Year
          </h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={summary?.yearly_citations || []}>
                <CartesianGrid strokeDasharray="3 3" stroke={C_LINE} />
                <XAxis dataKey="year" stroke="#94a3b8" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis yAxisId="left" stroke="#f59e0b" tick={{ fontSize: 11, fill: '#f59e0b' }} />
                <YAxis yAxisId="right" orientation="right" stroke="#10b981" tick={{ fontSize: 11, fill: '#10b981' }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                />
                <Legend />
                <Line yAxisId="left" type="monotone" dataKey="citations" stroke="#f59e0b" strokeWidth={2} name="Total Citations" />
                <Line yAxisId="right" type="monotone" dataKey="avg_citations" stroke="#10b981" strokeWidth={2} name="Avg Citations/Paper" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* 3. Department Comparison & Top Venues Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Department Volume & Citations */}
        {summary?.department_metrics && summary.department_metrics.length > 0 && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-3">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Layers className="h-4 w-4 text-purple-400" />
              Department Research Footprint (Top Departments)
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={summary.department_metrics.slice(0, 6).map((d) => ({
                    ...d,
                    dept_short: d.department.replace('Department of ', ''),
                  }))}
                  layout="vertical"
                >
                  <CartesianGrid strokeDasharray="3 3" stroke={C_LINE} />
                  <XAxis type="number" stroke="#94a3b8" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <YAxis
                    dataKey="dept_short"
                    type="category"
                    stroke="#94a3b8"
                    tick={{ fontSize: 10, fill: '#94a3b8' }}
                    width={130}
                  />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                  />
                  <Legend />
                  <Bar dataKey="works" fill="#a855f7" radius={[0, 4, 4, 0]} name="Works" />
                  <Bar dataKey="citations" fill="#f59e0b" radius={[0, 4, 4, 0]} name="Citations" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {/* Top Journals & Venues */}
        {summary?.top_venues && summary.top_venues.length > 0 && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Globe2 className="h-4 w-4 text-teal-400" />
                Top Publication Venues &amp; Journals
              </h3>
              <span className="text-[11px] text-slate-500">Faculty publishing hubs</span>
            </div>
            <div className="overflow-x-auto rounded-xl border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/80 text-[11px] font-semibold text-slate-400 uppercase tracking-wider border-b border-slate-800">
                  <tr>
                    <th className="py-2 px-3 w-8">#</th>
                    <th className="py-2 px-3">Journal / Conference</th>
                    <th className="py-2 px-3 text-right">Works</th>
                    <th className="py-2 px-3 text-right">Citations</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 bg-slate-950/40">
                  {summary.top_venues.slice(0, 7).map((v, i) => (
                    <tr key={i} className="hover:bg-slate-900/50">
                      <td className="py-2 px-3 text-slate-500 font-mono text-[11px]">{i + 1}</td>
                      <td className="py-2 px-3 font-medium text-slate-200 truncate max-w-[240px]" title={v.name}>
                        {v.name}
                      </td>
                      <td className="py-2 px-3 text-right font-mono font-semibold text-indigo-300">{v.count}</td>
                      <td className="py-2 px-3 text-right font-mono text-amber-300 font-semibold">{v.citations.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
