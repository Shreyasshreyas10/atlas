import {
  Award, BookOpen, Calendar, Check, CheckCircle2, Clock, Compass, Copy,
  Cpu, Download, ExternalLink, GraduationCap, Layers, Lightbulb, Loader2,
  Search, Share2, Sparkles, Users
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { generateCollegeDepartmentRoadmaps, type DepartmentFutureWork } from '../../api/college'

interface Props {
  roadmaps: DepartmentFutureWork[]
  collegeName: string
  reportId?: number
  initialDepartment?: string | null
  onViewDepartmentPapers?: (deptName: string) => void
  onRoadmapsUpdated?: (newRoadmaps: DepartmentFutureWork[]) => void
}

export function CollegeDepartmentRoadmap({
  roadmaps,
  collegeName,
  reportId,
  initialDepartment,
  onViewDepartmentPapers,
  onRoadmapsUpdated,
}: Props) {
  const [selectedDeptIndex, setSelectedDeptIndex] = useState(0)
  const [searchTerm, setSearchTerm] = useState('')
  const [copied, setCopied] = useState(false)
  const [isSynthesizing, setIsSynthesizing] = useState(false)

  // Sync initial department if changed from parent
  useEffect(() => {
    if (initialDepartment && roadmaps.length > 0) {
      const idx = roadmaps.findIndex(
        (r) => r.department_name.toLowerCase() === initialDepartment.toLowerCase() ||
               r.clean_name.toLowerCase() === initialDepartment.toLowerCase(),
      )
      if (idx !== -1) setSelectedDeptIndex(idx)
    }
  }, [initialDepartment, roadmaps])

  if (!roadmaps || roadmaps.length === 0) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center text-xs text-slate-400">
        No department roadmaps available.
      </div>
    )
  }

  const current = roadmaps[selectedDeptIndex] || roadmaps[0]

  const handleCopyMarkdown = async () => {
    const mdLines = [
      `# Strategic Research Roadmap: ${current.department_name}`,
      `**Institution:** ${collegeName}`,
      `**Domain:** ${current.domain}`,
      `**Active Faculty:** ${current.lead_faculty.join(', ') || 'Department Faculty'}`,
      `**Current Strengths:** ${current.current_strengths.join(', ')}`,
      '',
      '## High-Impact Research Frontiers (What to Work On Further)',
      ...current.emerging_frontiers.map((f, i) => [
        `### ${i + 1}. ${f.title}`,
        `- **Problem Statement & Hypothesis:** ${f.problem_statement}`,
        `- **Recommended Tools & Lab Protocol:** ${f.tools_and_methods}`,
        `- **Expected Publication & Grant Impact:** ${f.expected_impact}`,
        '',
      ].join('\n')),
      '## Interdisciplinary Crossovers',
      ...current.interdisciplinary_crossovers.map((c) => `- **Partner:** ${c.partner_department} | **Topic:** ${c.collaborative_topic} (${c.rationale})`),
      '',
      '## Target Funding Agencies & Schemes',
      ...current.funding_opportunities.map((g) => `- ${g}`),
      '',
      '## Recommended Action Milestones',
      ...current.recommended_milestones.map((m) => `- ${m}`),
    ]
    await navigator.clipboard.writeText(mdLines.join('\n'))
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleDownloadMarkdown = () => {
    const cleanSlug = current.clean_name.toLowerCase().replace(/[^a-z0-9]+/g, '-')
    const blob = new Blob([
      `# ${current.department_name} Research Roadmap\n\nCollege: ${collegeName}\nDomain: ${current.domain}\n\n` +
      `Frontiers:\n` + current.emerging_frontiers.map((f, i) => `${i + 1}. ${f.title}\n   ${f.problem_statement}\n   Tools: ${f.tools_and_methods}\n`).join('\n')
    ], { type: 'text/markdown;charset=utf-8' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `roadmap-${cleanSlug}.md`
    link.click()
  }

  const handleTriggerAiSynthesis = async () => {
    if (!reportId || isSynthesizing) return
    setIsSynthesizing(true)
    try {
      const updated = await generateCollegeDepartmentRoadmaps(reportId, true)
      if (updated && updated.length > 0 && onRoadmapsUpdated) {
        onRoadmapsUpdated(updated)
      }
    } catch {
      // Keep existing on failure
    } finally {
      setIsSynthesizing(false)
    }
  }

  const filteredRoadmaps = roadmaps.filter((rm) =>
    rm.clean_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    rm.domain.toLowerCase().includes(searchTerm.toLowerCase()),
  )

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="rounded-2xl border border-indigo-800/60 bg-indigo-950/30 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Compass className="h-5 w-5 text-indigo-400" />
            <div>
              <h3 className="text-base font-bold text-white">
                Department Strategic Research Roadmaps &amp; Future Frontiers
              </h3>
              <p className="text-xs text-slate-300">
                Tailored actionable roadmaps detailing what each department at{' '}
                <strong className="text-indigo-200">{collegeName}</strong> can pursue next.
              </p>
            </div>
          </div>

          {reportId && (
            <button
              type="button"
              disabled={isSynthesizing}
              onClick={handleTriggerAiSynthesis}
              className="flex items-center gap-1.5 rounded-xl border border-indigo-500/40 bg-indigo-600/80 hover:bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white transition-all cursor-pointer shadow-md disabled:opacity-50"
            >
              {isSynthesizing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5 text-amber-300" />}
              <span>{isSynthesizing ? 'Synthesizing...' : 'Enhance with AI Reasoning'}</span>
            </button>
          )}
        </div>
      </div>

      {/* Search & Department Selector Pills */}
      <div className="space-y-2">
        {roadmaps.length > 6 && (
          <div className="relative max-w-xs">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filter departments..."
              className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 pl-8 pr-3 py-1 text-xs text-white placeholder-slate-500 focus:outline-none"
            />
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          {filteredRoadmaps.map((rm) => {
            const originalIndex = roadmaps.findIndex((r) => r.department_name === rm.department_name)
            const isSelected = selectedDeptIndex === originalIndex
            return (
              <button
                key={rm.department_name}
                type="button"
                onClick={() => setSelectedDeptIndex(originalIndex)}
                className={`flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
                  isSelected
                    ? 'bg-gradient-to-r from-indigo-600 to-indigo-500 text-white shadow-lg shadow-indigo-600/30 border border-indigo-400/40'
                    : 'bg-slate-900/80 text-slate-400 hover:text-white border border-slate-800 hover:border-slate-700'
                }`}
              >
                <Layers className="h-3.5 w-3.5" />
                <span>{rm.clean_name}</span>
              </button>
            )
          })}
        </div>
      </div>

      {/* Active Department Roadmap Card */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-6">
        {/* Department Profile Row */}
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-800/80 pb-4">
          <div className="space-y-1">
            <h4 className="text-lg font-bold text-white flex items-center gap-2">
              <BookOpen className="h-5 w-5 text-indigo-400" />
              {current.department_name}
            </h4>
            <div className="flex items-center gap-3 text-xs">
              <span className="text-indigo-300 font-medium">Domain: {current.domain}</span>
              {onViewDepartmentPapers && (
                <button
                  type="button"
                  onClick={() => onViewDepartmentPapers(current.department_name)}
                  className="flex items-center gap-1 text-purple-400 hover:text-purple-300 font-semibold cursor-pointer"
                >
                  View Publications <ExternalLink className="h-3 w-3" />
                </button>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleCopyMarkdown}
              className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 hover:bg-slate-700 px-3 py-1.5 text-xs text-slate-200 transition-colors cursor-pointer"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
              <span>{copied ? 'Copied!' : 'Copy Brief'}</span>
            </button>
            <button
              type="button"
              onClick={handleDownloadMarkdown}
              className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 hover:bg-slate-700 px-3 py-1.5 text-xs text-slate-200 transition-colors cursor-pointer"
            >
              <Download className="h-3.5 w-3.5" />
              <span>.md</span>
            </button>
          </div>
        </div>

        {/* Lead Faculty & Current Strengths */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {current.lead_faculty.length > 0 && (
            <div className="space-y-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Users className="h-3.5 w-3.5 text-purple-400" /> Verified Publishing Faculty:
              </span>
              <div className="flex flex-wrap gap-1">
                {current.lead_faculty.slice(0, 5).map((f, i) => (
                  <span
                    key={i}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-purple-950/40 border border-purple-800/40 text-[10px] text-purple-300 font-mono"
                  >
                    {f}
                  </span>
                ))}
              </div>
            </div>
          )}

          {current.current_strengths.length > 0 && (
            <div className="space-y-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Award className="h-3.5 w-3.5 text-amber-400" /> Current Published Topics &amp; Strengths:
              </span>
              <div className="flex flex-wrap gap-1">
                {current.current_strengths.map((t, i) => (
                  <span
                    key={i}
                    className="px-2 py-0.5 rounded-md bg-amber-500/10 border border-amber-500/20 text-[11px] text-amber-200"
                  >
                    {t}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Emerging Frontiers / What the department can work on further */}
        <div className="space-y-4">
          <h5 className="text-sm font-bold text-white flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-emerald-400" />
            <span>High-Impact Research Frontiers To Work On Further</span>
          </h5>

          <div className="grid grid-cols-1 gap-4">
            {current.emerging_frontiers.map((f, i) => (
              <div
                key={i}
                className="rounded-xl border border-emerald-900/40 bg-gradient-to-br from-slate-950/80 to-emerald-950/20 p-4 space-y-3 shadow-md hover:border-emerald-700/60 transition-all"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-emerald-500/20 text-emerald-300 font-mono text-xs font-bold border border-emerald-500/30">
                      {i + 1}
                    </span>
                    <h6 className="text-sm font-bold text-white">{f.title}</h6>
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                    Frontier Horizon
                  </span>
                </div>

                <div className="space-y-1.5 text-xs">
                  <div>
                    <strong className="text-indigo-300 block mb-0.5">Core Problem Statement &amp; Hypothesis:</strong>
                    <p className="text-slate-300 leading-relaxed">{f.problem_statement}</p>
                  </div>

                  <div>
                    <strong className="text-teal-300 block mb-0.5 flex items-center gap-1">
                      <Cpu className="h-3.5 w-3.5" /> Recommended Tools, Frameworks &amp; Lab Protocol:
                    </strong>
                    <p className="text-slate-300 leading-relaxed font-mono text-[11px] bg-slate-950/60 p-2 rounded-lg border border-slate-800/80">
                      {f.tools_and_methods}
                    </p>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                    <div>
                      <strong className="text-amber-300 block mb-0.5 flex items-center gap-1">
                        <Lightbulb className="h-3.5 w-3.5" /> Publication &amp; Grant Impact:
                      </strong>
                      <p className="text-slate-300 text-[11px]">{f.expected_impact}</p>
                    </div>
                    <div>
                      <strong className="text-purple-300 block mb-0.5 flex items-center gap-1">
                        <GraduationCap className="h-3.5 w-3.5" /> Capstone / PG Thesis Focus:
                      </strong>
                      <p className="text-slate-300 text-[11px]">
                        Benchtop prototype implementation and experimental baseline benchmarking.
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Interdisciplinary Collaboration Opportunities */}
        {current.interdisciplinary_crossovers.length > 0 && (
          <div className="space-y-3 pt-2 border-t border-slate-800/80">
            <h5 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <Share2 className="h-3.5 w-3.5 text-purple-400" />
              <span>Interdisciplinary Crossover Partnerships with Other Departments</span>
            </h5>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {current.interdisciplinary_crossovers.map((cross, i) => (
                <div
                  key={i}
                  className="rounded-xl border border-purple-900/40 bg-purple-950/20 p-3 space-y-1 text-xs"
                >
                  <p className="font-bold text-purple-200">
                    Partner: {cross.partner_department.replace('Department of ', '')}
                  </p>
                  <p className="text-white font-medium text-[11px]">{cross.collaborative_topic}</p>
                  <p className="text-slate-400 text-[11px] leading-relaxed">{cross.rationale}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Funding & 6/12 Month Milestones */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-slate-800/80">
          <div className="space-y-2">
            <h5 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-1.5">
              <Award className="h-3.5 w-3.5 text-amber-400" />
              <span>Target Funding Schemes:</span>
            </h5>
            <ul className="space-y-1.5 text-xs text-slate-300">
              {current.funding_opportunities.map((grant, i) => (
                <li key={i} className="flex items-center gap-2">
                  <CheckCircle2 className="h-3.5 w-3.5 text-amber-400 shrink-0" />
                  <span>{grant}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="space-y-2">
            <h5 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5 text-indigo-400" />
              <span>Recommended Action Milestones:</span>
            </h5>
            <ul className="space-y-1.5 text-xs text-slate-300">
              {current.recommended_milestones.map((ms, i) => (
                <li key={i} className="flex items-start gap-2">
                  <Calendar className="h-3.5 w-3.5 text-indigo-400 shrink-0 mt-0.5" />
                  <span>{ms}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
