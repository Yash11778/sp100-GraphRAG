# Every Term Explained — One Line Each

*If someone asks "what does that mean?" during the presentation, the answer is here.*

---

## 1. Scoring — how answers are graded

**Strict Pass / Fail**
Did the answer get it **completely** right? One missing or extra item = FAIL. This is our headline number (62.0%).

**Graded /3**
Partial credit score — 0 = wrong, 3 = fully correct. Shows *how close* a wrong answer was. *(Ours 2.23 vs RAG 0.77.)*

**Citation /2**
Did the answer point to the actual source filing? 0 = no source, 2 = correct source named. *(Ours 1.83 vs RAG 1.25.)*

**BERTScore F1**
A model-based similarity score — how close is our answer's *meaning* to the correct answer, even if worded differently. *(Ours +0.219 vs RAG −0.027.)*

**Judge**
An LLM that reads the question, our answer, and the correct answer, then scores it — blind to which pipeline produced it.

**Cross-judge**
Re-scoring the same answers with a *different, stronger* model to check the first judge wasn't being generous. *(97.3% agreement — it was actually harsher on us.)*

---

## 2. Question tiers — the 4 difficulty levels

**Tier A — single-hop**
Answer sits in one place in one document. *"What were Apple's total net sales?"*

**Tier B — two-hop bridge**
Answer needs two linked facts from two different documents. *"The company that did a \$4.1B buyback — who audits it?"*

**Tier C — aggregation / intersection**
Answer must be assembled from many documents at once. *"Which KPMG-audited companies are in Consumer Staples?"*

**Tier D — cross-document / temporal**
Answer needs ordering events across documents by time. *"Order the 2026 buybacks chronologically."* — hardest tier.

**Aggregation**
Counting or collecting across the whole corpus. *"How many companies does each Big-Four firm audit?"*

**Intersection**
Two conditions at once — an AND. *"KPMG-audited **AND** Consumer Staples."* Vector search has no way to do AND.

**Bridge question**
Question where you must find X first, then use X to find the answer. Two hops, chained.

---

## 3. The three pipelines

**LLM-only**
Just ask Gemini, no documents given. Our floor — shows how much the model guesses. *(10% pass.)*

**Traditional RAG (basic RAG)**
Embed the question, fetch the 8 most similar text chunks, paste into prompt. The standard industry recipe. *(15.3% at 2,182 tokens.)*

**GraphRAG (ours)**
Route the question, traverse a knowledge graph, send only the exact facts needed. *(62% at 1,190 tokens.)*

---

## 4. Architecture components

**Deterministic Router**
Plain code (regex + dictionaries) that reads the question and decides which retrieval method to use — **no LLM involved**.
*Why it matters: costs 0 tokens, instant, gives the same answer every time, and you can read exactly which rule fired.*

**Knowledge Graph**
Facts stored as connected dots instead of paragraphs — `Apple → AUDITED_BY → Ernst & Young`.

**Vertex (node)**
One "thing" in the graph — a Company, a Sector, an AuditFirm, an Event, a Chunk. *(We have 9 types.)*

**Edge**
The connection between two things, with a name — `AUDITED_BY`, `IN_SECTOR`, `REPORTS_EVENT`. *(We have 12 types, ~174K edges.)*

**Typed traversal**
Walking the graph along a named edge to get an exact answer set — *"follow AUDITED_BY backwards from KPMG"* → the exact list of companies.
*Why it matters: returns the answer itself in ~30 tokens, instead of 2,000 tokens of maybe-relevant text.*

**Event vertex**
A material 8-K event (dividend, buyback, leadership change) stored as its own node with type, value and date.
*Why it matters: lets us search **backwards** — "who authorized \$4.1B?" becomes a lookup, not a search.*

**Chunk**
A small piece of a document (a few hundred words) — the basic unit of text retrieval. *(We have 86,552.)*

**Embedding**
A list of 384 numbers representing a chunk's meaning, so similar text has similar numbers.

---

## 5. The three retrieval modes (all inside one database)

**① Typed traversal**
Follow graph edges to get exact sets and counts. *Used for Tier C aggregation/intersection.*

**② `kwsearch` (keyword search)**
A keyword scan over chunk text run **inside the database**, returning snippets around the match.
*Why it matters: finds people and any named entity that isn't stored as a graph edge — our escape hatch so coverage isn't limited by the schema.*

**③ `vsearch` / `vsearch_scoped` (vector search)**
Semantic "find similar meaning" search over chunk embeddings. `_scoped` filters to one company **inside the DB**.
*Why it matters: on "compare Apple and Walmart", unscoped search returns 8 Apple chunks; scoped returns 4 + 4.*

**HNSW**
The index that makes vector search fast — finds nearest neighbours without comparing against all 86,552 chunks.

**COSINE**
The maths used to measure "how similar are these two embeddings" — 1.0 = identical meaning.

