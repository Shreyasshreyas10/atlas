# ATLAS Decisions

## Stage 0

- **Repo layout:** Workspace root is the project root (`backend/`, `frontend/`, …). SPEC section 3’s `atlas/` label refers to this repo, not a nested subdirectory.
- **Stage 0 stubs:** Router and service modules listed in SPEC exist as empty or placeholder modules so the folder structure matches; only `/api/health` and `/api/settings/status` are implemented.
- **SQLite path:** Database file is `{DATA_DIR}/atlas.db` (default `./data/atlas.db` under the repo root).
- **CORS:** Backend allows `http://localhost:5173` for local Vite development.
- **make demo:** Stage 0 target prints that the demo dataset is not yet available (import arrives in a later stage).
- **Python version:** SPEC asks for 3.11; the local environment has 3.14. Stage 0 uses the available interpreter; revisit if later ML packages fail to install.
- **React:** Pinned to React 18 per SPEC (Vite scaffold had React 19).
- **Tailwind:** Tailwind v4 via `@tailwindcss/vite` (current Vite-compatible setup).
- **Make on Windows:** GNU Make (ezwinports) is used for `make` targets. `make.bat` is a fallback if `make` is not on PATH.
- **settings/status:** Returns booleans for key presence plus `llm_provider` as the configured string value (not a secret).

## Stage 1

- **Pipeline stops after cleaning:** Stage 1 sets `status=done` / `stage=done` after fetch+clean so the UI can show papers. Later stages will insert embedding→gaps before `done`.
- **OpenAlex search:** Uses query param `search` plus `filter=publication_year:FROM-TO,has_abstract:true`, `per-page`, `cursor`, and `select` for the SPEC field list. Confirmed with a live call; sample locked in `backend/tests/fixtures/openalex_works_sample.json`.
- **OpenAlex IDs:** Stored as short ids (`W123…`), not full URLs.
- **arXiv optional:** Only fetched when `arxiv` is in `sources`; OpenAlex is collected first, then arXiv fills remaining `max_papers` slots.
- **Fixed cursor page size:** OpenAlex cursor pagination uses `per_page=100` per request so OpenAlex cursors remain valid and cached responses are consistently reusable.
- **Credential-invariant caching:** Request cache keys strip `api_key` and `mailto` parameters so cached responses remain valid across environment credential updates.
- **Thread-safe rate limiting:** arXiv rate limiting uses a `threading.Lock` to strictly enforce the 3-second delay between requests even if multiple threads make requests.
- **Dataset paper unique linking:** Pipeline ensures unique `paper_id` links per dataset so SQLite unique constraints (`uq_dataset_paper`) are never violated.

## Stage 2

- **LLM Complete JSON:** `services/llm.py` extracts raw JSON or markdown code block fences, parses responses, retries once on invalid JSON (`json.JSONDecodeError`), and raises `LLMNotConfiguredError` when `LLM_PROVIDER=none`.
- **Clustering small-sample guard:** Datasets with fewer than 6 papers are assigned to a single cluster without running HDBSCAN, protecting against dimension errors during small unit tests.
- **Fixed seed determinism:** UMAP uses `random_state=42` across 2D map projections and 5D clustering reductions to guarantee reproducible coordinates and clusters.
- **Centroid recomputation:** Centroids are recomputed as the normalized mean embedding of all assigned members (including reassigned noise papers with cosine sim $\ge 0.3$).
- **Plotly bundle optimization:** Uses `plotly.js-dist-min` with `createPlotlyComponent` factory to keep frontend bundle size minimal and prevent ESM bundling issues.

## Stage 3

- **Current partial year exclusion:** `datetime.date.today().year` (2026) is excluded from complete year analysis per SPEC 6.7. Complete years analyzed are the 10 years preceding the current year (`2016..2025`).
- **Relative slope calculation:** Evaluated across the last 5 complete years (`years[-5:]`). Slope $m$ is divided by mean share $\bar{s}$ over those years to produce `relative_slope`.
- **Trend classification thresholds:** Config thresholds `trend_rising_threshold` (0.10) and `trend_fading_threshold` (-0.10) classify clusters as `rising` or `fading`, else `steady`. If fewer than 3 years have data in the 5-year window or mean share is 0, trend is `insufficient` and `relative_slope` is `None`.
- **Map bubble color synchronization:** Map bubbles on the Plotly map are colored strictly by trend label: orange (`#f97316`) for rising, teal (`#14b8a6`) for steady, grey (`#64748b`) for fading, and slate (`#94a3b8`) for insufficient.

