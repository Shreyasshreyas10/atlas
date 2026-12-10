import { useMutation } from '@tanstack/react-query'
import { apiUrl } from '../api/base'
import {
  AlertCircle, Calendar, Compass, GraduationCap, Layers, Sparkles, Tag, Users,
} from 'lucide-react'
import { useState } from 'react'
import {
  createInstitutionReport,
  previewAffiliationStrings,
  searchInstitutions,
  type AffiliationPreviewItem,
  type InstitutionReport,
  type InstitutionSearchCandidate,
} from '../api/college'
import { AffiliationPreviewModal } from '../components/AffiliationPreviewModal'
import { CollegeSearchForm } from '../components/CollegeSearchForm'
import { CollegeAuthorsList } from '../components/college/CollegeAuthorsList'
import { CollegeDepartmentRoadmap } from '../components/college/CollegeDepartmentRoadmap'
import { CollegeFutureNiche } from '../components/college/CollegeFutureNiche'
import { CollegeOverviewTab } from '../components/college/CollegeOverviewTab'
import { CollegePapersExplorer } from '../components/college/CollegePapersExplorer'
import { CollegeReportHeader } from '../components/college/CollegeReportHeader'
import { CollegeTopicsExplorer } from '../components/college/CollegeTopicsExplorer'

type CollegeTab = 'overview' | 'papers' | 'departments' | 'roadmaps' | 'topics' | 'niche'

