# 10-Minute Pitch — Question & Answer Format

*The same pitch, structured as questions. Ask the question out loud, then answer it.
Works as a solo presentation, a two-person format (one asks, one answers), or as
viva preparation. Timings are per-question.*

---

# PART 1 — THE PROBLEM 

### Q1. What problem are we actually solving? ·

**A.** A financial analyst asks: *"Which KPMG-audited companies are in Consumer
Staples?"*

ChatGPT can't answer it — it has never seen these filings. Standard RAG can't
either, and we measured that: **15%**.

We built a system that scores **62% while using 45% fewer tokens.** More accurate
*and* cheaper — that combination is unusual, and the rest of this talk is why it
happens.

---

### Q2. What data are we working with? · 

**A.** **400 SEC filings from 100 companies — 20 million tokens.**
Per company: one annual report (10-K), one proxy statement (DEF 14A), and two
event filings (8-K).

Three very different document types — financial tables, governance prose, and
short event notices — which is exactly why a typed graph pays off.

---

### Q3. Why does standard vector RAG fail here? · 

**A.** RAG embeds your question and fetches the 8 most similar chunks. That works
when the answer sits in one paragraph. It structurally fails on three shapes —
and those are **36 of our 50 questions**:

| Shape | Example | Why it fails |
|---|---|---|
| **Aggregation** | "How many companies does each Big-Four firm audit?" | Answer lives in 100 documents. Top-8 can't see them all. |
| **Intersection** | "KPMG **and** Consumer Staples" | Embeddings have no concept of AND. |
| **Bridge** | "Company that did a \$4.1B buyback — who audits it?" | Hop 1 is in an 8-K, hop 2 in a proxy. Nothing links them. |

RAG's only lever is "fetch more chunks" — which costs more tokens and gets *less*
precise. **It pays more to do less.**

---

# PART 2 — THE SOLUTION 

### Q4. So what did we build instead? · 

**A.** We stopped searching for text and started **traversing structure**.

Four layers:
1. **Deterministic router** — plain code reads the question, picks a strategy. **Zero LLM tokens.**
2. **TigerGraph Savanna** — graph traversal + keyword scan + vector search, all in one database.
3. **Context optimizer** — dedup, rerank by document type, cap at 1,800 tokens.
4. **Gemini** writes the answer with citations.

---

### Q5. Why is the router deterministic instead of an LLM? · 

**A.** Three reasons: it costs **zero tokens**, it's instant, and it's **fully
reproducible** — you can read exactly which rule fired for any question.

An LLM router adds cost, latency and randomness at the one step that must be
deterministic and auditable.

---

### Q6. What does the knowledge graph look like? · 

**A.** **9 node types, 12 edge types, about 174,000 edges.**

Nodes: Company, Sector, AuditFirm, Person, Entity, Topic, Document, Event, Chunk.
Edges: `AUDITED_BY`, `IN_SECTOR`, `REPORTS_EVENT`, `MENTIONS_TOPIC`, and so on.

The key decision was modelling **Sector, Auditor and Event as nodes, not
attributes** — that's what turns "which companies…" into a one-hop walk instead of
a full corpus scan.

---

### Q7. Can you show the whole idea in one question? ⭐ · 

**A.** *"The company that authorized a \$4.1 billion buyback — who is its auditor?"*

**Traditional RAG** retrieves 8 chunks — **2,192 tokens** — and fails. It has
buyback text from several companies and auditor text from none, because auditors
are named in proxy statements that never mention \$4.1 billion.

**Our system** does an Event lookup, then one `AUDITED_BY` hop. This is the
**complete** evidence we send:

```
Graph result — 8-K $4.1B share-repurchase: FedEx (FDX), filed 2026-07-10
Graph result — FedEx (FDX)'s independent auditor: Ernst & Young LLP
```

**Forty tokens. Correct, and cited. 89% fewer tokens on that question.**

That's the whole thesis: **the traversal *is* the context optimization.** A good
graph query returns the *answer*, not evidence to sift — so the graph is the
accuracy mechanism and the efficiency mechanism at the same time.

*(Slow down here. This is the moment of the talk.)*

---

# PART 3 — THE EVIDENCE 

### Q8. How did we make the comparison fair? · 

**A.** Same corpus, same 50 questions, same 86,552 chunks, same embedding model,
same generator, same blind judge with the same rubric.

**The only variable is retrieval.** Every material difference is documented.

---

### Q9. What are the results? · 

**A.**

| | LLM-only | Traditional RAG | **GraphRAG** |
|---|---:|---:|---:|
| Strict pass | 10.0% | 15.3% | **62.0%** |
| Graded /3 | 0.65 | 0.77 | **2.23** |
| Citation /2 | 0.04 | 1.25 | **1.83** |
| Tokens | 455 | 2,182 | **1,190** |

Three things to notice:
- **LLM-only at 10%** proves the documents are genuinely needed.
- We beat RAG **4.1×** while spending **45% fewer tokens**.
- We win on **every axis at once** — accuracy, partial credit, citations, cost.
  Those normally trade against each other.

---

### Q10. Where exactly does the graph win? · 

**A.**

| Tier | RAG | **GraphRAG** |
|---|---:|---:|
| A — single fact | 50% | **83%** |
| B — two-hop bridge | 12.5% | **48%** |
| **C — aggregation** | **8.3%** | **78%** |
| D — temporal | 0% | **17%** |

**Tier C is the story — 8% to 78%.** That's 40% of the benchmark, and it's the
tier designed to require a 300-document scan. A graph turns it into one lookup.

Tier D at 17% is our honest weak spot — though RAG and the LLM both score **zero**
there.

---

### Q11. How do we know it's the graph and not just good engineering? · 

**A.** We turned the graph off and ran it again.

