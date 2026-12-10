import { Building2, Calendar } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { InstitutionReport } from '../api/college'

const C_WATER     = '#1D5C7A'
const C_STEADY    = '#2d7fa8'
const C_LINE      = '#C9D4D8'
const C_INK_SOFT  = '#4B5D6B'
const C_PAPER_R   = '#F8FAF9'
const C_INK       = '#12263A'

interface Props {
  report: InstitutionReport
  onSelectYear?: (year: number) => void
}

export function CollegeCharts({ report, onSelectYear }: Props) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
      {/* Research output over time */}
      <div className="rounded border border-line bg-paper-raised p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-medium text-ink flex items-center gap-2">
            <Calendar className="h-4 w-4 text-water" aria-hidden />
            Research output over time
          </h3>
          {onSelectYear && (
            <span className="text-[11px] text-slate-500 italic">Click a bar to view papers for that year</span>
          )}
        </div>
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={report.works_per_year}
              onClick={(e: unknown) => {
                const ev = e as { activePayload?: Array<{ payload: { year: number | string } }> }
                if (ev && ev.activePayload && ev.activePayload.length > 0 && onSelectYear) {
                  const clickedYear = Number(ev.activePayload[0].payload.year)
                  if (!Number.isNaN(clickedYear)) {
                    onSelectYear(clickedYear)
                  }
                }
              }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke={C_LINE} />
              <XAxis dataKey="year" stroke={C_INK_SOFT} tick={{ fontSize: 12, fill: C_INK_SOFT }} />
              <YAxis stroke={C_INK_SOFT} tick={{ fontSize: 12, fill: C_INK_SOFT }} />
              <Tooltip
                contentStyle={{
                  backgroundColor: C_PAPER_R,
                  borderColor:     C_LINE,
                  borderRadius:    '6px',
                  fontSize:        '12px',
                  color:           C_INK,
                }}
              />
              <Bar
                dataKey="count"
                fill={C_WATER}
                radius={[4, 4, 0, 0]}
                name="Works"
                className={onSelectYear ? 'cursor-pointer hover:opacity-80 transition-opacity' : ''}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Top subfields */}
      <div className="rounded border border-line bg-paper-raised p-5 space-y-3">
        <h3 className="text-sm font-medium text-ink flex items-center gap-2">
          <Building2 className="h-4 w-4 text-water" aria-hidden />
          Top subfields (department proxy)
        </h3>
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={report.top_subfields.slice(0, 6)} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke={C_LINE} />
              <XAxis type="number" stroke={C_INK_SOFT} tick={{ fontSize: 12, fill: C_INK_SOFT }} />
              <YAxis
                dataKey="display_name"
                type="category"
                stroke={C_INK_SOFT}
                tick={{ fontSize: 10, fill: C_INK_SOFT }}
                width={130}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: C_PAPER_R,
                  borderColor:     C_LINE,
                  borderRadius:    '6px',
                  fontSize:        '12px',
                  color:           C_INK,
                }}
              />
              <Bar dataKey="count" fill={C_STEADY} radius={[0, 4, 4, 0]} name="Works" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
