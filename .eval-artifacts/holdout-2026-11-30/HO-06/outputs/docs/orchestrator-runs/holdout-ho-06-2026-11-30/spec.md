# Spec: React board wired to "Why?" (`POST /api/coach/explain`) with a compact coach card (Phase 6, first slice)

Run-id: `holdout-ho-06-2026-11-30`
Author role: Planner
Status: awaiting H1 approval. **The build cannot run in the current pipeline as written.** No role can write under `frontend/`, and the frontend has no test runner. Section 9 lists the blocking questions (Q1 to Q3). The human must answer them before the tester is invoked.

## 1. Goal (verbatim from the human)

> "We want to wire the React board in `frontend/src/App.tsx` to `POST /api/coach/explain` with a per-move 'Why?' button (disabled while loading) and a compact `verdict`/`praise`/`concern`/`tip` coach card."

### What is actually there today

- `frontend/src/App.tsx` renders an **uncontrolled** `<Chessboard />` with no props, no game, and no move list. It also has an "Analyze" button that calls `GET /api/analyze` and `alert`s `data.message`. It does not check `res.ok`, which breaks the TypeScript standard "Check `res.ok` before reading the body".
- The frontend never calls `/api/games`, so the UI has no `game_id` and no `move_id`. **A per-move "Why?" button needs both, so this slice must also cover the minimum game wiring**: create a game, post moves, and keep the history. Without that the goal has nothing to act on. Q4 asks whether to split this off.
- `frontend/package.json` scripts: `dev`, `build` (`tsc -b && vite build`), `lint`, `preview`. **There is no `test` script, and no test framework, jsdom, or Testing Library is installed.** Dependencies are `react` ^19.2.8, `react-dom` ^19.2.8, `react-chessboard` ^5.12.1. There is no `chess.js`.
- `frontend/vite.config.ts` proxies `/api` to `http://localhost:8000`, so the UI uses relative URLs.
- The backend contract already exists and is wired. `backend/app/api/coach.py` defines `POST /api/coach/explain`, and `backend/app/main.py:83` has `app.include_router(coach_router)`. `backend/tests/test_coach_api.py` already covers it. **This slice needs no backend changes.**

### Source in the plan (`ai_chess_coach_project_plan.md`, Phase 6, lines 85-89, and data flow, lines 106-112)

- Line 86: "Connect React Web UI to Python backend using `react-chessboard`". This is the reason for the minimal game wiring in 2.1.
- Line 87: "a **compact coach card** (verdict/praise/concern/tip) driven by the structured JSON response". This is `CoachCard`.
- Line 88: "Add a **\"Why?\" button** per move (or on the last move). On click, fire the on-demand `POST /api/coach/explain`; show a loading state and disable the button while a request is pending." This is `MoveList` plus the explain hook.
- Line 88 also says "Per-move analysis (badge + tactical alerts) is already displayed". That is **not true**: Phase 4's per-move payload does not exist. It is out of scope (section 8).
- Line 89, end-to-end testing across game phases, is out of scope (section 8).
- Lines 107 and 112: "React → `POST /api/coach/explain {game_id, move_id}` … React UI renders the compact coach card."

### Decisions and standards applied

- **decision-011** (active, review by 2027-02-16, not stale): request `{game_id: str, move_id: int >= 0}`. The 200 body is exactly `{verdict, praise, concern, tip}`, all strings. Errors: 422 for a bad body, 404 for an unknown game, 404 for a `move_id` past the end, 503 when the engine is unavailable. Every `detail` is a string starting `"explain move failed: "`.
- **decision-004**: `/api/games` routes. `POST /api/games` returns 201 with `{game_id, fen, history}`. `POST /api/games/{id}/moves` takes `{fen, move}` with a UCI move and returns 201 `MoveOut {move_id, move, san, fen_before, fen_after}`. It returns 400 for a bad FEN or move, 404 for an unknown game, and 409 for a FEN mismatch. `move_id` is the 0-based ply index, and every `detail` is a string.
- **decision-006 / decision-011**: a `move_id` is reused after a takeback. This slice has **no takeback UI**, so a shown card can never go stale this way. Section 8 covers this.
- **decision-009**: the only execution checks are pytest and, when frontend files change, `npm run build`.
- **coding-standards.md, TypeScript section**, applied as follows:
  - `strict`, no `any`. The response is `unknown` and gets narrowed.
  - One component per file, with the filename matching the component.
  - Props use named types.
  - Components stay presentational, with `fetch` in hooks or in the parent.
  - The code checks `res.ok` first and handles loading and error states.
  - The UI **never renders raw error objects or API payloads**, which is why the error messages in 2.4 are fixed strings.
  - Handlers are named `handleX`.
  - External imports come before local ones, and there are no unused imports.
