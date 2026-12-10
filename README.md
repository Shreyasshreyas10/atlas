# ATLAS: AI Research Navigator

ATLAS is an interactive, local research intelligence platform. Given a scholarly domain or topic, ATLAS ingests real scientific publications from OpenAlex (and optionally arXiv), projects a semantic topic map with historical trend trajectories, pinpoints high-potential research gaps (subfields active but rarely combined), synthesizes grounded research ideas, validates idea overlap against existing literature, writes citation-verified literature reviews, and provides a multi-institution college intelligence view.

Zero model training. Zero fake or hallucinated literature. Powered by public APIs, local sentence embeddings, and pluggable LLM APIs.

> **Research Paper & Project Report Master Guide**: See [README_PAPER_AND_REPORT.md](README_PAPER_AND_REPORT.md) for the complete camera-ready conference paper abstract, mathematical formulations, backdate empirical lift tables, IEEE/ACM 8-page outline, and 40–60 page academic thesis structure.
>
> **Direct Paper Generation with Claude**: See [CLAUDE_PAPER_PROMPT.md](CLAUDE_PAPER_PROMPT.md) for the turnkey prompt, pseudocode algorithms, hyperparameter table, and case study ready to give directly to Claude.

---

## Table of Contents
- [Setup & Prerequisites](#setup--prerequisites)
- [Environment Variables (.env)](#environment-variables-env)
- [Running ATLAS](#running-atlas)
- [Running the Test Suite](#running-the-test-suite)
- [Offline Demo Mode](#offline-demo-mode)
- [Running the Backdate Evaluation](#running-the-backdate-evaluation)
- [Core Algorithms & Pipeline (Section 6)](#core-algorithms--pipeline-section-6)
- [Known Limitations](#known-limitations)

---

## Setup & Prerequisites

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** & **npm**
- GNU Make (Optional; `make.bat` provided for Windows)

### 1. Clone & Configure Environment
```bash
git clone https://github.com/atlas/atlas.git
cd atlas

# Copy environment template
cp .env.example .env
```

### 2. Backend Setup
```bash
# Create and activate virtual environment
python -m venv .venv

# On Windows:
.venv\Scripts\activate

# On macOS/Linux:
source .venv/bin/activate

# Install backend dependencies
pip install -r backend/requirements.txt
```

### 3. Frontend Setup
```bash
cd frontend
npm install
cd ..
```

---

## Environment Variables (.env)

Configuration is managed via Pydantic Settings in `backend/app/config.py`:

| Variable | Default | Description |
|:---|:---|:---|
| `OPENALEX_API_KEY` | *(empty)* | Optional API key for higher OpenAlex rate limits (10 req/s). |
| `OPENALEX_MAILTO` | *(empty)* | Email address included in User-Agent for OpenAlex polite pool. |
| `LLM_PROVIDER` | `none` | LLM service provider: `anthropic`, `openai`, or `none`. |
| `LLM_MODEL` | `gpt-4o-mini` | Model identifier string passed to the LLM provider. |
| `ANTHROPIC_API_KEY`| *(empty)* | API key required when `LLM_PROVIDER=anthropic`. |
| `OPENAI_API_KEY` | *(empty)* | API key required when `LLM_PROVIDER=openai`. |
| `EMBED_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Local HuggingFace sentence transformer embedding vectorizer. |
| `DATA_DIR` | `./data` | Directory storing SQLite database (`atlas.db`), embeddings, and cache. |
| `MIN_ABSTRACT_CHARS`| `200` | Minimum abstract character length required during cleaning. |

> **Note**: If `LLM_PROVIDER=none`, ATLAS works 100% offline. Cluster labels fall back to c-TF-IDF keywords, and idea/review synthesis endpoints return informative HTTP 409 notices.

---

## Running ATLAS

### Using Make
```bash
# Starts backend (:8000) and frontend (:5173) concurrently:
make dev

# On Windows without GNU Make:
make.bat dev
```

### Running Manually (Two Terminals)

**Terminal 1 (Backend):**
```bash
# Windows
.\.venv\Scripts\uvicorn app.main:app --app-dir backend --reload --port 8000

# macOS / Linux
source .venv/bin/activate
uvicorn app.main:app --app-dir backend --reload --port 8000
```

**Terminal 2 (Frontend):**
```bash
cd frontend
npm run dev
```

- **Web UI**: [http://localhost:5173](http://localhost:5173)
- **FastAPI OpenAPI Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Settings & Keys Status**: [http://localhost:5173/settings](http://localhost:5173/settings)

---

## Running the Test Suite

ATLAS enforces unit and integration test coverage across all pipeline logic and API endpoints:

```bash
# Run pytest on all backend tests
pytest backend/tests

# Run frontend strict type check and build validation
cd frontend && npm run build

# Run frontend linting
cd frontend && npm run lint
```

---

## Offline Demo Mode

ATLAS includes a complete offline research landscape fixture in `fixtures/demo_dataset.json` (838 papers on Artificial Intelligence, 14 clusters, 14 gaps, base64 embeddings).

To import the demo dataset with zero internet connection:
```bash
make demo

# On Windows:
make.bat demo
```
Once imported, navigate to the web UI at `http://localhost:5173` to explore the Topic Map, Trends, Research Gaps, Paper Detail Drawer with embedding-nearest neighbors, and download the Landscape PDF Report.

---

## Running the Backdate Evaluation

`evaluation/backdate.py` evaluates ATLAS's gap-prediction algorithm using historical time slices:
1. Builds a dataset up to cutoff year $Y$.
2. Computes the top 15 predicted research gaps (under-explored topic combinations).
3. Samples 15 random eligible baseline cluster pairs.
4. Fetches papers published in the subsequent window $[Y+1, Y+2]$.
5. Embeds future papers and calculates cross-topic convergence hits.
6. Prints a Markdown comparative lift table.

```bash
python evaluation/backdate.py --query "federated learning" --cutoff 2022
```

Optional CLI parameters:
- `--max-papers 500`: Max historical papers to train on.
- `--max-future-papers 250`: Max future papers to evaluate.
- `--threshold 0.15`: Soft co-membership threshold for cluster assignment.
- `--seed 42`: Random seed for baseline sampling.

---

## Core Algorithms & Pipeline (Section 6)

### 6.1 OpenAlex Ingestion
Fetches works from the OpenAlex REST API with cursor-based pagination (`per-page=100`), filtered by topic query, year range, and mandatory abstracts. Responses are persisted in `api_cache` with a 7-day TTL and exponential backoff retry.

### 6.2 arXiv Collection
Queries the arXiv Atom API at `export.arxiv.org`. Requests are guarded by a thread-safe rate limiter ensuring at least 3 seconds between successive API calls.

### 6.3 Cleaning & Deduplication
Reconstructs abstract text from OpenAlex's inverted index representation. Drops papers with missing titles or abstracts $< 200$ characters. Deduplicates across records first by normalized DOI, then by alphanumeric lowercased title, preferring OpenAlex metadata.

### 6.4 Vector Embedding
Generates dense 384-dimensional semantic embeddings using `sentence-transformers/all-MiniLM-L6-v2` over `title + ". " + abstract`. Vectors are $L_2$-normalized and stored as float32 matrices in `data/embeddings/<dataset_id>.npy`.

### 6.5 Clustering & 2D Projection
Reduces embeddings to 5 dimensions via UMAP (`n_neighbors=15, min_dist=0.0, metric=cosine, random_state=42`) for HDBSCAN clustering (`min_cluster_size=max(15, N//80), min_samples=5, prediction_data=True`). Outlier points are reassigned to their closest cluster centroid if cosine similarity $\ge 0.30$. Computes soft membership probability vectors. If cluster count is outside $[6, 25]$, retries with adaptive `min_cluster_size` up to 4 times. A separate 2D UMAP projection generates interactive map coordinates.

### 6.6 Cluster Labeling
Extracts the 12 papers closest to each cluster centroid and the top 10 c-TF-IDF keywords. Requests a 5-word title and 30-word summary from the LLM. If `LLM_PROVIDER=none`, falls back to c-TF-IDF keywords joined by `/`.

### 6.7 Trends Analysis
Excludes the current partial year and evaluates cluster paper volume over the 10 preceding complete years. Computes relative slope $m / \bar{s}$ across the last 5 complete years. Labels clusters as `rising` ($\ge 0.10$), `fading` ($\le -0.10$), or `steady`.

### 6.8 Research Gap Discovery
Filters for eligible clusters ($\ge 30$ papers, trend $\ne$ `fading`). Enforces centroid cosine similarity $0.25 \le \cos(\vec{c}_i, \vec{c}_j) \le 0.80$. Calculates expected overlap $E = (n_i \cdot n_j) / N$ and observed co-membership $O = \sum_p \min(m_{p,i}, m_{p,j})$ for $m \ge 0.15$. Scores gaps by:
$$\text{Score} = \log_2\left(\frac{E + 1}{O + 1}\right) \times \sqrt{\min(\text{recent}_i, \text{recent}_j)}$$
Extracts bridge papers (highest joint co-membership) and representative papers.

### 6.9 Research Idea Generation
Supplies the LLM with top papers and bridge papers for a selected gap. Generates 3 structured research proposals (`question`, `rationale`, `method`, `data_sources`, `risks`, `supporting_paper_ids`). Enforces a strict validator requiring $\ge 2$ valid paper IDs from the context; retries up to 2 times before discarding invalid ideas. Paper details in the UI are always loaded from the database by ID, never from LLM text.

### 6.10 Overlap Checking
Vectorizes user-submitted hypothesis text and computes cosine similarity against all dataset embeddings. Categorizes novelty risk into `high` ($\ge 0.60$), `medium` ($0.45-0.60$), and `low` ($< 0.45$). Provides grounded explanations of prior art and optional live OpenAlex searching.

### 6.11 Literature Review Synthesis
Selects up to 30 most relevant papers based on focus queries or cluster scopes. Prompts the LLM to write an evidence-grounded review using inline `[P#]` citation tags. Enforces a rule requiring $\ge 80\%$ of body paragraphs to contain valid citation tags, regenerating once if unsatisfied. The reference list is compiled deterministically in code from database records. Exports to Markdown and ReportLab PDF.

### 6.12 College Research Intelligence View
Provides two search modes:
1. **Registered Institution**: Queries OpenAlex `/institutions` entities, filtering works by canonical institution ID. Supports multi-institution selection and merging (via pipe `|` syntax).
2. **By Affiliation Text**: Queries works via `raw_affiliation_strings.search` (using `.search.exact` for wildcard phrases such as `KLE Tech*`). Supports multiple name variants and wildcards, with an optional country filter (default `IN`).
Includes automatic fallback offering affiliation search when registered search yields 0 candidates or $< 50$ works. Merges multiple institution IDs and affiliation variants using inclusion-exclusion deduplication and work ID normalization. Uses OpenAlex fields and subfields as academic department proxies, evaluates 3-year publication growth, detects national blind spots ($actual < 0.10 \times expected$), displays coverage notes with indexing warnings, and previews the 20 most frequent matching raw affiliation strings.


---

## Known Limitations

1. **OpenAlex Abstract Coverage**: OpenAlex indexes abstracts via inverted indices. Papers published behind paywalls without open abstracts are dropped during the cleaning stage.
2. **Department Proxy Heuristic**: OpenAlex lacks internal university department hierarchy metadata. ATLAS uses OpenAlex Subfield categories as a standard department proxy.
3. **Semantic Similarity Heuristics**: Embedding cosine similarity identifies conceptual overlap in vocabulary and semantic framing; it should be treated as an indicative guide rather than formal proof of novelty.
4. **LLM Non-Determinism**: Idea generation and literature review phrasing can vary between API calls; however, paper metadata and citations are strictly validated against verified database records.
