import { ArrowDownRight, ArrowRight, ArrowUpRight } from 'lucide-react'

/** Trend label badge using design tokens. Rising = --mark, Steady = --water, Fading = --fading. */
export function TrendBadge({ trend }: { trend: string }) {
  switch (trend) {
    case 'rising':
      return (
        <span className="inline-flex items-center gap-1 rounded border border-mark/30 bg-mark/8 px-2 py-0.5 text-xs font-medium text-mark">
          <ArrowUpRight className="h-3 w-3" aria-hidden />
          Rising
        </span>
      )
    case 'steady':
      return (
        <span className="inline-flex items-center gap-1 rounded border border-water/30 bg-water/8 px-2 py-0.5 text-xs font-medium text-water">
          <ArrowRight className="h-3 w-3" aria-hidden />
          Steady
        </span>
      )
    case 'fading':
      return (
        <span className="inline-flex items-center gap-1 rounded border border-fading/40 bg-fading/10 px-2 py-0.5 text-xs font-medium text-fading">
          <ArrowDownRight className="h-3 w-3" aria-hidden />
          Fading
        </span>
      )
    case 'insufficient':
    default:
      return (
        <span className="inline-flex items-center gap-1 rounded border border-line bg-paper-raised px-2 py-0.5 text-xs text-ink-soft">
          Insufficient data
        </span>
      )
  }
}
