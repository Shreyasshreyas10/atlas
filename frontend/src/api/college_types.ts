export type UnifiedSearchCandidate = {
  id: string
  display_name: string
  kind: 'institution' | 'campus' | 'author'
  country_code: string | null
  type: string | null
  works_count: number
  cited_by_count: number
  homepage_url?: string | null
  affiliation_variant?: string | null
  author_name?: string | null
  institution_id?: string | null
  lineage?: string[]
}

export type InstitutionSearchCandidate = UnifiedSearchCandidate

export type YearlyWorkCount = {
  year: number
  count: number
}

export type SubfieldMetric = {
  id: string
  display_name: string
  count: number
  share: number
}

export type GrowthMetric = {
  id: string
  display_name: string
  recent_count: number
  prev_count: number
  growth_abs: number
  growth_pct: number | null
}

export type BlindSpotMetric = {
  id: string
  display_name: string
  country_count: number
  country_share: number
  expected_count: number
  actual_count: number
  achieved_ratio: number
  is_blind_spot: boolean
  reason: string
}

export type TopCitedWork = {
  id: string
  title: string
  year: number | null
  cited_by_count: number
  doi: string | null
  venue: string | null
  authors: string[]
}

export type AffiliationPreviewItem = {
  affiliation: string
  count: number
}

export type CollegeAuthorItem = {
  id?: string | null
  name: string
  works_count: number
  citations_count: number
  h_index?: number
  avg_citations?: number
  departments: string[]
  top_topics: string[]
  recent_year?: number | null
}

export type VenueMetric = {
  name: string
  count: number
  citations: number
}

export type DepartmentMetricItem = {
  department: string
  works: number
  citations: number
  avg_citations: number
  authors_count: number
}

export type YearlyCitationMetric = {
  year: number
  works: number
  citations: number
  avg_citations: number
}

export type CollegeAnalyticsSummary = {
  h_index: number
  avg_citations: number
  total_authors: number
  total_departments: number
  open_access_count: number
  open_access_pct: number
  top_venues: VenueMetric[]
  interdisciplinary_count: number
  interdisciplinary_pct: number
  avg_authors_per_paper: number
  single_author_count: number
  multi_author_count: number
  yearly_citations: YearlyCitationMetric[]
  department_metrics: DepartmentMetricItem[]
}

export type DepartmentRoadmapFrontier = {
  title: string
  problem_statement: string
  tools_and_methods: string
  expected_impact: string
}

export type DepartmentRoadmapCrossover = {
  partner_department: string
  collaborative_topic: string
  rationale: string
}

export type DepartmentFutureWork = {
  department_name: string
  clean_name: string
  domain: string
  current_strengths: string[]
  lead_faculty: string[]
  emerging_frontiers: DepartmentRoadmapFrontier[]
  interdisciplinary_crossovers: DepartmentRoadmapCrossover[]
  funding_opportunities: string[]
  recommended_milestones: string[]
}

export type CollegeDepartmentItem = {
  name: string
  works_count: number
  citations_count: number
  authors_count: number
  top_topics: string[]
}

export type CollegeTopicItem = {
  id: string
  name: string
  subfield?: string | null
  field?: string | null
  domain?: string | null
  works_count: number
  citations_count: number
  recent_works_count: number
  authors: string[]
  departments: string[]
}

export type CollegePaperItem = {
  id: string
  title: string
  year: number | null
  citations: number
  doi?: string | null
  venue?: string | null
  abstract?: string | null
  is_oa?: boolean
  authors: string[]
  departments: string[]
  topics: string[]
  primary_topic?: string | null
}

export type CollegePapersResponse = {
  total: number
  page: number
  page_size: number
  papers: CollegePaperItem[]
  available_years: number[]
  available_departments: string[]
  available_topics: string[]
  available_authors: string[]
}

export type NicheDirectionItem = {
  id: string
  title: string
  niche_depth_category: string
  depth_question: string
  target_departments: string[]
  lead_faculty: string[]
  grounded_rationale: string
  methodology_and_lab: string
  funding_and_impact: string
  readiness_score: number
  suggested_first_milestone?: string | null
  prerequisite_papers: string[]
}

export type DepartmentSynergyItem = {
  dept_a: string
  dept_b: string
  synergy_topic: string
  synergy_score: number
  rationale: string
}

export type CollegeFutureDirectionsResponse = {
  institution_name: string
  readiness_index: number
  directions: NicheDirectionItem[]
  synergy_matrix: DepartmentSynergyItem[]
  generated_via: 'llm' | 'heuristic'
}

export type InstitutionReport = {
  id: number
  institution_ids: string[]
  affiliation_variants: string[]
  name: string
  coverage_mode: string
  coverage_note: string
  year_from: number
  year_to: number
  baseline_country: string
  country_filter?: string | null
  total_works: number
  total_citations: number
  warning: string | null
  department_proxy_note: string
  works_per_year: YearlyWorkCount[]
  top_subfields: SubfieldMetric[]
  top_fields: SubfieldMetric[]
  growth: GrowthMetric[]
  blind_spots: BlindSpotMetric[]
  most_cited_works: TopCitedWork[]
  common_affiliation_strings: AffiliationPreviewItem[]
  departments?: CollegeDepartmentItem[]
  top_authors?: CollegeAuthorItem[]
  top_topics_summary?: CollegeTopicItem[]
  analytics_summary?: CollegeAnalyticsSummary | null
  department_roadmaps?: DepartmentFutureWork[]
  created_at: string
}

export type CreateReportInput = {
  institution_id?: string
  institution_ids?: string[]
  affiliation_variants?: string[]
  year_from?: number
  year_to?: number
  baseline_country?: string
  country_filter?: string
  force_refresh?: boolean
}