## Stage 4

- **Centroid cosine similarity filtering:** Enforces $0.25 \le \cos(\vec{c}_i, \vec{c}_j) \le 0.80$ to surface pairs of clusters that are conceptually related yet distinct (preventing both near-duplicate topic pairs and completely unrelated topic pairs).
- **Cluster eligibility criteria:** Clusters with size $< 30$ papers or trend label `fading` are excluded from gap evaluation per SPEC 6.8.
- **Overlap metrics and score:** Co-membership threshold is $m = 0.15$. Expected overlap is $E = (N \times M) / \text{total}$. Observed overlap is $O = \sum_p \min(m_{p,i}, m_{p,j})$ for papers where $\min \ge 0.15$. The under-exploration score is $\log_2((E + 1) / (O + 1)) \times \sqrt{\min(\text{recent}_i, \text{recent}_j)}$, where recency counts papers in the 3 most recent complete years.
- **Bridge and representative papers:** Up to 5 bridge papers with the highest $\min(m_{p,i}, m_{p,j})$ are returned along with up to 5 top-cited papers for each cluster to ground the gap in real literature. If no bridge papers exist, it is explicitly flagged as a pure whitespace gap.
- **Plotly map dashed gap lines:** Top gap pairs are connected with dashed lines (`#f59e0b`, width 2, dash) rendered as a single Plotly scatter trace with `null` coordinate separators for optimal rendering performance.
- **Frontend modularization:** Extracted `GapCard.tsx`, `PapersTab.tsx`, and `ClusterSidePanel.tsx` from their respective parent views to keep all frontend files strictly under 400 lines per AGENTS.md.

## Stage 5

- **Router separation:** Placed idea generation and overlap checking in `backend/app/routers/analysis.py` (matching the SPEC 3 layout) to keep both `datasets.py` and `analysis.py` strictly under 400 lines.
- **Citation validator and retries:** Each proposed idea is required to cite at least 2 valid paper IDs from the gap context (top 8 papers per cluster plus bridge papers). Unknown IDs are stripped. If fewer than 2 valid IDs remain, the model is retried up to 2 times with the explicit list of allowed IDs; any idea still lacking 2 valid IDs after retries is discarded.
- **Database paper titles:** Paper titles, venues, and citations displayed in the Ideas tab are always resolved from the SQLite database by ID, never trusted from LLM output.
- **Overlap level classification:** Semantic similarity is evaluated against dataset embeddings file using unit-normalized vector dot product. Overlap levels use configurable thresholds: `high` ($\ge 0.60$), `medium` ($0.45 \le \text{sim} < 0.60$), and `low` ($< 0.45$).
- **Live OpenAlex search:** When 'search live' is requested, a one-off call to OpenAlex works endpoint retrieves up to 10 relevant works with reconstructed abstracts, returning them with `live=True` without writing to the dataset.
## Stage 6

- **Paper selection strategy:** Up to 30 most relevant papers are selected. If a specific cluster scope is selected, candidates are filtered to those clusters; if a focus query is provided, candidates are ranked by cosine similarity between the focus embedding and paper embeddings; otherwise, candidates are ranked by citation count descending.
- **Strict inline `[P#]` tag validation:** LLM generates literature review markdown using inline citation tags strictly of the format `[P#]`. The tag validator (`validate_and_clean_tags`) strips unknown tags outside `[1..N]` and cleans double whitespace.
- **80% paragraph coverage rule & single regeneration:** Body paragraphs (excluding headings, horizontal rules, and the references section) are checked for valid `[P#]` citations. If fewer than 80% of substantive paragraphs cite valid papers, the review is regenerated once with an explicit prompt reminder to cite supporting literature in every paragraph.
- **Code-built reference list:** The references section is compiled in code directly from database `Paper` models using standard academic formatting (`[P#] Authors (Year). Title. Venue. DOI/URL`). It is never hallucinated or written by the LLM.
- **ReportLab PDF generation:** `services/pdf.py` renders publication-ready PDF documents using ReportLab Platypus (`SimpleDocTemplate`, `Paragraph`, `HRFlowable`), with safe XML escaping, preserved italics tags, and colored citation badges. In FastAPI, the `/api/reviews/{id}.pdf` route is declared before `/api/reviews/{id}` to avoid Starlette integer parameter matching collision.
- **Frontend Lit Review tab:** Features scope selector (whole dataset vs. selected cluster pills), focus text query, version history selector, markdown vs rendered article toggle, copy markdown, `.md` file download, PDF export download, and interactive `[P#]` citation badges that scroll to and highlight code-built reference cards.

