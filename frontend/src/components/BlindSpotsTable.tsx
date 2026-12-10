import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react'
import { useState } from 'react'
import type { BlindSpotMetric } from '../api/college'

type Props = {
  blindSpots: BlindSpotMetric[]
  baselineCountry: string
}

export function BlindSpotsTable({ blindSpots, baselineCountry }: Props) {
  const [filterMode, setFilterMode] = useState<'all' | 'blind_spots'>('blind_spots')

  const displayedSpots = filterMode === 'blind_spots'
    ? blindSpots.filter((b) => b.is_blind_spot)
    : blindSpots

  const blindSpotCount = blindSpots.filter((b) => b.is_blind_spot).length

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 backdrop-blur-md shadow-xl shadow-black/20 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-white flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-amber-400" />
            Strategic Blind-Spot Analysis
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Evaluated against the Top 30 subfields in baseline country ({baselineCountry.toUpperCase()}).
            Subfields with 0 publications or under 10% of expected output are flagged.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setFilterMode('blind_spots')}
            className={`rounded-lg px-2.5 py-1 text-xs font-semibold border transition-colors ${
              filterMode === 'blind_spots'
                ? 'border-amber-500/50 bg-amber-500/10 text-amber-300'
                : 'border-slate-800 text-slate-400 hover:text-white'
            }`}
          >
            Blind Spots Only ({blindSpotCount})
          </button>
          <button
            type="button"
            onClick={() => setFilterMode('all')}
            className={`rounded-lg px-2.5 py-1 text-xs font-semibold border transition-colors ${
              filterMode === 'all'
                ? 'border-indigo-500/50 bg-indigo-500/10 text-indigo-300'
                : 'border-slate-800 text-slate-400 hover:text-white'
            }`}
          >
            All Top 30 Subfields
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-950/80 text-[11px] font-semibold text-slate-400 uppercase tracking-wider border-b border-slate-800">
            <tr>
              <th className="py-2.5 px-3">Subfield</th>
              <th className="py-2.5 px-3 text-right">Nat&apos;l Share</th>
              <th className="py-2.5 px-3 text-right">Expected Works</th>
              <th className="py-2.5 px-3 text-right">Actual Works</th>
              <th className="py-2.5 px-3 text-center">Deficit</th>
              <th className="py-2.5 px-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60 bg-slate-950/40 font-mono">
            {displayedSpots.map((b) => {
              const deficit = Math.max(0, b.expected_count - b.actual_count)
              return (
                <tr
                  key={b.id}
                  className={`transition-colors ${
                    b.is_blind_spot
                      ? 'bg-amber-950/10 hover:bg-amber-950/20'
                      : 'hover:bg-slate-900/50'
                  }`}
                >
                  <td className="py-2.5 px-3 font-sans font-medium text-slate-200">
                    {b.display_name}
                  </td>
                  <td className="py-2.5 px-3 text-right text-slate-400">
                    {(b.country_share * 100).toFixed(1)}%
                  </td>
                  <td className="py-2.5 px-3 text-right text-slate-300">
                    {b.expected_count.toFixed(1)}
                  </td>
                  <td className="py-2.5 px-3 text-right font-bold text-white">
                    {b.actual_count}
                  </td>
                  <td className="py-2.5 px-3 text-center text-slate-400">
                    {deficit > 0 ? `-${deficit.toFixed(1)}` : '0'}
                  </td>
                  <td className="py-2.5 px-3 font-sans">
                    {b.actual_count === 0 ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 text-[10px] font-medium text-rose-300">
                        <AlertTriangle className="h-3 w-3" /> 0 Papers
                      </span>
                    ) : b.is_blind_spot ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] font-medium text-amber-300">
                        <AlertTriangle className="h-3 w-3" /> &lt; 10% Expected ({(b.achieved_ratio * 100).toFixed(0)}%)
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                        <CheckCircle2 className="h-3 w-3" /> Active ({(b.achieved_ratio * 100).toFixed(0)}%)
                      </span>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