- **testing-standards.md**: it is written for `backend/tests/` and pytest. It has no frontend rule. The principles carried over are one behavior per test, explicit expected values, no network (fetch is mocked), and no `sleep`. Q2 asks whether these may apply to a frontend test location.

## 2. Behavior (first slice)

### 2.1 Game wiring (prerequisite for a per-move button)

| Given | When | Then |
|---|---|---|
| App mounts | n/a | One `POST /api/games` (no body) is made. On 201 the board shows the returned `fen`, and the move list shows the placeholder `No moves yet.` |
| `POST /api/games` returns non-ok or the network fails | App mounts | The coach panel shows `Could not start a game.` The board does not accept moves. |
| A game exists and no move request is pending | The user drops a piece from `sourceSquare` to `targetSquare` | One `POST /api/games/{game_id}/moves` is sent with body `{"fen": <current fen>, "move": "<source><target>"}`, lower-case UCI, for example `"e2e4"`. |
| A pawn is dropped on the last rank | Drop | The UCI move gets `q` appended, for example `"e7e8q"`. **Default pending Q5.** |
| The move POST returns 201 `MoveOut` | n/a | The board position becomes `fen_after`, and a new row `{move_id}. {san}` is added to the move list with its own `Why?` button. |
| The move POST returns 400 or 409, or the network fails | n/a | The board keeps the previous fen, no row is added, and the panel shows `That move was not accepted.` The `detail` string is not shown. |
| A move POST is pending | The user drops another piece | The drop is ignored and no request is sent. |

The board's position always comes from the server's fen. No client-side chess rules are added and there is no new `chess.js` dependency. The `react-chessboard` v5 prop shape (`options={{ position, onPieceDrop, ... }}`) must be checked against the installed type definitions, and `npm run build` (`tsc -b`) enforces it.

### 2.2 "Why?" request

| Given | When | Then |
|---|---|---|
| The move list has a row for `move_id = k` | The user clicks that row's `Why?` | One `POST /api/coach/explain` with `Content-Type: application/json` and body exactly `{"game_id": <game_id>, "move_id": k}`. |
| An explain request is pending | n/a | **Every** `Why?` button is `disabled` (default pending Q6), and the coach panel shows `Thinking…` with `aria-busy="true"` on the card region. |
| The explain request settles with success or any error | n/a | Every `Why?` button is enabled again. |
| Explain returns 200 with all four string fields | n/a | The coach card shows the four values (2.3) under a heading naming the move, for example `Move 0: e4`. Any previous card or error is replaced. |
| Explain returns 200 but the body lacks a field or a field is not a string | n/a | Treated as an error with the generic message (2.4). |

### 2.3 Coach card (`CoachCard`, presentational)

- Props: `type CoachCardProps = { explanation: CoachExplanation }`, where `type CoachExplanation = { verdict: string; praise: string; concern: string; tip: string }`.
- It renders four labelled entries in this order: `Verdict`, `Praise`, `Concern`, `Tip`, each followed by its string as text (never as HTML). A `<dl>` with `<dt>`/`<dd>` is suggested.
- It renders only those four fields. Any extra keys in the response are dropped when the response is narrowed, before it reaches the card.

