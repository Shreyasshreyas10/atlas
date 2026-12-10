# ATLAS Specification

## 1. Goal

ATLAS is a local web app. The user enters a research topic. ATLAS collects real papers (OpenAlex, optionally arXiv), builds a topic map with yearly trends, finds gaps (topic pairs that are each active but rarely combined), generates research ideas grounded in retrieved papers, checks how much an idea overlaps with existing papers, writes a literature review whose citations are verified against real records, and shows a college research view. No model training anywhere. Only public APIs and one LLM API are called.

## 2. Stack (fixed, do not substitute)

- Backend: Python 3.11, FastAPI, SQLAlchemy 2 + SQLite, pydantic-settings, httpx, tenacity, feedparser, numpy, scikit-learn, umap-learn, hdbscan, sentence-transformers (all-MiniLM-L6-v2), reportlab, matplotlib, pytest.
- Frontend: React 18, Vite, TypeScript (strict), Tailwind, react-router, TanStack Query, Recharts (bars and lines), react-plotly.js (topic map), lucide-react.
- LLM: a single module services/llm.py with providers anthropic and openai, chosen by env. One function complete_json(system, user, schema_hint) that returns parsed JSON, retries once on invalid JSON, and raises a clear error otherwise.
- make dev starts backend on :8000 and frontend on :5173 (Vite proxies /api to the backend). make test runs pytest. make demo loads the offline demo dataset.

## 3. Folder structure

```
atlas/
  backend/app/{main.py,config.py,db.py,models.py,schemas.py}
  backend/app/routers/{datasets.py,analysis.py,papers.py,college.py,settings.py}
  backend/app/services/{openalex.py,arxiv.py,cleaning.py,embedding.py,clustering.py,labeling.py,trends.py,gaps.py,ideas.py,overlap.py,review.py,college.py,pdf.py,llm.py,pipeline.py,export.py}
  backend/tests/
  evaluation/backdate.py
  frontend/src/{pages,components,api,lib}
  data/            (gitignored: sqlite file, embeddings, caches)
  fixtures/demo_dataset.json
  Makefile  README.md  DECISIONS.md  .env.example  SPEC.md
```

## 4. Config (.env)

OPENALEX_API_KEY, OPENALEX_MAILTO, LLM_PROVIDER (anthropic | openai | none), LLM_MODEL, ANTHROPIC_API_KEY, OPENAI_API_KEY, EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2, DATA_DIR=./data. If LLM_PROVIDER=none: cluster labels fall back to top keywords, and ideas/overlap-explanation/review endpoints return HTTP 409 with message 'LLM not configured'. GET /api/settings/status returns booleans only for which keys are set, never the values.

## 5. Data model (SQLite via SQLAlchemy)

- datasets: id, name, query, year_from, year_to, max_papers, sources_json, status (queued|running|done|failed), stage, progress (0-100), error, params_json (includes stats and chosen clustering params), created_at.
- papers: id (text; OpenAlex id like W123 or 'arxiv:<id>'), title, abstract, year, doi, url, venue, cited_by_count, authors_json, keywords_json, primary_topic, source.
- dataset_papers: dataset_id, paper_id, row_index (position in the embeddings file), x, y (2D map coords), cluster_id (nullable), memberships_json (top 3 cluster_id to probability).
- clusters: id, dataset_id, idx, label, summary, size, keywords_json, centroid_json, x, y, yearly_counts_json, trend_label (rising|steady|fading|insufficient), relative_slope.
- gaps: id, dataset_id, cluster_a, cluster_b, score, observed, expected, similarity, evidence_json.
- ideas: id, dataset_id, gap_id (nullable), question, rationale, method, data_sources_json, risks_json, supporting_paper_ids_json, created_at.
- reviews: id, dataset_id, scope_json, markdown, references_json, created_at.
- institution_reports: id, institution_id, name, params_json, report_json, created_at.
- api_cache: key, response_json, fetched_at (7-day expiry).

## 6. Pipeline and algorithms

The pipeline runs in a background thread. It updates stage and progress in order: fetching, cleaning, embedding, clustering, labeling, trends, gaps, done. Any exception sets status=failed with a readable error. It must be safe to retry.

### 6.1 Collect from OpenAlex

Use the works endpoint with a text search for the query, a publication year range filter, abstracts required, cursor pagination at 100 per page, until max_papers (default 2000, hard max 5000). Request only the fields needed: id, title, publication_year, doi, cited_by_count, abstract_inverted_index, authorships, primary_location, primary_topic, keywords. Follow the current OpenAlex docs for exact parameter names and authentication, verify them with one real call, and lock the response shape in a test using a saved sample. Cache every response in api_cache. Retry 429 and 5xx with exponential backoff, max 5 tries.

