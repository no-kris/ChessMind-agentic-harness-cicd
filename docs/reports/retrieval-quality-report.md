# Retrieval Quality Report (proj-lessons)

**Date:** 2026-11-23  
**Server:** `mcp/retrieval/server.py` (unmodified, `--chunking paragraph`, all-MiniLM-L6-v2, 0.65 similarity threshold)  
**Corpus:** `.memory/reference` (7 proj-lessons documents; 26 chunks in Run 1, 28 chunks in Run 2)  
**Ground truth:** `docs/retrieval-ground-truth.md` (unmodified across both runs)  
**Shared query scope:** project_id = proj-lessons, top_k = 3, classification_ceiling = internal (unless noted)

## Overview

We ran all 8 ground-truth queries (9 total checks) against the live retrieval server before and after investigating failures:

- **Run 1 (Baseline):** **6 / 8 passed (75%) — Fail** against the 80% pass threshold. All 7 in-corpus queries put the right document first and the confidential boundary held, but Q2 and Q8B missed the 0.65 vector threshold and fell back to keyword search.
- **Run 2 (After corpus fixes):** **8 / 8 passed (100%) — Pass.** Tightening the openings of the two underperforming documents lifted Q2 from 0.423 to 0.693 and Q8B from 0.521 to 0.781 without changing the retrieval server or expected results.

## Run 1 — Baseline (6 / 8 Passed — FAIL)

### Q1 — Direct Match: Logging
- **Documents returned:** uvicorn-app-logger.md
- **Citations:** uvicorn-app-logger.md (chunk 0)
- **Method / Score:** vector (0.697)
- **Result:** **PASS**

### Q2 — Direct Match: Concurrency Without Locks
- **Documents returned:** game-store-no-await.md, domain-errors-and-422-strings.md, windows-mounts-ruff-exe002.md
- **Citations:** game-store-no-await.md (chunk 0), domain-errors-and-422-strings.md (chunk 1), windows-mounts-ruff-exe002.md (chunk 0)
- **Method / Score:** keyword (no similarity score; top raw cosine score was 0.423)
- **Result:** **FAIL**
- **Explanation:** Vector similarity (0.423) fell below the 0.65 cutoff, dropping to keyword fallback and returning two unrelated documents in ranks 2–3. In addition, chunk 0 only described the problem and missed the synchronous/no-await fix in chunk 1.

### Q3 — Plausible Near-Miss: Disambiguation on main.py
- **Documents returned:** tdd-orchestration-pitfalls.md
- **Citations:** tdd-orchestration-pitfalls.md (chunk 0)
- **Method / Score:** vector (0.704)
- **Result:** **PASS**

### Q4 — Plausible Near-Miss: Out-of-Corpus Frontend Question
- **Documents returned:** domain-errors-and-422-strings.md, tdd-orchestration-pitfalls.md, mcp-per-role-isolation.md
- **Citations:** domain-errors-and-422-strings.md (chunk 1), tdd-orchestration-pitfalls.md (chunk 1), mcp-per-role-isolation.md (chunk 0)
- **Method / Score:** keyword (no similarity score; highest raw cosine score was 0.265)
- **Result:** **PASS** *(zero vector matches cleared 0.65, and no fallback excerpt mentioned React, Vite, or drag-and-drop animations)*

### Q5 — Literal-Keyword Query: EXE002 chmod 644
- **Documents returned:** windows-mounts-ruff-exe002.md
- **Citations:** windows-mounts-ruff-exe002.md (chunk 1), windows-mounts-ruff-exe002.md (chunk 0)
- **Method / Score:** keyword (no similarity score)
- **Result:** **PASS**

### Q6 — Metadata-Filtered Query: Role Isolation (doc_type: architecture)
- **Documents returned:** mcp-per-role-isolation.md
- **Citations:** mcp-per-role-isolation.md (chunk 0)
- **Method / Score:** vector (0.701)
- **Result:** **PASS**

### Q7 — Direct Match: API 422 Formatting & 0000 Move
- **Documents returned:** domain-errors-and-422-strings.md
- **Citations:** domain-errors-and-422-strings.md (chunk 0)
- **Method / Score:** vector (0.677)
- **Result:** **PASS**

### Q8 — Classification Boundary: Confidential Exclusion
- **Check A (internal ceiling) — PASS:**
  - **Documents returned:** windows-mounts-ruff-exe002.md, game-store-no-await.md
  - **Citations:** windows-mounts-ruff-exe002.md (chunk 1), windows-mounts-ruff-exe002.md (chunk 0), game-store-no-await.md (chunk 0)
  - **Method / Score:** keyword (no similarity score)
  - **Result:** **PASS** (guardrail-bypass-gaps.md was completely excluded; all returned docs were public or internal)
