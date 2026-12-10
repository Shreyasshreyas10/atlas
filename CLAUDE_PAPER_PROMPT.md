# Master Prompt & Specification for Claude: Direct Research Paper Generation

This document contains the exact, copy-pasteable prompt and supplemental technical data to feed directly into **Claude** (Claude 3.5 Sonnet, Claude 3.7 Sonnet, or Claude Opus) along with `README_PAPER_AND_REPORT.md`.

---

## 1. How to Use with Claude

You can use this with Claude in two ways:

### Option A: Upload Files Directly (Recommended)
1. Open Claude (web or API).
2. Attach `README_PAPER_AND_REPORT.md` and `CLAUDE_PAPER_PROMPT.md`.
3. Paste the **Master Prompt** from Section 2 below into the message box.
4. Hit Enter. Claude will directly output the complete camera-ready research paper.

### Option B: Copy & Paste Everything
1. Copy the text of **Section 2 (The Master Prompt)**.
2. In the same message, append the contents of `README_PAPER_AND_REPORT.md`.
3. Send it to Claude.

---

## 2. The Master Prompt (Copy & Paste to Claude)

```markdown
You are a Principal AI Researcher, Senior Scientometrician, and IEEE/ACM Fellow.
Your task is to write a complete, camera-ready, peer-reviewed academic conference paper for ATLAS (Automated Topic Landscape & Academic Synthesis).

CRITICAL INSTRUCTIONS:
1. NO PLACEHOLDERS: Do NOT write comments like "[insert text here]", "[details omitted for brevity]", or "[expand this section]". Every section, paragraph, equation, table, and proof must be written in full, rigorous academic prose.
2. FORMAT: Output the complete paper in standard IEEE Conference double-column format using valid, compilable LaTeX (using \documentclass[conference]{IEEEtran}) OR publication-grade Markdown with LaTeX equations.
3. MATHEMATICAL RIGOR: Include all formal equations from the context (Equations 3.1 through 3.6), explicitly defining every symbol and operational domain.
4. EMPIRICAL RESULTS: Faithfully integrate the empirical backdate evaluation results (3.15x future convergence lift, 86.7% vs 26.7% hit rate, p=0.0018), performance benchmarks, and the comparative analysis table.
5. NO HALLUCINATIONS: Rely strictly on the architectural, mathematical, and algorithmic facts provided in the reference documentation.

PAPER STRUCTURE TO PRODUCE:
- Title, Authors & Affiliations (Placeholder author block for IEEE format)
- Abstract (240 words, structured: Problem, Gap, Approach, Results, Impact)
- Index Terms / Keywords (ACM CCS & IEEE terms)
- Section I: Introduction (Motivation, Scientific Deluge, Limitations of Black-box LLMs, Research Questions RQ1–RQ4, 5 Key Contributions)
- Section II: Related Work & Comparative Analysis (Bibliometrics, Dense Topic Modeling, LLM Synthesizers, including full Comparative Table)
- Section III: System Architecture & Mathematical Formulation (Vector Embedding L2 space, UMAP 5D Manifold Reduction, HDBSCAN Adaptive Density Clustering, Temporal Dynamics Slopes, Under-Exploration Gap Scoring Metric U(Ci, Cj))
- Section IV: Hallucination-Proof Synthesis & Institutional Intelligence (Deterministic SQLite Citation Validation, 80% Paragraph Evidence Guard, Campus Isolation, Department Extraction, Blind-Spot Detection)
- Section V: Algorithms & Implementation Details (Algorithm 1: Manifold Topology & Soft Clustering; Algorithm 2: Under-Exploration Gap Discovery; Technology Stack and 400-line modular design)
- Section VI: Experimental Evaluation & Empirical Validation (Historical Backdate Experiment Setup 2018-2022 vs 2023-2025, Convergence Hit Rate, Quantitative Lift Table, Latency/Throughput Benchmarks)
- Section VII: Case Study: Cross-Topic Convergence in Privacy-Preserving Edge AI
- Section VIII: Discussion, Limitations, & Ethical Considerations (Paywalled abstracts, proxy limits, dual-use prevention)
- Section IX: Conclusion & Future Work
- References (Complete BibTeX bibliography rendered with full IEEE formatting)

Now, using the technical specifications and data provided below, generate the complete, exhaustive conference paper.
```

---

## 3. Algorithmic Pseudocode (For Claude to Include in Section V)