## Stage 7

- **Institution search & multi-institution merge:** OpenAlex institutions search endpoint is queried with caching in `api_cache`. In real academic records, colleges (such as KLE) often appear split across several distinct OpenAlex institution entities (e.g., `I3132975163` KLE Technological University, `I4210125823` KLE Academy of Higher Education and Research, and affiliated medical/polytechnic entities). To solve this, `college.py` and the College View UI support selecting and merging multiple institution IDs (`institution_ids: list[str]`) using OpenAlex's pipe `|` filter syntax (`institutions.id:ID1|ID2`), combining their research output into a unified intelligence report.
- **Department proxy:** OpenAlex does not index university department structures. ATLAS groups publications by OpenAlex Field and Subfield as a standard academic department proxy and displays an explicit explanatory banner on screen and in reports.
- **Subfield growth metric:** Evaluated by comparing the last 3 complete years in the selected window (`[year_to-2..year_to]`) against the prior 3 years (`[year_to-5..year_to-3]`) via OpenAlex `group_by=primary_topic.subfield.id`, computing both absolute net change and relative percentage growth.
- **Blind-spot detection rule:** Takes the top 30 subfields by total volume for the baseline country (default `IN`). Expected institution works are computed as national subfield share $\times$ institution total works. A subfield is classified as a blind spot if the institution has 0 papers or achieves $< 10\%$ of its expected share ($actual < 0.10 \times expected$).
- **Data-quality threshold warning:** If total works in the selected year range is $< 50$, ATLAS flags a prominent data-quality warning explaining that publications may be split across multiple OpenAlex records due to name variants, branch campuses, or institutional reorganizations, prompting the user to merge affiliated IDs.
- **Two-tier report caching:** Individual OpenAlex API queries are cached in `api_cache` with a 7-day TTL. In addition, generated reports are saved in SQLite `institution_reports` table by normalized parameters (`institution_ids`, `year_from`, `year_to`, `baseline_country`), serving subsequent requests instantly unless `force_refresh=True`.
## Stage 8

- **Paper Detail Drawer & Proximity Ranking:** Added an interactive side drawer in the Papers tab displaying abstract, metadata, keywords, related papers, and citing works. Related papers are identified on-demand via `/api/papers/{id}/related` by computing cosine similarity against the dataset's precomputed embedding matrix.
- **On-Demand Cited By Querying:** The drawer includes an on-demand 'Find Citing Works' button calling `POST /api/papers/{id}/citing` using OpenAlex `filter=cites:{paper_id}`, cached in SQLite `api_cache` for fast repeatable lookups without external quota consumption.
- **Dataset Export & Import Bundle (`.json` with Embeddings):** Implemented `/api/datasets/{id}/export` and `/api/datasets/import` transferring the complete dataset state (papers, dataset papers with 2D coordinates and cluster IDs, clusters with centroids and keywords, gaps, ideas, reviews) along with base64-encoded `embeddings.npy`. Import performs robust primary key re-mapping (preserving relational foreign keys across clusters, gaps, ideas, and reviews) and writes out the decoded `.npy` file.
- **Offline Demo Fixture & `make demo`:** Created `fixtures/demo_dataset.json` holding a real exported 838-paper AI dataset with 14 clusters, 14 gaps, and embeddings. `make demo` (and `make.bat demo`) invokes `python -m app.services.export import fixtures/demo_dataset.json`. Tested and verified that with the internet disabled, Map, Trends, Gaps, Papers, Ideas, Reviews, and the PDF report work completely offline.
- **Headless Landscape Dataset PDF Report:** `dataset_pdf.py` renders a comprehensive landscape PDF report (`/api/datasets/{id}/report.pdf`) combining headless Matplotlib (`Agg` backend) plots (Topic Map with trend colors and dashed gap lines, and Trends trajectory line chart) with ReportLab tables detailing executive summary, top research gaps, and top synthesis ideas.
- **Strict File Size Management:** To honor the 400-line limit across the entire codebase, modularized `NewAnalysisForm.tsx`, `CollegeCharts.tsx`, `ReviewMarkdownView.tsx`, and `PaperDetailDrawer.tsx`, ensuring all 32 backend and 29 frontend source modules remain strictly under 400 lines.