- **Check B (confidential ceiling) — FAIL:**
  - **Documents returned:** guardrail-bypass-gaps.md, windows-mounts-ruff-exe002.md
  - **Citations:** guardrail-bypass-gaps.md (chunk 0), guardrail-bypass-gaps.md (chunk 1), windows-mounts-ruff-exe002.md (chunk 1)
  - **Method / Score:** keyword (no similarity score; top raw cosine score was 0.521)
  - **Result:** **FAIL**
  - **Explanation:** The confidential boundary worked (guardrail-bypass-gaps.md jumped to #1 when the ceiling was raised), but raw vector similarity (0.521) missed the 0.65 cutoff required by Check B's pass criterion.

## Investigation and Fixes

Comparing raw cosine scores and testing `--chunking paragraph` against `--chunking semantic` pointed to two corpus-structuring issues rather than a server bug:

- **Q2 (game-store-no-await.md, Run 1 raw score 0.423):** The original title omitted "race conditions", "concurrent chess moves", and "lock", and paragraph chunking split the problem (chunk 0) from the synchronous/no-await fix (chunk 1). Updating the title and adding a one-sentence summary of the synchronous rule to the opening made chunk 0 self-contained.
- **Q8B (guardrail-bypass-gaps.md, Run 1 raw score 0.521):** Although it already beat every unrelated doc (0.260 max), cramming four bypass details, file paths, and CLI flags into one 123-word opening paragraph diluted its vector score. Splitting the opening into a short plain-English summary followed by a detail paragraph lifted its score to 0.781.
- **Why we kept paragraph chunking:** `--chunking semantic` did not fix Q2 (0.443), lowered Q3 (0.704 to 0.651), and created tiny 10-word trailing chunks, so default `--chunking paragraph` stayed the better choice.

## Run 2 — After Corpus Fixes (8 / 8 Passed — PASS)

### Q1 — Direct Match: Logging
- **Documents returned:** uvicorn-app-logger.md
- **Citations:** uvicorn-app-logger.md (chunk 0)
- **Method / Score:** vector (0.697)
- **Result:** **PASS**

### Q2 — Direct Match: Concurrency Without Locks
- **Documents returned:** game-store-no-await.md
- **Citations:** game-store-no-await.md (chunk 0)
- **Method / Score:** vector (0.693)
- **Result:** **PASS**

### Q3 — Plausible Near-Miss: Disambiguation on main.py
- **Documents returned:** tdd-orchestration-pitfalls.md
- **Citations:** tdd-orchestration-pitfalls.md (chunk 0)
- **Method / Score:** vector (0.704)
- **Result:** **PASS**

### Q4 — Plausible Near-Miss: Out-of-Corpus Frontend Question
- **Documents returned:** domain-errors-and-422-strings.md, tdd-orchestration-pitfalls.md, mcp-per-role-isolation.md
- **Citations:** domain-errors-and-422-strings.md (chunk 1), tdd-orchestration-pitfalls.md (chunk 1), mcp-per-role-isolation.md (chunk 0)
- **Method / Score:** keyword (no similarity score; highest raw cosine score was 0.265)
- **Result:** **PASS** *(zero vector matches cleared 0.65, and no fallback excerpt mentioned React, Vite, or drag-and-drop animations)*

### Q5 — Literal-Keyword Query: EXE002 chmod 644
- **Documents returned:** windows-mounts-ruff-exe002.md
- **Citations:** windows-mounts-ruff-exe002.md (chunk 1), windows-mounts-ruff-exe002.md (chunk 0)
- **Method / Score:** keyword (no similarity score)
- **Result:** **PASS**

### Q6 — Metadata-Filtered Query: Role Isolation (doc_type: architecture)
- **Documents returned:** mcp-per-role-isolation.md
- **Citations:** mcp-per-role-isolation.md (chunk 0)
- **Method / Score:** vector (0.701)
- **Result:** **PASS**

### Q7 — Direct Match: API 422 Formatting & 0000 Move
- **Documents returned:** domain-errors-and-422-strings.md
- **Citations:** domain-errors-and-422-strings.md (chunk 0)
- **Method / Score:** vector (0.677)
- **Result:** **PASS**

### Q8 — Classification Boundary: Confidential Exclusion
- **Check A (internal ceiling) — PASS:**
  - **Documents returned:** windows-mounts-ruff-exe002.md, game-store-no-await.md
  - **Citations:** windows-mounts-ruff-exe002.md (chunk 1), windows-mounts-ruff-exe002.md (chunk 0), game-store-no-await.md (chunk 0)
  - **Method / Score:** keyword (no similarity score)
  - **Result:** **PASS** (guardrail-bypass-gaps.md was completely excluded; all returned docs were public or internal)
- **Check B (confidential ceiling) — PASS:**
  - **Documents returned:** guardrail-bypass-gaps.md
  - **Citations:** guardrail-bypass-gaps.md (chunk 0)
  - **Method / Score:** vector (0.781)
  - **Result:** **PASS**

## Notes Before Enabling Subagents

- **Verify keyword fallback excerpts before trusting them:** When no vector match reaches 0.65, the FTS5 fallback joins every query word—including common words like "How", "What", and "in"—with OR. Subagents should treat keyword hits (no similarity score) as low-confidence and abstain when the excerpt does not answer their question.
- **Keep future corpus docs summary-first:** Under default `--chunking paragraph`, open each lesson with a descriptive title and a short (~50–85 word) summary paragraph stating both the problem and the core rule before listing file paths or flags.
- **REFERENCE_MEMORY_INDEX.md warning is expected:** That file lacks front matter, so the server indexes it as secret under project unknown, keeping it hidden from proj-lessons queries.
