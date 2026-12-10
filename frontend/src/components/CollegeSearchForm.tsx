import {
  AlertTriangle,
  ArrowRight,
  Building2,
  Check,
  Eye,
  Loader2,
  Plus,
  Search,
  Tag,
  X,
} from 'lucide-react'
import type React from 'react'
import type { InstitutionSearchCandidate } from '../api/college'

interface CollegeSearchFormProps {
  searchMode: 'registered' | 'affiliation_text'
  setSearchMode: (m: 'registered' | 'affiliation_text') => void
  searchQuery: string
  setSearchQuery: (q: string) => void
  handleSearch: (e: React.FormEvent) => void
  isSearching: boolean
  candidates: InstitutionSearchCandidate[] | undefined
  selectedInstitutions: InstitutionSearchCandidate[]
  onSelectCandidate: (c: InstitutionSearchCandidate) => void
  onRemoveInstitution: (id: string) => void
  affiliationVariants: string[]
  onAddVariant: (v: string) => void
  onRemoveVariant: (v: string) => void
  newVariantInput: string
  setNewVariantInput: (v: string) => void
  yearFrom: number
  setYearFrom: (y: number) => void
  yearTo: number
  setYearTo: (y: number) => void
  baselineCountry: string
  setBaselineCountry: (c: string) => void
  countryFilter: string
  setCountryFilter: (c: string) => void
  onGenerateReport: () => void
  isGenerating: boolean
  onOpenPreview: () => void
  onTriggerFallback: (query: string) => void
}