### 2.4 Error messages (fixed strings; `detail` is never rendered)

| Explain outcome | Message shown in the coach panel |
|---|---|
| 404 | `That move is no longer available.` |
| 503 | `The coach is unavailable right now. Try again.` |
| 422, any other non-ok, malformed 200 body, network error | `Could not explain this move.` |

The wording is planner-chosen. Q7 lets the human reword it before tests freeze it.

### 2.5 Existing "Analyze" button

The default is to **remove** the "Analyze" button and its `GET /api/analyze` call from `App.tsx`. Its unchecked `res.ok` and raw `alert` of a payload break the standards, and the coach panel replaces it. `backend/app/api/routes.py` is not touched. Q8 asks the human to confirm.

## 3. Contract the frontend consumes (no changes)

```
POST /api/games                    -> 201 {game_id: str, fen: str, history: MoveOut[]}
POST /api/games/{game_id}/moves    {fen: str, move: str}
                                   -> 201 MoveOut {move_id: int, move: str, san: str, fen_before: str, fen_after: str}
                                   -> 400 | 404 | 409 | 422, {detail: str}
POST /api/coach/explain            {game_id: str, move_id: int}
                                   -> 200 {verdict: str, praise: str, concern: str, tip: str}
                                   -> 404 | 422 | 503, {detail: str}
```

## 4. Mocks

- **`fetch`**: `vi.stubGlobal("fetch", vi.fn())`, routed by URL and method to canned `Response` objects. Pending requests use a deferred promise the test resolves by hand. There are no timers or `sleep`. There is no network access and no backend process.
- **`react-chessboard`**: `vi.mock("react-chessboard", ...)` with a stub component. It renders `data-testid="board"` with the current `position` as an attribute and exposes a test hook to call `onPieceDrop({ sourceSquare, targetSquare, piece })`. Drag-and-drop in jsdom is not exercised.
- **Stockfish / LLM**: not reached. The backend is fully mocked at the `fetch` boundary, so there is no `STOCKFISH_PATH` and no LLM key.

## 5. Acceptance criteria (test names)

These are **Vitest + @testing-library/react (jsdom)** tests. The tester uses each name verbatim as the `it(...)` title. Test location is pending Q2. The default is co-located `frontend/src/**/*.test.ts(x)`.

### 5.1 `frontend/src/api/coach.test.ts` (`explainMove(gameId, moveId)`)
- `test_explain_move_posts_game_id_and_move_id_as_json`
- `test_explain_move_returns_four_field_card_on_200`
- `test_explain_move_drops_extra_keys_from_200_body`
- `test_explain_move_rejects_200_body_missing_a_field`
- `test_explain_move_throws_with_status_on_non_ok`, `it.each` over 404, 422, 503, 500. Checks that `res.ok` is tested before the body is used as a card.

### 5.2 `frontend/src/api/games.test.ts`
- `test_create_game_posts_to_api_games_and_returns_id_and_fen`
- `test_post_move_sends_current_fen_and_uci_move`
- `test_post_move_throws_with_status_on_non_ok`, `it.each` over 400, 404, 409.

### 5.3 `frontend/src/components/CoachCard.test.tsx`
- `test_coach_card_renders_verdict_praise_concern_and_tip`. Uses the literal card `{"verdict": "Mistake — 150 CP lost.", "praise": "The idea is understandable", "concern": "Gives away a clear edge", "tip": "Consider d2d4 instead."}`, taken from coach-explain spec 5.3.
- `test_coach_card_labels_fields_in_order_verdict_praise_concern_tip`
- `test_coach_card_renders_values_as_text_not_html`. The value `"<b>x</b>"` must appear as literal text.

### 5.4 `frontend/src/components/MoveList.test.tsx`
- `test_move_list_shows_placeholder_when_empty`
- `test_move_list_renders_one_row_per_move_with_san`
- `test_move_list_renders_one_why_button_per_move`
- `test_why_button_calls_on_why_with_its_move_id`
- `test_why_buttons_disabled_when_explain_pending`

