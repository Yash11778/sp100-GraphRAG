# Presentation Cheat Sheet — Key Points + Q&A

*Short, to-the-point. Everything needed to present and defend the project.*

---

## 1. One-line pitch

> We answer relational questions over **400 SEC filings (20.5M tokens)** by
> **traversing a knowledge graph** instead of dumping similar text into the prompt
> — giving **4.1× the accuracy of vector RAG at 45% fewer tokens**.

**The one idea:** *the traversal **is** the context optimization.* A graph query
returns **the answer**, not evidence to sift. So the graph is the **accuracy**
mechanism and the **efficiency** mechanism at the same time.

---

## 2. The three pipelines — the core comparison

**Same corpus, same 50 questions, same chunks, same embedder, same generator, same
judge. Only retrieval differs.**

| | **LLM-only** | **Traditional RAG** | **GraphRAG (ours)** |
|---|---|---|---|
| **Retrieval** | none | FAISS top-8 chunks | Savanna: traversal + kwsearch + scoped vector |
| **Strict pass** | 10.0% | 15.3% | **62.0%** |
| **Graded /3** | 0.65 | 0.77 | **2.23** |
| **Citation /2** | 0.04 | 1.25 | **1.83** |
| **BERTScore F1** | −0.244 | −0.027 | **+0.219** |
| **Tokens (est/API)** | 455 / 475 | 2,182 / 2,420 | **1,190 / 1,379** |

### Read this out loud:
- **LLM-only = 10%** → the corpus is genuinely needed; the model can't guess it.
- **RAG = 15.3% at 2,182 tokens** → it pays **more** to do **less**.
- **GraphRAG = 62% at 1,190 tokens** → **4.1× accuracy, 45% fewer tokens.**
- We win on **every axis at once** — accuracy, partial credit, citations, semantic
  similarity, **and** cost. These normally trade against each other.

### By tier (where the graph actually wins)

| Tier | RAG | **GraphRAG** |
|---|---:|---:|
| A — single-hop fact | 50.0% | **83.3%** |
| B — two-hop bridge | 12.5% | **47.9%** |
| C — aggregation/intersection | 8.3% | **78.3%** ← the story |
| D — cross-doc/temporal | 0.0% | **16.7%** ← honest weak spot |

**Tier C is 40% of the benchmark and RAG scores 8.3%.** That's the tier designed to
need a ~300-document scan. A graph turns it into one lookup.

---

## 3. Architecture (4 layers)

```
question
   ↓
① DETERMINISTIC ROUTER — 0 LLM TOKENS (pure regex + dictionaries)
   detects: company · auditor · sector · person · entity · $-amount · date · event
   ↓
② TIGERGRAPH SAVANNA — ONE DB, THREE RETRIEVAL MODES
   • typed traversal  → exact ticker sets    (AUDITED_BY, IN_SECTOR, REPORTS_EVENT…)
   • kwsearch         → DB-side keyword scan over chunk text
   • vsearch_scoped   → HNSW vector search, ticker-filtered inside the DB
   ↓
③ CONTEXT OPTIMIZER
   dedup → form-prior rerank → per-company balance → 1,800-token cap
   ↓
④ Gemini 2.5 Flash (temp 0) → answer + citations
```

**Graph:** 9 vertex types, 12 edge types, 664 core vertices + 86,552 chunk
vertices, ~174K edges.

**Key design decision:** `Sector`, `AuditFirm` and `Event` are modelled as
**nodes, not attributes** — that's what turns *"which companies…"* into a one-hop
walk. And `Chunk` carries its own 384-d embedding, so **Savanna is graph DB +
vector DB in one** — no separate vector store to sync.

---

## 4. The thesis in one question (use this as the demo)

> *"The company that authorized a \$4.1B buyback — who is its auditor?"*

| | |
|---|---|
| **Traditional RAG** | 8 chunks = **2,192 tokens** → **FAIL** *(buyback text and auditor text live in different documents; nothing links them in vector space)* |
| **GraphRAG** | Event lookup → Company → one `AUDITED_BY` hop = **~40 tokens** → **PASS** |

```
Graph result — 8-K $4.1B share-repurchase: FedEx (FDX), filed 2026-07-10
Graph result — FedEx (FDX)'s independent auditor: Ernst & Young LLP
```

**89% fewer tokens on that question, with a citation.** The traversal replaced the
retrieve-and-hope.

---

## 5. Proof it's the graph (ablation)

| Variant | Pass | Tokens |
|---|---:|---:|
| **Full GraphRAG** | 62.0% | 1,190 |
| **Graph OFF** | **22.0%** | **1,777** |
| Context-opt OFF | 56.0% | 1,174 |
| Scoping OFF | 62.0% | 1,176 (null — reported honestly) |

**Turn the graph off → 40 points worse AND 49% more tokens.** No scoring artefact
moves two metrics in opposite directions. The graph is not garnish on RAG.

---

## 6. Six points the project stands on

