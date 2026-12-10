import { TrendingUp } from 'lucide-react'
import type { GrowthMetric } from '../api/college'

interface CollegeGrowthTableProps {
  growth: GrowthMetric[]
}

export function CollegeGrowthTable({ growth }: CollegeGrowthTableProps) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-3">
      <h3 className="text-sm font-bold text-white flex items-center gap-2">
        <TrendingUp className="h-4 w-4 text-emerald-400" />
        Subfield Growth (Last 3 Years vs Previous 3 Years)
      </h3>
      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-950/80 text-[11px] font-semibold text-slate-400 uppercase tracking-wider border-b border-slate-800">
            <tr>
              <th className="py-2.5 px-3">Subfield</th>
              <th className="py-2.5 px-3 text-right">Recent 3y</th>
              <th className="py-2.5 px-3 text-right">Previous 3y</th>
              <th className="py-2.5 px-3 text-right">Net Growth</th>
              <th className="py-2.5 px-3 text-right">Growth Rate</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60 bg-slate-950/40 font-mono">
            {growth.slice(0, 8).map((g) => (
              <tr key={g.id} className="hover:bg-slate-900/50">
                <td className="py-2.5 px-3 font-sans font-medium text-slate-200">{g.display_name}</td>
                <td className="py-2.5 px-3 text-right text-slate-300">{g.recent_count}</td>
                <td className="py-2.5 px-3 text-right text-slate-400">{g.prev_count}</td>
                <td className="py-2.5 px-3 text-right font-bold text-white">
                  {g.growth_abs > 0 ? `+${g.growth_abs}` : g.growth_abs}
                </td>
                <td className="py-2.5 px-3 text-right">
                  <span
                    className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-bold ${
                      (g.growth_pct ?? 0) >= 0
                        ? 'bg-emerald-500/10 text-emerald-300 border border-emerald-500/30'
                        : 'bg-rose-500/10 text-rose-300 border border-rose-500/30'
                    }`}
                  >
                    {g.growth_pct !== null ? `${g.growth_pct > 0 ? '+' : ''}${g.growth_pct}%` : 'N/A'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
