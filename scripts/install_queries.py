"""Add the Chunk.emb vector attribute and install the three search queries.

  kwsearch        keyword scan over Chunk.text (optional form / ticker filter)
  vsearch         semantic search over all chunks
  vsearch_scoped  semantic search within one company's chunks

Run after setup_schema.py and before load_chunks.py. Safe to run again.

    python scripts/install_queries.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import tg  # noqa: E402

VECTOR_JOB = """
USE GRAPH sp100
CREATE SCHEMA_CHANGE JOB sp100_vec FOR GRAPH sp100 {
  ALTER VERTEX Chunk ADD VECTOR ATTRIBUTE emb(DIMENSION=384, METRIC="COSINE", INDEXTYPE="HNSW");
}
RUN SCHEMA_CHANGE JOB sp100_vec
DROP JOB sp100_vec
"""

# kwsearch orders by seq first, so a capped result covers many companies instead
# of being filled by one filing that repeats the keyword.
QUERIES = """
USE GRAPH sp100
CREATE OR REPLACE QUERY kwsearch(STRING kw, STRING form_filter, INT top, STRING tk) FOR GRAPH sp100 {
  C = {Chunk.*};
  R = SELECT c FROM C:c
      WHERE (tk == "" OR c.ticker == tk)
        AND (form_filter == "" OR c.form == form_filter)
        AND instr(lower(c.text), lower(kw)) > 0
      ORDER BY c.seq ASC, c.ticker ASC, c.doc_id ASC
      LIMIT top;
  PRINT R AS v;
}
CREATE OR REPLACE QUERY vsearch(LIST<FLOAT> query_vector, INT k) FOR GRAPH sp100 {
  MapAccum<VERTEX, FLOAT> @@dist;
  H = vectorSearch({Chunk.emb}, query_vector, k, {distance_map: @@dist});
  R = SELECT c FROM H:c ORDER BY @@dist.get(c) ASC LIMIT k;
  PRINT R AS v;
}
CREATE OR REPLACE QUERY vsearch_scoped(LIST<FLOAT> query_vector, INT k, STRING tk) FOR GRAPH sp100 {
  MapAccum<VERTEX, FLOAT> @@dist;
  C = {Chunk.*};
  S = SELECT c FROM C:c WHERE c.ticker == tk;
  H = vectorSearch({Chunk.emb}, query_vector, k, {candidate_set: S, distance_map: @@dist});
  R = SELECT c FROM H:c ORDER BY @@dist.get(c) ASC LIMIT k;
  PRINT R AS v;
}
"""


def main() -> None:
    if "emb(" in tg.gsql("USE GRAPH sp100\nls"):
        print("Chunk.emb already exists.")
    else:
        print("Adding Chunk.emb ...")
        print(tg.gsql(VECTOR_JOB, timeout=300).strip()[-600:])

    print("Creating queries ...")
    print(tg.gsql(QUERIES).strip()[-2500:])
    print("Installing queries (takes a minute or two) ...")
    print(tg.gsql("USE GRAPH sp100\nINSTALL QUERY kwsearch, vsearch, vsearch_scoped",
                  timeout=900).strip()[-1000:])


if __name__ == "__main__":
    main()