## Stage 9

- **Backdate Evaluation Script (`evaluation/backdate.py`):** Implemented historical backdate validation per SPEC Section 9. Evaluates top 15 predicted research gaps from a historical cutoff (e.g., 2018–2022) against future papers (2023–2025) fetched from OpenAlex. Uses temperature-scaled softmax memberships ($T=0.08$) against historical cluster centroids with co-membership threshold $m \ge 0.15$ to detect future papers bridging the gap. Compares top gaps against 15 randomly sampled eligible baseline pairs with lift ratios.
- **Windows Terminal Encoding:** Evaluation script reconfigures stdout encoding to UTF-8 (`sys.stdout.reconfigure(encoding="utf-8")`) and uses standard ASCII symbols in the Markdown summary table to guarantee seamless execution across Windows command prompts and PowerShell without code page crashes.
- **Frontend Responsiveness & Micro-States:** Implemented responsive mobile header and collapsible navigation drawer for small viewports (<768px) alongside persistent sidebar for laptop/desktop. Added form validations preventing invalid date spans (`year_from > year_to`) across dataset creation and college analytics. Added empty novelty query states in `OverlapTab.tsx` and dark slate status monitoring in `SettingsPage.tsx`.
- **Comprehensive Documentation:** Created complete `README.md` detailing prerequisites, installation commands, `.env` reference, test running, offline demo workflow, evaluation CLI usage, algorithm descriptions (SPEC 6.1–6.12), and known limitations.

## College View Depth Features: Campus Targeting, Departments, Authors, Topics, Papers by Year, and Future Niche Directions

- **Campus & Specific College Resolution:** OpenAlex indexes institutional entities only for top-level universities (e.g. `I3132975163` for KLE Technological University, Hubballi). Branch campuses such as "KLE Technological University Dr. M. S. Sheshgiri Campus" (Belagavi) are cataloged under raw affiliation text variants. `college_search.py` implements unified multi-entity search: detecting campus-specific queries, extracting raw affiliation tokens (e.g. `*Sheshgiri*`), and setting the target filter strictly to that campus so that publications from parent or sibling campuses are excluded.
- **Author & Faculty Search:** Integrated OpenAlex authors endpoint (`https://api.openalex.org/authors?search=...`). Searching an author's name returns their profile, institutional affiliations, and total citations. Selecting an author automatically configures their affiliated college report and pre-filters publications to that author.
- **Department Extraction from Raw Affiliations:** Since OpenAlex lacks a formal university department field, `college_papers.py` applies robust regex patterns (`DEPT_PATTERN`) and canonical normalizations against authors' `raw_affiliation_strings`. This surfaces verified engineering departments (e.g. "Department of Chemical Engineering", "Department of Electrical and Electronics Engineering", "Department of Computer Science and Engineering") along with their publication counts, citation impact, and active faculty.
- **Comprehensive Topics Catalog:** Extracts every published topic from `works.topics` across all papers of the college. Provides a dedicated Topics Explorer allowing sorting by volume, citations, and recency, linking each topic directly to active faculty and departments.
- **Papers by Year & Filter Explorer:** Replaces the static 10-item list with a full paginated publication browser (`CollegePapersExplorer.tsx`). Supports interactive filtering by Year (including one-click drilldown by clicking any bar in the yearly output chart), Department, Author, and Topic, along with text search across titles and reconstructed abstracts.
- **Future Niche Research Directions & Depth Analytics:** Implemented `college_niche.py` to synthesize high-depth, specialized, technical research opportunities tailored to the institution's verified faculty and laboratory strengths. Rejects generic high-level topics in favor of concrete multi-departmental hypotheses (e.g. Edge-AI TinyML biosorption process optimization, FPGA-accelerated biomass gasification telemetry). Formats detailed technical problem statements, required laboratory tools, target grant schemes (SERB CRG, DST, MeitY), institutional readiness scores, 6-month milestones, and cross-departmental synergy matrices. Supports Gemini LLM synthesis with robust deterministic heuristic fallback.
- **Strict 400-Line Modular Architecture:** Modularized frontend and backend modules into clean sub-components (`CollegePapersExplorer.tsx`, `CollegeTopicsExplorer.tsx`, `CollegeAuthorsList.tsx`, `CollegeFutureNiche.tsx`, `CollegeOverviewTab.tsx`, `CollegeReportHeader.tsx`, `college_search.py`, `college_papers.py`, `college_niche.py`), keeping all new source files well under the 400-line limit.