export function CollegeSearchForm({
  searchMode,
  setSearchMode,
  searchQuery,
  setSearchQuery,
  handleSearch,
  isSearching,
  candidates,
  selectedInstitutions,
  onSelectCandidate,
  onRemoveInstitution,
  affiliationVariants,
  onAddVariant,
  onRemoveVariant,
  newVariantInput,
  setNewVariantInput,
  yearFrom,
  setYearFrom,
  yearTo,
  setYearTo,
  baselineCountry,
  setBaselineCountry,
  countryFilter,
  setCountryFilter,
  onGenerateReport,
  isGenerating,
  onOpenPreview,
  onTriggerFallback,
}: CollegeSearchFormProps) {
  const showFallback =
    searchMode === 'registered' &&
    candidates !== undefined &&
    searchQuery.trim().length > 0 &&
    (candidates.length === 0 || (candidates.length > 0 && candidates[0].works_count < 50))

  const handleAddVariantSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (newVariantInput.trim()) {
      onAddVariant(newVariantInput.trim())
      setNewVariantInput('')
    }
  }

  const hasSelections = selectedInstitutions.length > 0 || affiliationVariants.length > 0

  return (
    <div className="space-y-4">
      {/* Mode Selector Tabs */}
      <div className="flex border-b border-slate-800">
        <button
          type="button"
          onClick={() => setSearchMode('registered')}
          className={`flex items-center gap-2 px-4 py-2 text-xs font-semibold border-b-2 transition-all cursor-pointer ${
            searchMode === 'registered'
              ? 'border-indigo-500 text-indigo-400 bg-indigo-500/5'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Building2 className="h-4 w-4" />
          Registered Institution
        </button>
        <button
          type="button"
          onClick={() => setSearchMode('affiliation_text')}
          className={`flex items-center gap-2 px-4 py-2 text-xs font-semibold border-b-2 transition-all cursor-pointer ${
            searchMode === 'affiliation_text'
              ? 'border-indigo-500 text-indigo-400 bg-indigo-500/5'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Tag className="h-4 w-4" />
          By Affiliation Text (Variants &amp; Wildcards)
        </button>
      </div>

      {/* Mode A: Registered Institution Search */}
      {searchMode === 'registered' ? (
        <div className="space-y-3">
          <form onSubmit={handleSearch} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search institution name (e.g. 'KLE Technological University', 'IIT Bombay')..."
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 pl-10 pr-4 py-2 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>
            <button
              type="submit"
              disabled={isSearching || !searchQuery.trim()}
              className="flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-xs font-semibold text-white transition-all cursor-pointer"
            >
              {isSearching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              Search
            </button>
          </form>

          {/* Automatic Fallback Banner */}
          {showFallback && (
            <div className="rounded-xl border border-amber-800/70 bg-amber-950/30 p-3.5 text-xs text-amber-200 flex flex-wrap items-center justify-between gap-3 shadow-md animate-in fade-in">
              <div className="flex items-start gap-2.5 max-w-xl">
                <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold text-amber-300">
                    {candidates.length === 0
                      ? `No registered OpenAlex records found for "${searchQuery}".`
                      : `Top matched record has only ${candidates[0].works_count} works.`}
                  </p>
                  <p className="text-[11px] text-amber-200/80 mt-0.5">
                    Many Indian colleges are indexed under raw affiliation strings. Try searching by affiliation text!
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => onTriggerFallback(searchQuery)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 px-3 py-1.5 text-xs font-bold text-slate-950 transition-colors shadow-sm cursor-pointer"
              >
                Search by Affiliation Text <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {/* Search Candidates Grid */}
          {candidates && candidates.length > 0 && (
            <div className="space-y-2 pt-1 border-t border-slate-800/80">
              <span className="text-xs font-semibold text-slate-400">Search Results (Click to select &amp; target):</span>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2 max-h-56 overflow-y-auto">
                {candidates.map((cand) => {
                  const isSelected =
                    selectedInstitutions.some((c) => c.id === cand.id) ||
                    (Boolean(cand.affiliation_variant) && affiliationVariants.includes(cand.affiliation_variant!))
                  return (
                    <button
                      key={cand.id}
                      type="button"
                      onClick={() => onSelectCandidate(cand)}
                      className={`flex items-center justify-between rounded-xl border p-2.5 text-left text-xs transition-colors cursor-pointer ${
                        isSelected
                          ? 'border-indigo-500 bg-indigo-950/30 text-indigo-200'
                          : 'border-slate-800 bg-slate-950/40 text-slate-300 hover:border-slate-700'
                      }`}
                    >
                      <div className="min-w-0 pr-2 space-y-0.5">
                        <div className="flex items-center gap-1.5">
                          {cand.kind === 'campus' && (
                            <span className="px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 text-[9px] font-bold uppercase">
                              Campus / College
                            </span>
                          )}
                          {cand.kind === 'author' && (
                            <span className="px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-300 border border-purple-500/30 text-[9px] font-bold uppercase">
                              Faculty / Author
                            </span>
                          )}
                          {cand.kind === 'institution' && (
                            <span className="px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 border border-blue-500/30 text-[9px] font-bold uppercase">
                              Institution
                            </span>
                          )}
                        </div>
                        <p className="font-semibold truncate">{cand.display_name}</p>
                        <p className="text-[10px] text-slate-500">
                          {cand.country_code ? `${cand.country_code} • ` : ''}
                          {cand.works_count.toLocaleString()} works in OpenAlex
                        </p>
                      </div>
                      {isSelected ? (
                        <Check className="h-4 w-4 text-emerald-400 shrink-0" />
                      ) : (
                        <Plus className="h-4 w-4 text-slate-500 hover:text-indigo-400 shrink-0" />
                      )}
                    </button>
                  )
                })}
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Mode B: By Affiliation Text */
        <div className="space-y-3">
          <form onSubmit={handleAddVariantSubmit} className="flex gap-2">
            <div className="relative flex-1">
              <Tag className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
              <input
                type="text"
                value={newVariantInput}
                onChange={(e) => setNewVariantInput(e.target.value)}
                placeholder="Type name variant (e.g. 'KLE Technological University', 'KLE Tech*', 'B V Bhoomaraddi')..."
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 pl-10 pr-4 py-2 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>
            <button
              type="submit"
              disabled={!newVariantInput.trim()}
              className="flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-xs font-semibold text-white transition-all cursor-pointer"
            >
              <Plus className="h-4 w-4" /> Add Variant
            </button>
          </form>

          {/* Affiliation Variant Chips */}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <span className="text-[11px] font-semibold text-slate-400">Active Name Variants:</span>
            {affiliationVariants.length === 0 ? (
              <span className="text-xs text-slate-500 italic">No variants added yet. Type a variant above or use a suggested preset.</span>
            ) : (
              affiliationVariants.map((v) => (
                <span
                  key={v}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-purple-500/30 bg-purple-500/10 px-2.5 py-1 text-xs font-medium text-purple-200"
                >
                  <Tag className="h-3.5 w-3.5 text-purple-400" />
                  <span>{v}</span>
                  <button type="button" onClick={() => onRemoveVariant(v)} className="ml-1 hover:text-white">
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))
            )}
          </div>
        </div>
      )}

      {/* Selected Institutions Chips */}
      {selectedInstitutions.length > 0 && (
        <div className="space-y-1.5 pt-2 border-t border-slate-800/80">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-indigo-300 flex items-center gap-1.5">
              <Building2 className="h-3.5 w-3.5 text-indigo-400" />
              Targeted College (Strict Single College Scope):
            </span>
            <span className="text-[10px] text-emerald-400 font-mono bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
              Only This College
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            {selectedInstitutions.map((inst) => (
              <span
                key={inst.id}
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-xs font-medium text-indigo-200"
              >
                <span>{inst.display_name}</span>
                <button
                  type="button"
                  onClick={() => onRemoveInstitution(inst.id)}
                  title="Remove college selection"
                  className="ml-1 hover:text-white cursor-pointer"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Filter Controls & Action Buttons */}
      <div className="grid grid-cols-1 sm:grid-cols-5 gap-3 pt-3 border-t border-slate-800/80 items-end">
        <div>
          <label className="text-[11px] font-semibold text-slate-400">Year From</label>
          <input
            type="number"
            value={yearFrom}
            onChange={(e) => setYearFrom(Number(e.target.value))}
            className="mt-1 w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-200"
          />
        </div>
        <div>
          <label className="text-[11px] font-semibold text-slate-400">Year To</label>
          <input
            type="number"
            value={yearTo}
            onChange={(e) => setYearTo(Number(e.target.value))}
            className="mt-1 w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-200"
          />
        </div>
        <div>
          <label className="text-[11px] font-semibold text-slate-400">Affiliation Country</label>
          <select
            value={countryFilter}
            onChange={(e) => setCountryFilter(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-200"
          >
            <option value="IN">India (IN - default)</option>
            <option value="US">United States (US)</option>
            <option value="GB">United Kingdom (GB)</option>
            <option value="ALL">All Countries</option>
          </select>
        </div>
        <div>
          <label className="text-[11px] font-semibold text-slate-400">National Baseline</label>
          <select
            value={baselineCountry}
            onChange={(e) => setBaselineCountry(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-200"
          >
            <option value="IN">India (IN)</option>
            <option value="US">United States (US)</option>
            <option value="GB">United Kingdom (GB)</option>
          </select>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={!hasSelections}
            onClick={onOpenPreview}
            title="Preview matching raw affiliation strings"
            className="flex-1 flex items-center justify-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800/80 hover:bg-slate-700 disabled:opacity-40 px-3 py-2 text-xs font-semibold text-slate-200 transition-all cursor-pointer"
          >
            <Eye className="h-3.5 w-3.5 text-slate-400" />
            Preview
          </button>
          <button
            type="button"
            disabled={isGenerating || !hasSelections}
            onClick={onGenerateReport}
            className="flex-2 flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-indigo-500 hover:from-indigo-500 hover:to-indigo-400 disabled:opacity-50 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-indigo-600/20 transition-all cursor-pointer"
          >
            {isGenerating ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Generate Report'}
          </button>
        </div>
      </div>
    </div>
  )
}