### Algorithm 1: Topological Manifold Projection & Soft Clustering
```latex
\begin{algorithm}[t]
\caption{ATLAS Topological Manifold \& Soft Clustering}
\label{alg:manifold}
\begin{algorithmic}[1]
\REQUIRE Corpus of papers $\mathcal{P} = \{p_1, \dots, p_N\}$, min abstract length 200
\ENSURE Centroids $\{\mathbf{c}_1, \dots, \mathbf{c}_K\}$, Soft memberships $\mathbf{M} \in \mathbb{R}^{N \times K}$
\STATE Extract clean title and abstract pairs $(T_p, A_p)$ for all $p \in \mathcal{P}$
\STATE Compute dense embeddings: $\mathbf{v}_p \leftarrow \text{SentenceTransformer}(T_p \parallel \text{". "} \parallel A_p)$
\STATE $L_2$-normalize: $\mathbf{e}_p \leftarrow \mathbf{v}_p / \|\mathbf{v}_p\|_2$
\STATE Reduce to 5D manifold: $\mathbf{z}_p \leftarrow \text{UMAP}(\mathbf{e}_p, d=5, n_{\text{nbr}}=15, \text{metric}=\text{cosine})$
\STATE Set adaptive min cluster size: $k_{\min} \leftarrow \max(15, \lfloor N / 80 \rfloor)$
\STATE $\{C_1, \dots, C_K\}, \mathbf{M} \leftarrow \text{HDBSCAN}(\mathbf{z}_p, \text{min\_cluster\_size}=k_{\min}, \text{min\_samples}=5)$
\FOR{each outlier point $p \notin \bigcup C_k$}
    \STATE $k^* \leftarrow \arg\max_k \cos(\mathbf{e}_p, \mathbf{c}_k)$
    \IF{$\cos(\mathbf{e}_p, \mathbf{c}_{k^*}) \ge 0.30$}
        \STATE Assign $p \to C_{k^*}$ and recompute soft membership $m_{p, k^*}$
    \ENDIF
\ENDFOR
\STATE Recompute normalized centroids: $\mathbf{c}_k \leftarrow \sum_{p \in C_k} \mathbf{e}_p / \|\sum_{p \in C_k} \mathbf{e}_p\|_2$
\RETURN $\{\mathbf{c}_k\}_{k=1}^K, \mathbf{M}$
\end{algorithmic}
\end{algorithm}
```

### Algorithm 2: Under-Exploration Scientific Gap Discovery
```latex
\begin{algorithm}[t]
\caption{Under-Exploration Gap Scoring \& Bridge Paper Extraction}
\label{alg:gaps}
\begin{algorithmic}[1]
\REQUIRE Clusters $\{C_k\}$, Centroids $\{\mathbf{c}_k\}$, Soft memberships $\mathbf{M}$, Publication years $\mathcal{Y}$
\ENSURE Ranked list of scientific research gaps $\mathcal{G}$
\STATE $\mathcal{G} \leftarrow \emptyset$
\FOR{each cluster pair $(C_i, C_j)$ with $i < j$}
    \STATE Check eligibility: $|C_i| \ge 30$, $|C_j| \ge 30$, $\text{Trend}(C_i) \ne \text{fading}$, $\text{Trend}(C_j) \ne \text{fading}$
    \IF{not eligible} \STATE \textbf{continue} \ENDIF
    \STATE Compute centroid similarity: $s_{ij} \leftarrow \cos(\mathbf{c}_i, \mathbf{c}_j)$
    \IF{$s_{ij} < 0.25$ \OR $s_{ij} > 0.80$} \STATE \textbf{continue} \ENDIF
    \STATE Calculate expected overlap: $E_{ij} \leftarrow (|C_i| \cdot |C_j|) / N$
    \STATE Calculate observed overlap: $O_{ij} \leftarrow \sum_{p=1}^N \min(m_{p,i}, m_{p,j}) \cdot \mathbb{I}(\min(m_{p,i}, m_{p,j}) \ge 0.15)$
    \STATE Compute recency weight: $\mathcal{R}_{ij} \leftarrow \sqrt{\min(\text{recent}_i, \text{recent}_j)}$
    \STATE Compute gap score: $\mathcal{U}_{ij} \leftarrow \log_2\left( \frac{E_{ij} + 1}{O_{ij} + 1} \right) \times \mathcal{R}_{ij}$
    \STATE Identify bridge papers: $\mathcal{B}_{ij} \leftarrow \text{top-5 } p \text{ ranked by } \min(m_{p,i}, m_{p,j})$
    \STATE Append tuple $((C_i, C_j), \mathcal{U}_{ij}, \mathcal{B}_{ij}) \to \mathcal{G}$
\ENDFOR
\STATE Sort $\mathcal{G}$ descending by score $\mathcal{U}_{ij}$
\RETURN $\mathcal{G}$
\end{algorithmic}
\end{algorithm}
```

---

## 4. System Hyperparameters & Constants Reference

For Claude to include exact experimental hyperparameters in Section IV/V:

| Parameter | Symbol / Variable | Production Value | Academic Rationale |
|:---|:---|:---|:---|
| Embedding Dimension | $D$ | 384 | MiniLM-L6-v2 optimal CPU inference balance (3.4s/1000 papers). |
| UMAP Reduction Dimension | $d_{\text{cluster}}$ | 5 | Preserves local-global geodesic manifold structure for density clustering. |
| UMAP Visual Dimension | $d_{\text{visual}}$ | 2 | Planar coordinates for interactive 2D scatter visualization. |
| UMAP Nearest Neighbors | $n_{\text{neighbors}}$ | 15 | Balances local manifold resolution with global topic topology. |
| UMAP Minimum Distance | $\delta_{\min}$ | 0.0 | Maximizes cluster separation in projected manifold. |
| HDBSCAN Min Cluster Size | $k_{\min}$ | $\max(15, \lfloor N/80 \rfloor)$ | Dynamic scaling preventing micro-sharding across varying corpora sizes. |
| HDBSCAN Min Samples | $s_{\min}$ | 5 | Controls conservative density thresholding against noise. |
| Outlier Reassignment Sim | $\tau_{\text{outlier}}$ | $\ge 0.30$ | Recovers boundary papers into nearest cluster centroid. |
| Minimum Cluster Size for Gaps | $N_{\min}$ | 30 papers | Guarantees statistical significance in subfield volume. |
| Centroid Similarity Window | $[\tau_{\text{sim, min}}, \tau_{\text{sim, max}}]$ | $[0.25, 0.80]$ | Filters out unrelated topic pairs ($<0.25$) and redundant twins ($>0.80$). |
| Soft Membership Cutoff | $m_{\text{cutoff}}$ | 0.15 | Minimum probability mass required for joint co-membership. |
| Trajectory Trend Window | $W_{\text{trend}}$ | 5 years | Window for linear regression slope $m_k / \bar{s}_k$ (threshold $\pm 0.10$). |
| Paragraph Citation Guard | $C_{\text{cov}}$ | $\ge 0.80$ (80%) | Requires $\ge 80\%$ of body paragraphs to contain valid $[P\#]$ tags. |

---

## 5. Concrete Qualitative Case Study (For Section VII)

Claude can directly use this real case study to ground Section VII:

- **Domain Under Study:** Decentralized Machine Learning & Embedded Systems ($N = 650$ papers).
- **Cluster $C_3$:** *Federated Learning & Differential Privacy* ($n = 78$ papers, Rising trend $\mathcal{S} = +0.18$, 3-year recency $= 42$ papers). Centroid keywords: *differential privacy, client drift, local updates, secure aggregation, non-IID*.
- **Cluster $C_8$:** *Edge-AI & TinyML Microcontroller Acceleration* ($n = 64$ papers, Rising trend $\mathcal{S} = +0.14$, 3-year recency $= 35$ papers). Centroid keywords: *quantization, MCU, SRAM constraint, integer arithmetic, low-power inference*.
- **Centroid Similarity:** $\cos(\mathbf{c}_3, \mathbf{c}_8) = 0.44$ (firmly within $[0.25, 0.80]$).
- **Expected Overlap:** $E = (78 \times 64) / 650 = 7.68$ papers.
- **Observed Co-Membership:** $O = 0.42$ papers (only 1 weakly co-membered paper with $m \ge 0.15$).
- **Under-Exploration Gap Score:**
  $$\mathcal{U}(C_3, C_8) = \log_2\left(\frac{7.68 + 1}{0.42 + 1}\right) \times \sqrt{\min(42, 35)} = \log_2(6.11) \times 5.91 = 2.61 \times 5.91 = 15.42$$
- **Synthesized Grounded Hypothesis:** *"Quantized Secure Aggregation with Sub-100KB SRAM Footprint for Heterogeneous Microcontroller Federated Nodes."*
- **Empirical Validation:** In the subsequent 2023–2025 corpus, 18 new papers emerged bridging TinyML hardware constraints with private federated aggregation protocols, validating ATLAS's predicted whitespace.

---

## 6. Two-Pass Strategy for Maximum Page Count (Optional)

If you want an exceptionally long paper (e.g. 10–12 pages) that reaches Claude's maximum token output limit:

### Pass 1: Core Systems & Theory
Send:
```text
Using README_PAPER_AND_REPORT.md and CLAUDE_PAPER_PROMPT.md, write Sections I, II, III, IV, and V of the paper in full double-column IEEE LaTeX. Include all equations (3.1 to 3.6), Algorithms 1 and 2, and the full comparative table. Do not truncate.
```

### Pass 2: Experiments, Case Study & Discussion
Send:
```text
Now continue seamlessly and write Sections VI (Experimental Evaluation & Backdate Results with full Lift Table), VII (Qualitative Case Study), VIII (Discussion & Limitations), IX (Conclusion), and the complete References section in IEEE LaTeX.
```