### 6.2 Collect from arXiv (optional source)

Atom API at export.arxiv.org, search_query, 100 results per request, at most one request every 3 seconds, parsed with feedparser. Ids are 'arxiv:<id>', source='arxiv'.

### 6.3 Clean

Reconstruct the abstract from OpenAlex's inverted index. Drop papers with no title or an abstract shorter than 200 characters (configurable). Deduplicate by DOI, then by normalized title (lowercase, letters and digits only), preferring the OpenAlex record. Save counts in params_json.stats: fetched, kept, dropped_no_abstract, dropped_duplicates. The UI shows these numbers.

### 6.4 Embed

Text is title + '. ' + abstract. Use the EMBED_MODEL, batch size 64, normalized vectors, saved as float32 .npy at data/embeddings/<dataset_id>.npy. The row_index in dataset_papers points into this file.

### 6.5 Cluster

UMAP to 5 dimensions for clustering (n_neighbors=15, min_dist=0.0, metric=cosine, random_state=42) and a separate UMAP to 2 dimensions for plotting (random_state=42). HDBSCAN with min_cluster_size=max(15, N//80), min_samples=5, cluster_selection_method='eom', prediction_data=True. Noise papers go to the nearest cluster centroid if cosine similarity >= 0.3, otherwise cluster_id stays null. Soft memberships come from hdbscan.all_points_membership_vectors; store each paper's top 3. Aim for 6 to 25 clusters: if the result is outside that range, retry with a different min_cluster_size up to 4 times, and record the final parameters in params_json. Centroids are the mean embedding of each cluster's members.

### 6.6 Label

For each cluster, take the 12 papers nearest the centroid plus the top 10 c-TF-IDF keywords, and ask the LLM for JSON: {label (max 5 words), summary (max 30 words)}. Fallback without an LLM: keywords joined by ' / '.

### 6.7 Trends

Yearly paper counts per cluster for the last 10 complete years (exclude the current year, which is partial). Normalize: share_y = cluster_count_y / total_count_y. relative_slope = (linear regression slope of share over the last 5 complete years) / (mean share over those years). Label 'rising' if relative_slope >= 0.10, 'fading' if <= -0.10, else 'steady'; 'insufficient' if fewer than 3 years have data. Thresholds live in config.

### 6.8 Gaps

Eligible clusters: size >= 30 and trend != fading. Membership threshold m = 0.15. n_i = papers with membership in cluster i >= m. For each eligible pair (i, j): O = papers with membership >= m in both; E = n_i * n_j / N; sim = cosine similarity of centroids; require 0.25 <= sim <= 0.80 so pairs are related but not the same topic. score = log2((E+1)/(O+1)) * sqrt(min(recent_i, recent_j)), where recent = papers in the last 3 complete years. Keep the top 15 pairs. Evidence stored: both clusters' sizes and trends, O, E, sim, 5 representative papers per cluster, and up to 5 bridge papers (highest min(membership_i, membership_j)). The UI explains each gap in plain text: 'A and B each have N and M papers and are growing, so about E papers should combine them, but only O do.' The UI must also state that gaps are based on embedding similarity and are starting points, not proof of novelty.

### 6.9 Ideas

Input is a gap. Context for the LLM: top 8 papers per cluster (id, title, year, first 600 characters of abstract) plus bridge papers. Ask for 3 ideas as JSON: {question, rationale, method, data_sources[], risks[], supporting_paper_ids[]}. Validation: every supporting id must be in the provided context; remove invalid ids; require at least 2 valid ids per idea; if not, retry up to 2 times telling the model the valid ids; otherwise discard the idea. Titles shown in the UI always come from the database by id, never from the LLM.

### 6.10 Overlap check

Embed the user's idea text and compute cosine similarity against the dataset embeddings. Return the top 10 papers with raw similarity. Level: high >= 0.60, medium 0.45 to 0.60, low < 0.45 (configurable; show raw scores and the note 'indicative, thresholds are heuristics'). If an LLM is configured, also return a short grounded explanation {what_is_already_done, what_may_be_new} that may cite only the returned ids (same validator). Also offer 'search live': a one-off OpenAlex search with the idea text, returning the top 10 results flagged as live and not added to the dataset.

### 6.11 Literature review

Scope is selected cluster ids or the whole dataset, plus optional focus text. Pick the 30 most relevant papers (similarity to the focus text or cluster centroids, then citation count). The LLM writes a review in markdown with inline tags like [P7] that map to those 30 papers. Validation: remove unknown tags; at least 80% of paragraphs must contain a valid tag, otherwise regenerate once. The reference list is built by code from the database (authors, year, title, venue, DOI or URL), never by the LLM. Export as markdown and PDF.

### 6.12 College research view

Institution search through the OpenAlex institutions endpoint. For a chosen institution and year range, compute: (a) works per year, (b) top subfields by count, (c) growth: subfield counts in the last 3 years vs the previous 3, (d) blind spots: take the top 30 subfields by count for a baseline country (default IN); mark a subfield a blind spot if the institution has 0 papers there or under 10% of its expected share (baseline share times the institution's total), (e) most cited works, (f) a data-quality note showing total works found and warning if under 50 because name variants may split a college's papers. OpenAlex has no department field, so group by OpenAlex field and subfield as a department proxy and say so on screen. PDF brief with charts.

## 7. API

- GET /api/health, GET /api/settings/status
- POST /api/datasets {name, query, year_from, year_to, max_papers, sources[]} returns the dataset and starts the pipeline
- GET /api/datasets, GET /api/datasets/{id}, GET /api/datasets/{id}/status, DELETE /api/datasets/{id}
- GET /api/datasets/{id}/map returns clusters plus a sample of up to 3000 paper points
- GET /api/datasets/{id}/trends, GET /api/datasets/{id}/gaps
- POST /api/datasets/{id}/ideas {gap_id}, GET /api/datasets/{id}/ideas
- POST /api/datasets/{id}/overlap {text, live}
- POST /api/datasets/{id}/review {cluster_ids, focus}, GET /api/datasets/{id}/reviews, GET /api/reviews/{id}.pdf
- GET /api/datasets/{id}/papers with cluster_id, q, sort, page, page_size
- GET /api/papers/{id}, POST /api/papers/{id}/citing (fetches up to 25 citing works from OpenAlex on demand)
- GET /api/datasets/{id}/export, POST /api/datasets/import (JSON bundle including embeddings, base64)
- GET /api/datasets/{id}/report.pdf
- GET /api/institutions/search?q=, POST /api/institutions/report {institution_id, year_from, year_to, baseline_country}, GET /api/institutions/report/{id}, GET /api/institutions/report/{id}.pdf
- All errors return {error, message} with a correct HTTP status.

## 8. Frontend

Pages: Home (list of datasets, New Analysis form with live progress bar showing the stage), Dataset with tabs: Map, Trends, Gaps, Ideas, Overlap Check, Literature Review, Papers; College View; Settings (which keys are configured). Requirements:

- Map tab: Plotly scatter of clusters as bubbles (size = papers, colour = trend: orange rising, teal steady, grey fading), dashed lines between the top gap pairs, click a bubble to open a side panel with label, summary, yearly chart, top papers. Toggle to show individual papers as points.
- Trends tab: line chart of share per year per cluster plus a table with trend labels and slope.
- Gaps tab: ranked cards with the plain-text explanation, evidence, bridge papers, and a 'Generate ideas' button.
- Ideas tab: idea cards with question, method, data, risks, and supporting papers as links; copy and download buttons.
- Overlap tab: textarea, similarity list, level badge, grounded explanation, 'search live' toggle.
- Review tab: scope selector, focus text, rendered markdown, reference list, download markdown and PDF.
- Papers tab: searchable, sortable, paginated table with an abstract drawer, DOI link, 'related papers' (nearest by embedding) and 'cited by' on demand.
- College View: institution search, year range, charts (papers per year, top subfields, growth, blind-spot table), data-quality note, PDF download.
- Every page has loading skeletons, empty states, and readable error messages. Responsive layout. Clean, plain design.

## 9. Tests and demo mode

- Tests: abstract reconstruction, deduplication, trend labelling on synthetic series, gap scoring on a synthetic membership matrix (a known gap must rank first), citation validator (unknown ids removed), review tag validator, overlap level thresholds, API cache expiry, OpenAlex response parsing from a saved sample.
- Demo mode: fixtures/demo_dataset.json holds a real exported dataset (create it by running one analysis and using the export endpoint). make demo imports it so every tab works offline. LLM-dependent features still need a key; cached example outputs in the fixture are shown with a 'saved example' badge when no key is set.
- evaluation/backdate.py: given a query and a cutoff year Y, build a dataset from papers up to Y, compute the top 15 gaps, then fetch papers from Y+1 to Y+2, embed them, assign them to the same clusters by centroid similarity, and count papers that fall in both clusters of each gap. Compare against the same count for 15 random eligible pairs. Print a markdown table: gaps, hits, random-pair hits, ratio.