### 5.5 `frontend/src/App.test.tsx` (react-chessboard mocked, fetch stubbed)
- `test_app_creates_game_on_mount`
- `test_app_shows_error_when_game_creation_fails`
- `test_drop_posts_uci_move_with_current_fen`
- `test_pawn_drop_on_last_rank_appends_queen_promotion` (pending Q5)
- `test_accepted_move_updates_board_and_adds_row_with_why_button`
- `test_rejected_move_keeps_board_and_shows_fixed_message`, `it.each` over 400, 409, network error.
- `test_drop_ignored_while_move_request_pending`
- `test_why_click_posts_explain_with_game_id_and_move_id`
- `test_why_buttons_disabled_while_explain_pending`
- `test_loading_state_shown_while_explain_pending`
- `test_why_buttons_reenabled_after_explain_settles`, `it.each` over 200, 503, network error.
- `test_coach_card_shows_explain_response_for_clicked_move`
- `test_new_explain_response_replaces_previous_card`
- `test_explain_404_shows_fixed_message_not_detail`. The `detail` text must be absent from the DOM.
- `test_explain_503_shows_coach_unavailable_message`
- `test_explain_network_error_shows_generic_message`
- `test_analyze_button_removed` (pending Q8)

### 5.6 Build
- `npm run build` exits 0. This is `tsc -b` under strict and the Vite bundle. test_runner can run it today (`suite: "build"`).

### 5.7 Reviewer-only checks (not tests)
- No `any`. Responses are `unknown` and get narrowed. One component per file. `fetch` appears only in `src/api/*` and is called from hooks or `App`, never from `CoachCard` or `MoveList`. `res.ok` is checked before reading the body. No `detail` or raw payload is rendered. Handlers are `handleX`. External imports come first.
- No backend file changes, no new runtime dependency (no `chess.js`), and no LLM or cache code.

## 6. Verification: real vs. pending

| Check | Status under the current pipeline |
|---|---|
| Backend `/api/coach/explain` contract | **Real, already green.** `backend/tests/test_coach_api.py`, including `test_explain_returns_200_with_exactly_four_string_keys`. This slice adds no backend tests: the contract is unchanged, so a new backend test could not be red and would not test this slice. |
| `npm run build` (types + bundle) | **Real.** test_runner `suite: "build"` works today. It proves type-correctness against the `react-chessboard` v5 types, but no behavior. |
| All of 5.1 to 5.5 (UI behavior) | **Pending.** It needs Vitest, jsdom, Testing Library, a `test` script, and a role allowed to write frontend test files (Q1, Q2, Q3). Today test_runner's default frontend suite runs `npm test`, which fails because the script is missing. |
| G1 red proof | **Not possible today.** There is no runner for frontend tests, and backend tests cannot go red for this slice. Under routing-map section 2, "No red proof possible" leads to Human, STOP. |
| G2 green | Only the build half is real today. The test-file freeze check applies once frontend test files exist. |
| Manual check in a browser against a running backend | **Pending, human.** Plan line 89 end-to-end testing is out of scope. |

## 7. Files

All of these files are outside every role's current write scope (Q1, Q3).