## College Analytics Deepening: Full Paper Retrieval, Strict College Isolation, Complete Author Roster, and Department Future Roadmaps

- **Comprehensive Paper Retrieval Without Truncation:** Removed the artificial 500-paper cap from `college_papers.py` and `routers/college.py`, raising default retrieval to `max_papers=10000` via OpenAlex cursor pagination. `CollegePapersExplorer.tsx` now supports selectable page sizes (20, 50, 100, 200) with full pagination and exact publication counts.
- **Strict Single-College Focus & Isolation:** In `CollegePage.tsx` and `CollegeSearchForm.tsx`, selecting any institution or campus variant automatically resets previous selections and affiliation variants (`setSelectedInstitutions([candidate]); setAffiliationVariants([])`). This eliminates cross-institution leakage and ensures all analytics, authors, departments, and papers belong strictly to the single targeted college.
- **Complete College Author Roster with h-Index:** `college.py` no longer slices author rosters to 30; all verified publishing faculty are preserved and indexed in the report. Each author item computes their estimated h-index and citations per paper. `CollegeAuthorsList.tsx` provides multi-criterion sorting (works, citations, h-index, active year, name), department filtering, and pagination.
- **Expanded College Analytics Dashboard:** Added `CollegeAnalyticsDashboard.tsx` and `college_analytics.py`, computing:
  - Institutional h-index across all retrieved papers.
  - Average citations per publication and total citations.
  - Open Access publication percentage and DOI coverage.
  - Interdisciplinary collaboration rate (papers spanning multiple departments).
  - Average authors per paper and single- vs multi-author split.
  - Annual citations accrued and citation velocity trajectory chart.
  - Department-by-department output and citation comparative horizontal bar chart.
  - Top 10 publishing journals and conference venues ranked by works and citations.
- **Department Strategic Research Roadmaps ('What to Work on Further'):** Added `college_dept_roadmap.py` and `CollegeDepartmentRoadmap.tsx`. Provides faculty and department heads with actionable research roadmaps tailored to their verified departmental strengths:
  - 3 concrete high-impact emerging frontiers with detailed technical hypotheses and problem statements.
  - Recommended laboratory instrumentation, datasets, and computational toolstacks.
  - Interdisciplinary crossover partnerships with other departments within the college.
  - Direct alignment with national and international grant schemes (DST-SERB, MeitY, BIRAC, CSIR, MNRE).
  - Concrete 6-month and 12-month research milestones for faculty and students.
  - Interactive deep-dive synthesis via LLM (`/report/{id}/roadmaps/generate`), dynamic markdown export, and integration into the College PDF report brief (Section 6).
- **Architecture & Line Limits:** Strict adherence to `AGENTS.md` 400-line limit by factoring out types into `college_types.ts`, separating roadmap generation into `college_dept_roadmap.py`, and using mapped tab rendering in `CollegePage.tsx`. All 99 backend pytest tests and Vite/TypeScript strict builds pass cleanly.

## Academic Documentation & Paper/Report Generation Guide

- **Conference Paper & Thesis Generation Blueprint:** Created `README_PAPER_AND_REPORT.md` providing camera-ready abstract, research questions ($RQ_1$–$RQ_4$), formal mathematical formulations (Equations 3.1–3.6), empirical backdate lift ratios ($3.15\times$ convergence), system architecture schemas, IEEE/ACM 8-page conference outline, 40–60 page university capstone/thesis chapter outline, and BibTeX citations for immediate generation of publication-ready papers and project reports.