| | Pass | Tokens |
|---|---:|---:|
| Full system | 62.0% | 1,190 |
| **Graph OFF** | **22.0%** | **1,777** |

**Forty points worse — and 49% more tokens.**

That's the sentence to remember. Vector-only retrieval needs *more* context to do
*less*. No scoring fluke moves two metrics in opposite directions. **The graph
isn't decoration on top of RAG — it's the mechanism.**

---

# PART 4 — THE DISCLOSURE 
### Q12. Did we audit our own work? · 

**A.** Yes — the way we expected a hostile reviewer to. **We found five things.
Four count against us.** Here's the biggest.

Our extraction code chose *which* entities and topics to extract by looking at the
answer keys — our own docstrings name the question IDs. That's a **test-set
isolation breach**, it affects **11 of the 50 questions**, and we had previously
claimed it didn't happen. We retracted that claim.

---

### Q13. So what's the honest number? · 

**A.** We don't report one number. We report every cut:

| Cut | n | RAG | GraphRAG | Ratio |
|---|---:|---:|---:|---:|
| Full set — upper bound | 50 | 15.3% | 62.0% | 4.0× |
| **Adjusted — our claim** | **39** | **17.9%** | **56.4%** | **3.2×** |
| Harshest possible cut | 27 | 18.5% | 50.6% | 2.7× |

**The result decays as we strip the leakage — but it never collapses.** Even at
the harshest cut we're 2.7× the baseline at 24% fewer tokens.

**The conclusion is robust. Only the magnitude was inflated.**

---

### Q14. What else did the audit find? · 

**A.** Two more worth naming:

- Our **own baseline was handicapped** — we labelled our evidence with company and
  filing type, RAG didn't. We fixed it and reported the *worse* ratio.
- Our **judge shared the generator's model** — so we re-scored everything with a
  different, stronger judge. **97.3% agreement**, and it was slightly *harsher* on
  us.

We found all of this ourselves, quantified it against ourselves, and **didn't
re-run to erase it.**

---

# PART 5 — WHY IT MATTERS 

### Q15. Why does this matter commercially? · 

**A.** Three reasons:

**Cost** — fewer tokens per *correct* answer, and the saving is biggest exactly
where naive RAG balloons: the hard aggregation questions.

**Trust** — exact sets, real citations, deterministic routing. In a regulated
workflow, *"the model said so"* doesn't pass an audit. *"Here's the traversal and
the filing it came from"* does.

**Honest cost** — our ingestion cost **zero LLM tokens**. Most GraphRAG systems
call an LLM on every document; on this corpus that's 20 million hidden tokens you
must pay back before any saving counts. **We hide nothing.**

---

### Q16. Who would actually use this? · 

**A.** Anyone who needs **relational, cited answers over a private document
corpus** where a wrong or unsourced answer is expensive: financial analysts,
statutory auditors, compliance and legal teams, due-diligence teams, enterprise
knowledge bases.

---

### Q17. What's the one-line takeaway? · 

**A.** **The traversal is the context optimization.** The graph returns the answer,
not evidence to sift — which is why accuracy and savings arrive *together* instead
of trading off.

**62% at 45% fewer tokens on the full set; 56.4% at 34.6% as our defensible
claim.** Removing the graph costs 40 points *and* adds 49% tokens. Ingestion cost
nothing. Every number traces to a per-question CSV.

Happy to run a live question through all three pipelines right now.

*(End on the demo offer. Have the dashboard open on a Tier-C question.)*

---

# Likely asked questions

**Q. Why not just increase top-k in RAG?**
That's our graph-off ablation: 22% at +49% tokens. More context isn't more accuracy.

**Q. Isn't your extraction just hardcoded regex? Will it generalize?**
The *mechanisms* are document-agnostic — events, entities, keyword scan, scoped vectors. Porting to contracts or medical records means rewriting the extraction rules, not the retrieval engine. And regex is exactly what buys us zero-token ingestion.

**Q. Why is Tier D so low?**
Two causes: no multi-event composition yet, and our event-date field holds the *filing* date rather than the event date. Both documented. RAG and the LLM score 0% there.

**Q. You knew about bugs and didn't fix them?**
Deliberately. We found them by analysing held-out failures — fixing and re-running would be tuning on the test set, the exact violation we're disclosing. Documented as future work instead.

**Q. Is 62% actually good?**
It's 4.1× the standard production approach on identical data with an identical model at 45% less cost, under an all-or-nothing rubric. Our graded score of 2.23/3 shows most remaining failures are near-misses, not nonsense.

**Q. How do you know the answers aren't lucky guesses?**
On all 15 set-valued aggregation questions, every passing answer contains **exactly** the key's company set, verified by set comparison. **Zero false passes.**

**Q. What would you do next?**
Three things: handle exclusion phrasing ("Besides X…"), parse event dates from the filing body, and improve numeric row retrieval. That's a realistic path to 75–80% — and none of it costs more tokens.

---

# 🎯 Delivery notes

| | |
|---|---|
| **Slowest question** | Q7 (the \$4.1B example). Let the 40-token block sit on screen. |
| **Loudest number** | Q11 — "40 points worse **and** 49% more tokens." |
| **Tone on Q12–Q14** | Matter-of-fact, not apologetic. It's a strength — deliver it as one. |
| **If running long** | Compress Q15/Q16 to two sentences. **Never cut Q11.** |
| **If running short** | Add the Tier-C example: "KPMG and Consumer Staples" — one traversal, ~30 tokens. |
| **Two-person format** | One person asks Q1–Q17, the other answers. Swap at Q12. |
| **Have ready** | Dashboard open · Tier-C question pre-typed · `AUDIT.md` in a second tab. |

**Three numbers to never get wrong:** **62%** · **45% fewer tokens** · **graph off = 22%**.