**FAISS**
The vector index library used by the **Traditional RAG baseline**. *(Our GraphRAG uses Savanna's own index instead.)*

---

## 6. Context optimization — trimming what goes to the LLM

**Context optimization**
Making the text sent to the LLM smaller and more relevant, without losing accuracy. *This is the entire challenge of the competition.*

**Dedup**
Never send the same chunk twice — different retrieval branches often find the same one.

**Form-prior rerank**
Prefer the document type most likely to hold the answer — 10-K for financials, DEF 14A for governance, 8-K for events.
*Why it matters: the document **type** is a strong clue, and using it is free.*

**Per-company round-robin balance**
For multi-company questions, give each company an equal share of the evidence slots.

**Evidence cap (1,800 tokens)**
A hard ceiling on how much text can be sent, no matter what retrieval found.

**Name (TICKER) rendering**
Writing `Intuitive Surgical (ISRG)` instead of just `ISRG`.
*Why it matters: the judge marked bare tickers as wrong — a real dev-set failure we fixed.*

**top_k**
How many chunks to retrieve. *RAG uses 8; we use 6 (and often 0, because the graph already answered).*

---

## 7. Token & cost terms

**Token**
The unit LLMs charge by — roughly ¾ of a word. Fewer tokens = cheaper and faster.

**Inference tokens**
Tokens spent answering each question. *This is what we reduced by 45%.*

**Routing tokens = 0**
Our router uses no LLM, so deciding "how to answer this" costs nothing. *Every single row in our results shows 0.*

**0-token ingestion**
Building the whole graph cost **zero LLM tokens** — all extraction is regex/rules, embeddings computed locally.
*Why it matters: most GraphRAG systems call an LLM on every document (~20.5M hidden tokens here). We hide nothing — every token we report is inference.*

**tiktoken**
A tokenizer we use to independently count tokens from the raw text.

**usage_metadata**
The token count the Gemini API itself reports back — our second, independent measurement. *(Both agree within ~1–11%.)*

---

## 8. Evaluation & integrity terms

**Held-out set**
The 50 test questions, supplied by the organisers — used only for final scoring.

**Dev set**
Our own 18 practice questions — the **only** place we were allowed to tune.

**Frozen config**
All settings locked before the final runs, so nothing could be tweaked after seeing results.

**Ablation**
Turning one component off to measure what it actually contributed.
*Our key one: graph OFF → 62% drops to 22%, and tokens **rise** 49%.*

**`no_graph` / `no_scope` / `no_opt`**
The three ablations: graph removed / company-scoping removed / context optimizer removed.

**Null result**
A change that made no measurable difference. *We report ours (`no_scope` = 0.0) instead of hiding it.*

**Test-set isolation**
The rule that you must never tune your system using the test questions.

**The leak (our disclosed breach)**
Our extraction vocabulary was chosen by looking at the answer keys, affecting **11 of 50** questions.

**Adjusted result**
The score on the 39 questions **not** affected by the leak — **56.4%**. *This is the number we actually defend; 62% is the upper bound.*

**Baseline asymmetry**
We labelled our evidence with company + form; the RAG baseline didn't. Fixing it moved RAG 16% → 18%. *Found and disclosed by us.*

**Temperature 0**
LLM setting that makes output as consistent as possible — same input, same answer.

---

## 9. Tech stack

**TigerGraph Savanna**
The cloud graph database we use — and it also does vector search and keyword search. *Three retrieval modes, one system, nothing to sync.*

**GSQL**
TigerGraph's query language — how we write the traversals.

**REST++**
TigerGraph's HTTP API — how our Python code loads data and runs queries.

**Gemini 2.5 Flash**
The LLM that writes the final answer — same model for all three pipelines, so the comparison is fair.

**all-MiniLM-L6-v2**
The open-source model that turns text into 384-number embeddings. Runs locally on CPU, free.
*Used by both RAG and GraphRAG — so embedding quality isn't the variable.*

**FastAPI / Vite**
Backend API and frontend dashboard for the live demo.

---

## 10. Document types in the data

**10-K**
Annual report — financials, business description, competitors, risk factors. *Source of our numbers and topic edges.*

**DEF 14A**
Proxy statement — names the auditor, the board, and the officers. *The only place the auditor is officially named.*

**8-K**
Current report — filed when something material happens: dividend, buyback, CEO change. *Source of our Event vertices.*

**manifest.csv**
The index file listing all 400 filings with ticker, company name, sector, form type, date and SEC URL.

---

## Quick memory hooks

| Term | In 5 words |
|---|---|
| Deterministic router | Code picks the strategy, free |
| Typed traversal | Follow edges, get exact set |
| kwsearch | Keyword scan inside the database |
| vsearch_scoped | Similarity search, one company only |
| Graded /3 | Partial credit score |
| Citation /2 | Did it name the source |
| Ablation | Turn it off, measure loss |
| 0-token ingestion | Graph built without any LLM |
| Adjusted result | Score excluding leaked questions |
| Context optimization | Send less text, keep accuracy |