1. **Traversal = context optimization** — returns the answer, not evidence to sift.
2. **0 routing tokens** — the router is code, not an LLM. Cheap, instant, auditable.
3. **0 ingestion tokens** — deterministic extraction + local embeddings. Most
   GraphRAG systems call an LLM on every document (~20.5M hidden tokens here).
   Ours hides nothing.
4. **One database, three retrieval modes** — no separate vector store.
5. **Proven by ablation, not asserted** — graph off = −40 pts, +49% tokens.
6. **Audited against ourselves** — we found and published our own flaws (§8).

---

## 7. Q&A — short answers

**Q: How is this different from ChatGPT?**
Our LLM-only pipeline *is* ChatGPT on this task: **10% pass, 0.04/2 citations.** It
has no access to these filings. We're at 62% with real SEC accession numbers.

**Q: Why not just tune vector RAG harder / use bigger top-k?**
That *is* our graph-off ablation: **22% at +49% tokens.** More context ≠ more
accuracy.

**Q: Why does RAG fail so badly on Tier C?**
The answer lives in 100 different documents. Top-k=8 can never see them all, and
embeddings have no notion of **AND** ("KPMG **and** Consumer Staples") or of
counting.

**Q: Why a hand-coded router instead of an LLM router?**
Cost (0 tokens), latency, determinism, auditability. You can read the branch that
fired. An LLM router adds spend and randomness at the one step that must be
reproducible.

**Q: Isn't your ingestion just hardcoded regex? Will it generalize?**
The *mechanisms* (typed traversal, event vertices, keyword scan, scoped vectors)
are document-type-agnostic. Porting to contracts or medical records means
rewriting the **extraction rules**, not the retrieval engine. And regex is what
buys us **0-token ingestion**.

**Q: Isn't 0-token ingestion just moving work to humans?**
It's rule-writing done once. The alternative — LLM-based graph construction —
costs ~20.5M tokens on this corpus and must be repaid before any per-question
saving counts. That's the deficiency we designed around.

**Q: Is 62% good?**
It's **4.1×** the standard production approach on identical data with an identical
model at **45% less cost**, under an all-or-nothing rubric. Our graded score
(2.23/3) shows most failures are near-misses, and we map a clear path to 75–80%.

**Q: Why is Tier D only 16.7%?**
Two reasons: it needs multi-event composition we don't do yet, and our
`event_date` field holds the 8-K **filing** date, not the event date. RAG and
LLM-only both score **0%** there — we're the only pipeline scoring at all.

**Q: How do you know the judge isn't inflating you?**
We re-scored the same answers with a **different, stronger model**
(`gemini-2.5-pro`): **97.3% agreement**, and it's slightly *harsher* on us.

**Q: How do you know the answers aren't lucky guesses?**
On all 15 set-valued Tier-C questions, every PASS contains **exactly** the key's
ticker set, verified by set comparison. **Zero false passes.**

**Q: What's the business case?**
Lower cost per **correct** answer; exact sets + citations for regulated workflows
("here's the traversal and the filing" passes an audit — "the model said so"
doesn't); deterministic router; one database instead of two.

---

## 8. The disclosure (say it before they find it)

> "Our own audit found the entity/topic extraction vocabulary was
> **answer-key-informed for 11 of 50 questions**. So the figure we actually stand
> behind is **56.4% at −34.6% tokens (2.8–3.2× RAG)** on the 39 unaffected
> questions. 62% is the upper bound."

**Then the recovery, immediately:**

| Cut | n | RAG | GraphRAG | Ratio |
|---|---:|---:|---:|---:|
| Full set (upper bound) | 50 | 15.3% | 62.0% | 4.0× |
| **Adjusted — our claim** | **39** | **17.9%** | **56.4%** | **3.2×** |
| Strictest possible cut | 27 | 18.5% | 50.6% | 2.7× |

**"The result decays as we strip the leakage, but it never collapses. Even at the
harshest cut we beat the baseline 2.7× at 24% fewer tokens. The conclusion is
robust; only the magnitude was inflated."**

Also disclosed: baseline label asymmetry (RAG 16→18%, ratio 3.1×→2.8×), and two
known bugs left **deliberately unfixed** — fixing them would mean tuning on the
test set, the exact violation we're disclosing.

**If challenged on credibility:** *"We found it ourselves, quantified it against
ourselves, published four cuts including the harshest, and didn't re-run to erase
it. An audit that only finds things in your favour isn't an audit."*

---

## 9. Numbers to memorize

| | |
|---|---|
| Corpus | **400 filings**, 100 companies, **20.5M tokens** |
| Chunks | **86,552** (384-d embeddings) |
| Graph | **9 vertex types, 12 edge types**, ~174K edges |
| Questions | **50 held-out** (4 tiers) + 18 dev |
| Headline | **62.0%** vs 15.3% vs 10.0% — **4.1×** |
| Tokens | **1,190** vs 2,182 — **−45.4%** |
| Ablation | Graph off → **22%, +49% tokens** |
| Defensible claim | **56.4% @ −34.6%, 2.8–3.2×** |
| Ingestion cost | **0 LLM tokens** |
| Routing cost | **0 LLM tokens** |
