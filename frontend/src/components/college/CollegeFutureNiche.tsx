import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertCircle,
  Award,
  BookOpen,
  Calendar,
  CheckCircle2,
  Compass,
  Cpu,
  Layers,
  Lightbulb,
  RefreshCw,
  Sparkles,
  Users,
} from 'lucide-react'
import {
  generateCollegeFutureDirections,
  getCollegeFutureDirections,
  type NicheDirectionItem,
} from '../../api/college'

interface Props {
  reportId: number
  collegeName: string
}

export function CollegeFutureNiche({ reportId, collegeName }: Props) {
  const queryClient = useQueryClient()

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['college-future-directions', reportId],
    queryFn: () => getCollegeFutureDirections(reportId),
  })

  const generateMutation = useMutation({
    mutationFn: () => generateCollegeFutureDirections(reportId),
    onSuccess: (newData) => {
      queryClient.setQueryData(['college-future-directions', reportId], newData)
    },
  })

  return (
    <div className="space-y-6">
      {/* Top Banner Card */}
      <div className="rounded-2xl border border-indigo-800/60 bg-gradient-to-r from-indigo-950/60 via-slate-900/60 to-purple-950/60 p-6 backdrop-blur-md shadow-xl space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">
                <Sparkles className="h-4 w-4" />
              </span>
              <h2 className="text-lg font-bold text-white">
                Future Niche Research Directions &amp; Strategic Roadmap
              </h2>
            </div>
            <p className="text-xs text-slate-300 max-w-2xl leading-relaxed">
              Tailored, high-depth research opportunities formulated specifically for{' '}
              <strong className="text-white">{collegeName}</strong>. Grounded directly in verified
              faculty publications, departmental laboratory strengths, and emerging global frontiers.
            </p>
          </div>

          <div className="flex items-center gap-3">
            {data && (
              <div className="rounded-xl border border-indigo-500/30 bg-indigo-950/40 px-3.5 py-1.5 text-right">
                <div className="text-[10px] uppercase font-bold tracking-wider text-indigo-300">
                  Readiness Index
                </div>
                <div className="text-lg font-mono font-bold text-white">
                  {data.readiness_index}%
                </div>
              </div>
            )}
            <button
              type="button"
              disabled={generateMutation.isPending}
              onClick={() => generateMutation.mutate()}
              className="flex items-center gap-1.5 rounded-xl border border-indigo-500/50 bg-indigo-600 hover:bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white shadow-lg shadow-indigo-600/20 transition-all cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${generateMutation.isPending ? 'animate-spin' : ''}`} />
              {generateMutation.isPending ? 'Synthesizing Frontiers...' : 'Regenerate Directions'}
            </button>
          </div>
        </div>

        {data && (
          <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-indigo-800/40 text-[11px] text-indigo-200">
            <span className="font-semibold">Synthesis Engine:</span>
            <span className="rounded-md bg-indigo-900/60 px-2 py-0.5 font-mono text-[10px] uppercase">
              {data.generated_via === 'llm' ? 'LLM Academic Strategist' : 'Deterministic Heuristic'}
            </span>
            <span>•</span>
            <span>Strict depth constraints: Zero generic buzzwords, multi-departmental integration.</span>
          </div>
        )}
      </div>

      {isLoading && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-12 text-center text-xs text-slate-400 space-y-2">
          <RefreshCw className="h-6 w-6 animate-spin text-indigo-400 mx-auto" />
          <p>Analyzing departmental strengths and synthesizing specialized niche research frontiers...</p>
        </div>
      )}

      {isError && (
        <div className="rounded-2xl border border-rose-900/60 bg-rose-950/30 p-4 text-xs text-rose-300 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error instanceof Error ? error.message : 'Failed to generate future directions'}</span>
        </div>
      )}

      {/* Niche Research Directions List */}
      <div className="space-y-4">
        {data?.directions.map((niche: NicheDirectionItem, index: number) => (
          <div
            key={niche.id || index}
            className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-4 shadow-lg hover:border-slate-700/80 transition-all"
          >
            {/* Title & Category Row */}
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                    {niche.niche_depth_category}
                  </span>
                  <span className="text-xs text-slate-500">#{index + 1}</span>
                </div>
                <h3 className="text-base font-bold text-white">{niche.title}</h3>
              </div>

              <div className="flex items-center gap-1 px-2.5 py-1 rounded-xl bg-emerald-950/40 border border-emerald-800/40 text-emerald-300 font-mono text-xs font-bold">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                <span>{niche.readiness_score}% Readiness</span>
              </div>
            </div>

            {/* Depth Technical Question */}
            <div className="rounded-xl border border-slate-800/90 bg-slate-950/70 p-3.5 space-y-1">
              <div className="flex items-center gap-1.5 text-[11px] font-bold text-indigo-400 uppercase tracking-wide">
                <Lightbulb className="h-3.5 w-3.5" />
                <span>Technical Problem Statement &amp; Research Hypothesis</span>
              </div>
              <p className="text-xs text-slate-200 leading-relaxed font-medium">
                {niche.depth_question}
              </p>
            </div>

            {/* Grid of Details: Faculty, Departments, Method, Grants */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              {/* Target Departments & Lead Faculty */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-2">
                <div>
                  <span className="text-[11px] font-semibold text-slate-400 flex items-center gap-1">
                    <BookOpen className="h-3 w-3 text-purple-400" />
                    Target Collaborating Departments:
                  </span>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {niche.target_departments.map((d, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 rounded-md bg-purple-950/50 border border-purple-800/50 text-[10px] text-purple-300 font-medium"
                      >
                        {d.replace('Department of ', '')}
                      </span>
                    ))}
                  </div>
                </div>

                <div>
                  <span className="text-[11px] font-semibold text-slate-400 flex items-center gap-1">
                    <Users className="h-3 w-3 text-indigo-400" />
                    Lead Publishing Faculty:
                  </span>
                  <p className="text-slate-200 font-medium mt-0.5">
                    {niche.lead_faculty.join(', ')}
                  </p>
                </div>
              </div>

              {/* Funding & Industry Impact */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-1.5">
                <span className="text-[11px] font-semibold text-slate-400 flex items-center gap-1">
                  <Award className="h-3 w-3 text-amber-400" />
                  Target Grants &amp; Industry Applications:
                </span>
                <p className="text-slate-300 leading-relaxed">
                  {niche.funding_and_impact}
                </p>
              </div>

              {/* Grounded Institutional Rationale */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-1.5 md:col-span-2">
                <span className="text-[11px] font-semibold text-slate-400 flex items-center gap-1">
                  <Compass className="h-3 w-3 text-blue-400" />
                  Grounded Institutional Justification:
                </span>
                <p className="text-slate-300 leading-relaxed">
                  {niche.grounded_rationale}
                </p>
              </div>

              {/* Methodology & Laboratory Protocols */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-1.5 md:col-span-2">
                <span className="text-[11px] font-semibold text-slate-400 flex items-center gap-1">
                  <Cpu className="h-3 w-3 text-emerald-400" />
                  Technical Methodology &amp; Laboratory Protocols Required:
                </span>
                <p className="text-slate-300 leading-relaxed font-mono text-[11px]">
                  {niche.methodology_and_lab}
                </p>
              </div>
            </div>

            {/* Suggested First Milestone & Prerequisite Papers */}
            {(niche.suggested_first_milestone || niche.prerequisite_papers?.length > 0) && (
              <div className="rounded-xl border border-slate-800/60 bg-slate-950/40 p-3 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                {niche.suggested_first_milestone && (
                  <div className="flex items-center gap-1.5 text-slate-300">
                    <Calendar className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
                    <span>
                      <strong className="text-indigo-300">Immediate 6-Month Milestone:</strong>{' '}
                      {niche.suggested_first_milestone}
                    </span>
                  </div>
                )}
                {niche.prerequisite_papers?.length > 0 && (
                  <div className="text-slate-400 italic">
                    Grounded in: {niche.prerequisite_papers[0]}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Departmental Synergy Matrix */}
      {data?.synergy_matrix && data.synergy_matrix.length > 0 && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Layers className="h-4 w-4 text-purple-400" />
              <span>Cross-Departmental Collaboration Synergy Matrix</span>
            </h3>
            <span className="text-[11px] text-slate-500">Cross-department grant readiness</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {data.synergy_matrix.map((syn, i) => (
              <div
                key={i}
                className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-1.5"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-purple-300">
                    {syn.dept_a.replace('Department of ', '')} ⇄ {syn.dept_b.replace('Department of ', '')}
                  </span>
                  <span className="font-mono text-xs font-bold text-indigo-300">
                    {syn.synergy_score}% Synergy
                  </span>
                </div>
                <p className="text-xs font-medium text-white">{syn.synergy_topic}</p>
                <p className="text-[11px] text-slate-400">{syn.rationale}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