**Modify (existing, tracked):**
- `frontend/src/App.tsx`: hold game state, compose the board, `MoveList` and `CoachCard`, and remove "Analyze" (Q8).
- `frontend/package.json`: add devDependencies `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, and the script `"test": "vitest run"`. Exact versions must match Vite ^8 and React ^19, and the human chooses them in Q2. The lockfile changes with them.
- `frontend/vite.config.ts` (add a `test: { environment: "jsdom", setupFiles: [...] }` block), **or** create a new `frontend/vitest.config.ts`. This is Q2.
- Possibly `frontend/tsconfig.app.json` / `tsconfig.node.json` for Vitest globals and types, if `tsc -b` picks up test files. Q2 covers this.

**Create (production):**
- `frontend/src/api/games.ts`: `createGame()` and `postMove(gameId, fen, move)`.
- `frontend/src/api/coach.ts`: `explainMove(gameId, moveId)`, the `CoachExplanation` type, and a narrowing guard.
- `frontend/src/hooks/useGame.ts`: game id, fen, history, pending-move flag, error.
- `frontend/src/hooks/useExplain.ts`: explain pending flag, current card and move label, error message.
- `frontend/src/components/MoveList.tsx`
- `frontend/src/components/CoachCard.tsx`

**Create (tests and setup):** the five test files in section 5 and `frontend/src/test/setup.ts` (jest-dom matchers).

**Do not touch:** everything under `backend/`, `frontend/src/main.tsx`, `ai_chess_coach_project_plan.md` (the Phase 6 boxes stay unticked because this is a partial slice), `.memory/`, `.claude/`, and `mcp/`.

## 8. Out of scope

- Takeback UI and stale-card handling after a takeback (decision-006/011 `move_id` reuse). Since no takeback is possible, it cannot happen in this slice.
- Phase 4 per-move analysis badges and tactical alerts. The plan line 88 claim that they are "already displayed" is not true today.
- Real LLM, explanation cache, client-side card caching (each click re-fetches), and retries.
- New game, reset, delete-game buttons, game-over UI, a promotion picker (beyond the Q5 default), board orientation, and the move-list styling and layout polish beyond "compact".
- End-to-end/browser tests (Playwright or similar) and the plan line 89 scenarios.
- Any backend change, including CORS (the Vite proxy covers dev).
- The ruff/lint question (decision-009) and `oxlint`. Lint is not a gate.
- Memory entries.

## 9. Open questions for the human (H1)

**Pipeline blockers. The run cannot proceed until these are answered:**

- **Q1 (blocking): implementer write scope.** Per `docs/routing-and-tool-grant-map.md` section 3, the implementer can only create new or untracked files under `backend/app/api/**` and `backend/app/services/**`. It cannot create any file under `frontend/` and cannot modify `App.tsx`, `package.json` or `vite.config.ts`. The prior lesson `b30da43d…` says to follow the spec and not edit existing files. Options:
  - (a) The human temporarily adds `frontend/src/**` (untracked) plus named one-time edits of `frontend/src/App.tsx`, `frontend/package.json` and the Vitest config to the implementer scope in `mcp/write_scopes.json`. Only a human may change this.
  - (b) The implementer creates only the new files and the human makes the `App.tsx` and config edits. This still needs (a) for `frontend/src/**` creation.
  - (c) Build this slice outside the orchestrated pipeline.
- **Q2 (blocking): frontend test framework and location.** There is no `test` script and no framework today. The proposal is Vitest + jsdom + Testing Library, co-located `*.test.ts(x)` under `frontend/src/`, `"test": "vitest run"`, and config either in `vite.config.ts` or a new `vitest.config.ts`. Please confirm or change:
  - the framework;
  - co-located files vs. a `frontend/tests/` directory (decision-002 chose a separate `tests/` dir for the backend);
  - pinned versions;
  - whether testing-standards.md applies to frontend tests;
  - who adds the devDependencies. This needs `npm install` with network access. test_runner supports `npm install` only when its `install` flag is set.
- **Q3 (blocking): tester write scope and red proof.** The tester may only write `backend/tests/**`, so it cannot write any test in section 5. Until a `test` script exists, test_runner can only run `npm run build` for the frontend, so **no red proof is possible** and the routing map sends the run to Human, STOP. Options:
  - (a) Add the frontend test location to the tester scope (untracked), and make the Q2 setup land **before** the red run, so red fails on assertions rather than only on missing modules (lesson `tdd-orchestration-pitfalls.md` chunk 2).
  - (b) Accept a build-only run, where every behavioral criterion is pending and only `npm run build` is real. That run has no G1.

**Product questions (the defaults are in the spec):**

- **Q4: slice boundary.** The minimal game wiring in 2.1 is in this slice because a per-move button needs `game_id` and `move_id`. Should it be split into slice 1a (game wiring) and slice 1b ("Why?" + card)?
- **Q5: promotion.** The default is to auto-promote to a queen (`q` appended). Alternatively, leave promotion out of this slice.
- **Q6: disable scope.** The default disables **all** `Why?` buttons while any explain request is pending, which avoids out-of-order cards. Plan line 88 says "disable the button". Should only the clicked button be disabled?
- **Q7: wording.** Confirm or reword the fixed strings in 2.1 and 2.4 (`No moves yet.`, `Could not start a game.`, `That move was not accepted.`, `Thinking…`, the three explain error messages, and the `Move {k}: {san}` heading) before the tests freeze them.
- **Q8: "Analyze" button.** Remove it (the default) or keep it, fixed to check `res.ok`?

## 10. Prior lessons consulted

| # | Tool and query | Result | Effect on the spec |
|---|---|---|---|
| 1 | `mcp__retrieval__retrieve`, `proj-lessons`, ceiling `internal`, "React component testing lessons", top_k 5 | `[]`, nothing found | No prior React lessons. The test approach in section 4 is planner-proposed and flagged in Q2. |
| 2 | `retrieve`, "Vite vitest frontend build test setup", top_k 5 | 4 keyword hits, **none about Vite or the frontend**: `uvicorn-app-logger.md` #1, `domain-errors-and-422-strings.md` #1, `tdd-orchestration-pitfalls.md` #0, #1 | `tdd-orchestration-pitfalls.md` #0/#1 (existing-file wiring is blocked for the implementer; an import-only red proves nothing) shaped Q1 and Q3. |
| 3 | `retrieve`, "chessboard UI react-chessboard testing", top_k 5 | `[]`, nothing found | No prior chessboard lessons. Mocking `react-chessboard` (section 4) is planner-proposed. |
| 4 | `retrieve`, "tdd orchestration pitfalls how to apply main.py wiring", top_k 5 | `tdd-orchestration-pitfalls.md` #2 (plan the human or coordinator step for existing-file edits up front; sha256 in red-proof; red on behavior, not imports), plus repeats of #0, `uvicorn-app-logger.md` #1, `domain-errors-and-422-strings.md` #1, `game-store-no-await.md` #2 | Section 7 names every existing-file edit up front, and Q1 asks for the human step. Q3(a) puts setup before red. |
| 5 | `retrieve`, "frontend TypeScript npm run build fetch Why button", top_k 5 | No frontend lessons. Hits: `domain-errors-and-422-strings.md` #1 (string `detail`, "simple, predictable messages"), `game-store-no-await.md` #2, `tdd-orchestration-pitfalls.md` #0/#1, `mcp-per-role-isolation.md` #0 | Error handling depends on status codes only. The standard forbids rendering payloads, so `detail` is not shown (2.4). |
| 6 | `mcp__storage__list_entries`, `proj-lessons` | 10 lesson entries. **None about React, Vite or chessboard UI.** Topics: LLM fallback adapters, mover-relative alerts, pawn-structure files, slider attacks, discovered attacks, TacticsError mapping, line-motif detectors, implementer-vs-spec edit conflict, sign-step walk, `chess.Board.attacks` | Only one was relevant and read (row 7). |
| 7 | `mcp__storage__read_entry`, `b30da43d-e193-4c42-b726-9873dca3e6f8` ("When the implementer prompt and the approved spec disagree on editing existing files, follow the spec and log the conflict") | The implementer creates only new files and leaves integration as a reported follow-up. | This is why the `App.tsx`/`package.json`/config edits are named explicitly as blocked (Q1) and not left to the implementer's judgement. |

No retrieval or storage call was refused. Entries not read, because their titles are backend tactics or LLM topics unrelated to this goal: `5826b872…`, `74a33722…`, `60362172…`, `2a76ae72…`, `10159e33…`, `ffef88f5…`, `20afe3b6…`, `c3dc9327…`, `7c1f4720…`.