export function CollegePage() {
  const [searchMode, setSearchMode] = useState<'registered' | 'affiliation_text'>('registered')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedInstitutions, setSelectedInstitutions] = useState<InstitutionSearchCandidate[]>([])
  const [affiliationVariants, setAffiliationVariants] = useState<string[]>([])
  const [newVariantInput, setNewVariantInput] = useState('')
  const [yearFrom, setYearFrom] = useState(2018)
  const [yearTo, setYearTo] = useState(2024)
  const [baselineCountry, setBaselineCountry] = useState('IN')
  const [countryFilter, setCountryFilter] = useState('IN')
  const [currentReport, setCurrentReport] = useState<InstitutionReport | null>(null)

  // Active tab & filter drilldown states
  const [activeTab, setActiveTab] = useState<CollegeTab>('overview')
  const [filterYear, setFilterYear] = useState<number | null>(null)
  const [filterDept, setFilterDept] = useState<string | null>(null)
  const [filterAuthor, setFilterAuthor] = useState<string | null>(null)
  const [filterTopic, setFilterTopic] = useState<string | null>(null)

  // Preview Modal state
  const [isPreviewOpen, setIsPreviewOpen] = useState(false)
  const [previewItems, setPreviewItems] = useState<AffiliationPreviewItem[]>([])

  const searchMutation = useMutation({ mutationFn: (q: string) => searchInstitutions(q) })

  const previewMutation = useMutation({
    mutationFn: async () => {
      const vars = [...affiliationVariants]
      if (newVariantInput.trim() && !vars.includes(newVariantInput.trim())) vars.push(newVariantInput.trim())
      return previewAffiliationStrings({
        variants: vars,
        institution_ids: selectedInstitutions.map((i) => i.id),
        country: countryFilter,
        limit: 20,
      })
    },
    onSuccess: (data) => setPreviewItems(data),
  })

  const reportMutation = useMutation({
    mutationFn: async () => {
      if (!selectedInstitutions.length && !affiliationVariants.length) {
        throw new Error('Please select at least one institution or add an affiliation text variant.')
      }
      if (yearFrom > yearTo) throw new Error('Year From must be less than or equal to Year To.')
      return createInstitutionReport({
        institution_ids: selectedInstitutions.map((i) => i.id),
        affiliation_variants: affiliationVariants,
        year_from: yearFrom,
        year_to: yearTo,
        baseline_country: baselineCountry,
        country_filter: countryFilter,
      })
    },
    onSuccess: (data) => {
      setCurrentReport(data)
      setActiveTab('overview')
    },
  })

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (searchQuery.trim()) searchMutation.mutate(searchQuery.trim())
  }

  const handleSelectCandidate = (candidate: InstitutionSearchCandidate) => {
    if (candidate.kind === 'campus' && candidate.affiliation_variant) {
      // Specific campus selected — isolate strictly to this campus variant
      setAffiliationVariants([candidate.affiliation_variant])
      setSearchMode('affiliation_text')
      setSelectedInstitutions([])
    } else if (candidate.kind === 'author') {
      if (candidate.affiliation_variant) {
        setAffiliationVariants([candidate.affiliation_variant])
        setSearchMode('affiliation_text')
        setSelectedInstitutions([])
      } else if (candidate.institution_id) {
        setSelectedInstitutions([candidate])
        setAffiliationVariants([])
      }
      setFilterAuthor(candidate.author_name || candidate.display_name)
    } else {
      // Single college focus: replace previous selections so only that college is selected
      setSelectedInstitutions([candidate])
      setAffiliationVariants([])
    }
  }

  const handleRemoveInstitution = (id: string) => {
    setSelectedInstitutions((prev) => prev.filter((c) => c.id !== id))
  }

  const handleAddVariant = (v: string) => {
    const trimmed = v.trim()
    if (trimmed && !affiliationVariants.includes(trimmed)) {
      setAffiliationVariants((prev) => [...prev, trimmed])
    }
  }

  const handleRemoveVariant = (v: string) => {
    setAffiliationVariants((prev) => prev.filter((x) => x !== v))
  }

  const handleTriggerFallback = (fallbackQueryText: string) => {
    setSearchMode('affiliation_text')
    if (fallbackQueryText.trim()) handleAddVariant(fallbackQueryText.trim())
  }

  const handleOpenPreview = () => {
    setIsPreviewOpen(true)
    previewMutation.mutate()
  }

  const handleDownloadPdf = () => {
    if (!currentReport) return
    const link = document.createElement('a')
    link.href = apiUrl(`/api/institutions/report/${currentReport.id}.pdf`)
    link.download = `college-report-${currentReport.id}.pdf`
    link.click()
  }

  const handleSelectYearFromChart = (year: number) => {
    setFilterYear(year)
    setFilterDept(null)
    setFilterAuthor(null)
    setFilterTopic(null)
    setActiveTab('papers')
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Top Header & Search Card */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 md:p-8 backdrop-blur-md shadow-xl shadow-black/30 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600/20 text-indigo-400 border border-indigo-500/30">
              <GraduationCap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white">
                College Research Intelligence View
              </h1>
              <p className="text-xs text-slate-400">
                Target specific colleges, campuses, departments, authors, topics, and future niche research frontiers.
              </p>
            </div>
          </div>
        </div>

        {/* Search Mode Forms & Controls */}
        <CollegeSearchForm
          searchMode={searchMode}
          setSearchMode={setSearchMode}
          searchQuery={searchQuery}
          setSearchQuery={setSearchQuery}
          handleSearch={handleSearch}
          isSearching={searchMutation.isPending}
          candidates={searchMutation.data}
          selectedInstitutions={selectedInstitutions}
          onSelectCandidate={handleSelectCandidate}
          onRemoveInstitution={handleRemoveInstitution}
          affiliationVariants={affiliationVariants}
          onAddVariant={handleAddVariant}
          onRemoveVariant={handleRemoveVariant}
          newVariantInput={newVariantInput}
          setNewVariantInput={setNewVariantInput}
          yearFrom={yearFrom}
          setYearFrom={setYearFrom}
          yearTo={yearTo}
          setYearTo={setYearTo}
          baselineCountry={baselineCountry}
          setBaselineCountry={setBaselineCountry}
          countryFilter={countryFilter}
          setCountryFilter={setCountryFilter}
          onGenerateReport={() => reportMutation.mutate()}
          isGenerating={reportMutation.isPending}
          onOpenPreview={handleOpenPreview}
          onTriggerFallback={handleTriggerFallback}
        />

        {reportMutation.isError && (
          <div className="rounded-xl border border-rose-800/60 bg-rose-950/30 p-3 text-xs text-rose-300 flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{reportMutation.error instanceof Error ? reportMutation.error.message : 'Error generating report'}</span>
          </div>
        )}
      </div>

      {/* Main Report View */}
      {currentReport && (
        <div className="space-y-6">
          <CollegeReportHeader report={currentReport} onDownloadPdf={handleDownloadPdf} />

          {/* Depth Navigation Tabs */}
          <div className="flex flex-wrap border-b border-slate-800 gap-1">
            {[
              { id: 'overview' as const, label: 'Overview & Metrics', icon: Layers },
              {
                id: 'papers' as const,
                label: 'Papers by Year & Filters',
                icon: Calendar,
                badge: filterYear ? (
                  <span className="px-1.5 py-0.2 rounded bg-indigo-600 text-white text-[10px]">
                    {filterYear}
                  </span>
                ) : null,
              },
              {
                id: 'departments' as const,
                label: `Departments & Authors (${currentReport.top_authors?.length ?? 0})`,
                icon: Users,
              },
              {
                id: 'roadmaps' as const,
                label: 'Department Roadmaps',
                icon: Compass,
                color: 'text-emerald-400',
                activeColor: 'border-emerald-500 text-emerald-400 bg-emerald-500/5',
              },
              {
                id: 'topics' as const,
                label: `All Topics (${currentReport.top_topics_summary?.length ?? 0})`,
                icon: Tag,
              },
              {
                id: 'niche' as const,
                label: 'Niche Synthesis',
                icon: Sparkles,
                color: 'text-amber-400',
                activeColor: 'border-amber-500 text-amber-300 bg-amber-500/5',
              },
            ].map((tab) => {
              const Icon = tab.icon
              const isActive = activeTab === tab.id
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition-all cursor-pointer ${
                    isActive
                      ? (tab.activeColor ?? 'border-indigo-500 text-indigo-400 bg-indigo-500/5')
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Icon className={`h-4 w-4 ${tab.color ?? ''}`} />
                  <span>{tab.label}</span>
                  {tab.badge}
                </button>
              )
            })}
          </div>

          {/* Tab 1: Overview */}
          {activeTab === 'overview' && (
            <CollegeOverviewTab report={currentReport} onSelectYear={handleSelectYearFromChart} />
          )}

          {/* Tab 2: Papers by Year & Filters */}
          {activeTab === 'papers' && (
            <CollegePapersExplorer
              reportId={currentReport.id}
              initialYear={filterYear}
              initialDepartment={filterDept}
              initialAuthor={filterAuthor}
              initialTopic={filterTopic}
              onClearFilters={() => {
                setFilterYear(null)
                setFilterDept(null)
                setFilterAuthor(null)
                setFilterTopic(null)
              }}
            />
          )}

          {/* Tab 3: Departments & Authors */}
          {activeTab === 'departments' && (
            <CollegeAuthorsList
              authors={currentReport.top_authors || []}
              departments={currentReport.departments || []}
              onSelectAuthor={(author) => {
                setFilterAuthor(author)
                setFilterDept(null)
                setFilterTopic(null)
                setActiveTab('papers')
              }}
              onSelectDepartment={(dept) => {
                setFilterDept(dept)
                setFilterAuthor(null)
                setFilterTopic(null)
                setActiveTab('papers')
              }}
              onSelectDepartmentRoadmap={(dept) => {
                setFilterDept(dept)
                setActiveTab('roadmaps')
              }}
            />
          )}

          {/* Tab 4: Department Roadmaps */}
          {activeTab === 'roadmaps' && (
            <CollegeDepartmentRoadmap
              roadmaps={currentReport.department_roadmaps || []}
              collegeName={currentReport.name}
              reportId={currentReport.id}
              initialDepartment={filterDept}
              onViewDepartmentPapers={(dept) => {
                setFilterDept(dept)
                setFilterAuthor(null)
                setFilterTopic(null)
                setActiveTab('papers')
              }}
              onRoadmapsUpdated={(newRoadmaps) => {
                setCurrentReport((prev) => (prev ? { ...prev, department_roadmaps: newRoadmaps } : null))
              }}
            />
          )}

          {/* Tab 5: All Published Topics */}
          {activeTab === 'topics' && (
            <CollegeTopicsExplorer
              topics={currentReport.top_topics_summary || []}
              onSelectTopic={(topic) => {
                setFilterTopic(topic)
                setFilterDept(null)
                setFilterAuthor(null)
                setActiveTab('papers')
              }}
            />
          )}

          {/* Tab 6: Future Niche Research & Depth Strategic Analytics */}
          {activeTab === 'niche' && (
            <CollegeFutureNiche
              reportId={currentReport.id}
              collegeName={currentReport.name}
            />
          )}
        </div>
      )}

      {/* Preview Modal */}
      <AffiliationPreviewModal
        isOpen={isPreviewOpen}
        onClose={() => setIsPreviewOpen(false)}
        items={previewItems}
        isLoading={previewMutation.isPending}
        onAddVariant={(v) => {
          handleAddVariant(v)
          setIsPreviewOpen(false)
        }}
      />
    </div>
  )
}
