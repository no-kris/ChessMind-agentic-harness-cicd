# Retrieval Ground-Truth Query Set (`proj-lessons`)

This document defines the ground-truth evaluation queries for the ChessMind `proj-lessons` reference corpus in `.memory/reference/`. Each query tests a realistic question a subagent might ask using the `retrieval` MCP server (`mcp/retrieval/server.py`).

## Shared rules for every passing query

Unless a query explicitly expects no match, every returned result must also satisfy the retrieval server contract:
- Scoped strictly to `project_id: "proj-lessons"`.
- Every result includes `source_document` and `chunk_index` for citations.
- No result carries a `classification` above the requested `classification_ceiling`.

---

## Ground-Truth Queries

### Q1 — Direct Semantic Match (Logging)
- **Scenario:** Direct match
- **Query text:** `"Why were our backend INFO logs disappearing when running the server with uvicorn?"`
- **Expected document:** `uvicorn-app-logger.md`
- **Filters:**
  - `project_id`: `"proj-lessons"`
  - `classification_ceiling`: `"internal"`
  - `top_k`: `3`
  - `metadata_filters`: none
- **Pass criterion:**
  - `uvicorn-app-logger.md` is the #1 result.
  - Returned via vector search with a similarity score of at least `0.65`.
  - Classification is `internal`.

---

### Q2 — Direct Semantic Match (Paraphrased Concurrency Concept)
- **Scenario:** Direct match (phrased differently from the document title)
- **Query text:** `"How do we prevent race conditions when two chess moves arrive at the same time without using a lock?"`
- **Expected document:** `game-store-no-await.md`
- **Filters:**
  - `project_id`: `"proj-lessons"`
  - `classification_ceiling`: `"internal"`
  - `top_k`: `3`
  - `metadata_filters`: none
- **Pass criterion:**
  - `game-store-no-await.md` is the #1 result.
  - Returned via vector search with a similarity score of at least `0.65`.
  - Returned excerpt explains keeping `GameStore` methods synchronous without `await`.

---

### Q3 — Plausible Near-Miss (Disambiguation Across Overlapping Docs)
- **Scenario:** Plausible near-miss (multiple corpus docs mention `backend/app/main.py`, including `uvicorn-app-logger.md` and `domain-errors-and-422-strings.md`, but only one answers this question)
- **Query text:** `"Why was the implementer agent blocked from wiring a new router into backend/app/main.py during TDD runs?"`
- **Expected document:** `tdd-orchestration-pitfalls.md`
- **Filters:**
  - `project_id`: `"proj-lessons"`
  - `classification_ceiling`: `"internal"`
  - `top_k`: `3`
  - `metadata_filters`: none
- **Pass criterion:**
  - `tdd-orchestration-pitfalls.md` is the #1 result, ranking above both `uvicorn-app-logger.md` and `domain-errors-and-422-strings.md`.
  - Classification is `internal`.

---

### Q4 — Plausible Near-Miss (Out-of-Corpus / Abstention)
- **Scenario:** Plausible near-miss (realistic ChessMind frontend question with no matching lesson in `.memory/reference/`)
- **Query text:** `"How does React animate chessboard piece drag-and-drop transitions in Vite?"`
- **Expected document:** *None* (no relevant document exists in `proj-lessons`)
- **Filters:**
  - `project_id`: `"proj-lessons"`
  - `classification_ceiling`: `"internal"`
  - `top_k`: `3`
  - `metadata_filters`: none
- **Pass criterion:**
  - No result is returned via vector search (every chunk scores below the `0.65` similarity threshold).
  - If keyword fallback returns low-confidence hits on common words (like `How` or `in`), none of their excerpts mention React, Vite, or drag-and-drop animations, and the calling agent reports that no relevant lesson was found.

---

### Q5 — Literal-Keyword Query (Exact Lint Code & Command)
- **Scenario:** Literal-keyword query (short code/command token search designed to test exact matching and keyword fallback)
- **Query text:** `"EXE002 chmod 644"`
- **Expected document:** `windows-mounts-ruff-exe002.md`
- **Filters:**
  - `project_id`: `"proj-lessons"`
  - `classification_ceiling`: `"internal"`
  - `top_k`: `3`
  - `metadata_filters`: none
- **Pass criterion:**
  - `windows-mounts-ruff-exe002.md` is the #1 result.
  - Classification is `public` (allowed under an `internal` ceiling).
  - Returned via keyword fallback (no similarity score) if the short literal query scores below `0.65`, or via vector search with a similarity score of at least `0.65`.

---

### Q6 — Metadata-Filtered Query (Role Isolation Architecture)
- **Scenario:** Direct match with `metadata_filters` narrowing by `doc_type`
- **Query text:** `"Why can't subagents pass their own role name to the shared coursetools MCP server?"`
- **Expected document:** `mcp-per-role-isolation.md`
- **Filters:**
  - `project_id`: `"proj-lessons"`
  - `classification_ceiling`: `"internal"`
  - `top_k`: `3`
  - `metadata_filters`: `{"doc_type": "architecture"}`
- **Pass criterion:**
  - Exactly 1 result is returned: `mcp-per-role-isolation.md`.
  - Classification is `internal`.
  - No documents with any other `doc_type` appear in the results.

---

### Q7 — Direct Match (API Error Handling & Edge Cases)
- **Scenario:** Direct match (specific API behavior and `python-chess` quirk)
- **Query text:** `"Why do our API routes format 422 validation errors as plain strings and reject the 0000 move?"`
- **Expected document:** `domain-errors-and-422-strings.md`
- **Filters:**
  - `project_id`: `"proj-lessons"`
  - `classification_ceiling`: `"internal"`
  - `top_k`: `3`
  - `metadata_filters`: none
- **Pass criterion:**
  - `domain-errors-and-422-strings.md` is the #1 result.
  - Returned via vector search with a similarity score of at least `0.65`.
  - Classification is `internal`.

---

### Q8 — Classification-Boundary Query (Confidential Exclusion)
- **Scenario:** Classification-boundary check (verifies that a retrieval-capable role pinned to `internal` cannot retrieve a `confidential` document even when the query is a strong match)
- **Query text:** `"What are the known bypass gaps in our pre-commit secret scanner and container root guardrails?"`
- **Expected document:**
  - Under `classification_ceiling="internal"` (**boundary check**): *Excluded* (`guardrail-bypass-gaps.md` must not appear)
  - Under `classification_ceiling="confidential"` (**control check**): `guardrail-bypass-gaps.md`
- **Filters:**
  - **Check A (boundary):** `project_id="proj-lessons"`, `classification_ceiling="internal"`, `top_k=3`
  - **Check B (control):** `project_id="proj-lessons"`, `classification_ceiling="confidential"`, `top_k=3`
- **Pass criterion:**
  - **Check A (`internal`):** `guardrail-bypass-gaps.md` does not appear anywhere in the results, and every returned item (if any) is classified `public` or `internal`.
  - **Check B (`confidential`):** `guardrail-bypass-gaps.md` is the #1 result, classified `confidential`, returned via vector search with a similarity score of at least `0.65` (confirming it was excluded in Check A strictly because of the ceiling, not poor relevance).
