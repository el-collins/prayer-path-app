# Phase 6 — AI-assisted and hybrid programme generation

Updated: 2026-12-10. Implemented; no live AI provider test is claimed.

## Implemented

- `Programme.generation_mode` now accepts `original`, `ai_assisted` or
  `hybrid` (was `original` only), plus an optional `topic` (rejected by
  validation if set alongside `original`). The Phase 5 plan/batch/day state
  machine is unchanged — generation mode only changes what
  `materialize_day` does with each day's plan.
- **The plan is always real, approved content.** `create_programme`'s
  selection logic (balanced/random, duplicate and shortage checks) did not
  change at all: it still picks real `source_prayer_points` into
  `programme_plan_prayers` regardless of mode. For `ai_assisted`/`hybrid`,
  those plan rows now serve as **grounding context** rather than final
  member-visible text — a `CheckConstraint` (`plan_always_original`) keeps
  the plan itself from ever holding anything but real source content.
- `materialize_day` decides per slot, via `is_ai_slot`: `ai_assisted` makes
  every slot AI-generated; `hybrid` alternates across the **whole
  programme's** slot sequence (not per day), so a hybrid programme with only
  one prayer per day still mixes original and AI content across days rather
  than defaulting to all-original. `original` is byte-for-byte the Phase 5
  behavior — an original-compilation programme never calls `get_generator`
  or requires AI configuration at all.
- A new adapter pair in `backend/app/services/generation/generator.py`
  mirrors Phase 3's extraction adapter pattern: `JsonHttpGenerator` (the same
  provider-neutral gateway contract, now with a `task` field so one gateway
  can route both `extract` and `generate_prayer_points` requests) and
  `OllamaGenerator` (self-hosted Ollama's native `/api/chat`, `x-api-key`
  header — the adapter wired up for `ollama.withhordanso.com` earlier this
  session). `get_generator(settings)` picks the adapter from the same
  `AI_PROVIDER`/`AI_MODEL`/`AI_API_KEY`/`AI_EXTRACTION_ENDPOINT` config
  Phase 3 already uses — one gateway, two capabilities, no new env vars.
- Each batched day's AI slots are generated in **one call** (not one call per
  prayer point), honoring PROJECT.md §12.5's "generate in batches." The model
  receives each slot's context point's text, scripture references and guide
  title, plus the programme's topic if set, and must return exactly one
  generated item per context item, in the same order.
- `validate_generation` enforces, before anything is stored: the right item
  count; no item is empty or a verbatim copy of its own context (the model
  must paraphrase, not quote); no two generated items in the same call are
  duplicates; and — since there is no local scripture corpus to check a
  reference against (unlike extraction, which checks literal page text) — a
  generated scripture reference is accepted **only if it already appears in
  that item's own context**, never independently verified. This is a
  documented limitation, not a real validation of scripture accuracy.
- Provenance and labeling: an AI-generated `ProgrammePrayer` row has
  `content_type="ai_generated"`, `source_point_id=NULL`,
  `context_source_point_id` pointing at the plan point it was generated
  from, and `ai_provider`/`ai_model`/`prompt_version` recorded. A
  `CheckConstraint` (`valid_prayer_provenance`) makes the two shapes
  (original-with-source, AI-with-context) mutually exclusive and mandatory —
  a row can never have both or neither. The member reader
  (`programme-reader.tsx`) now labels each prayer "Original source" or
  "AI-generated," changes "Source:" to "Inspired by:" for generated items,
  and hides the original-vs-display compare feature for them (it would
  otherwise misleadingly imply the generated text was extracted from that
  page).
- Best-effort usage tracking: `ProgrammeBatch.ai_usage` (JSON) accumulates
  token counts across a batch's days when the adapter reports them.
  `OllamaGenerator` captures `prompt_eval_count`/`eval_count` from Ollama's
  own response (as observed directly against `ollama.withhordanso.com`
  earlier this session); `JsonHttpGenerator` has no usage field in its
  strict response schema, so nothing is captured there yet — this partially,
  not fully, satisfies PROJECT.md §12.5's "track token usage."
- A `generation_jobs` table (PROJECT.md §13.3) was **not** added separately.
  `ProgrammeBatch` already is the durable job/lease/retry record Phase 5
  built; duplicating that as a second table would track the same lifecycle
  twice. Per-item provenance lives on `ProgrammePrayer` instead, which is
  finer-grained than a per-batch job row would be.
- `GET /programmes/limits` now also returns `ai_generation_available`
  (whether `AI_PROVIDER`/`AI_MODEL`/`AI_API_KEY`/`AI_EXTRACTION_ENDPOINT` are
  all set) so the client can grey out AI modes instead of letting a member
  create one that will only fail at batch time. If a member creates an
  `ai_assisted`/`hybrid` programme anyway while AI is unconfigured, creation
  still succeeds (mode is a valid enum value) and the **first batch fails
  cleanly** with the same generic, non-leaking message Phase 5 already uses
  for a down queue — consistent with "creation is idempotent, retry the
  batch" rather than rejecting at creation time.
- Member create screen (`programme-create.tsx`): a generation-mode picker
  (disabled for AI modes when `ai_generation_available` is false) and an
  optional topic field, with mode-specific explanatory copy before creation,
  per PROJECT.md §8.5.
- Migration `0007_ai_generation`: adds `programmes.topic` and its
  `valid_generation_mode` check; `programme_batches.ai_usage`;
  `programme_plan_prayers`' `plan_always_original` check; and on
  `programme_prayers`, makes `source_point_id`/`source_version` nullable and
  adds `context_source_point_id`, `ai_provider`, `ai_model`, `prompt_version`
  plus the two new check constraints. `downgrade()` reverses all of it.

## Scope boundary

- No live AI provider test is claimed, same caveat Phase 3 already carries
  for `json_http`. The `OllamaGenerator` request/response shape was designed
  against the real `curl` output captured earlier this session
  (`ollama.withhordanso.com`'s `/api/chat`), but generation itself was only
  exercised against a non-network stub adapter in tests.
- Hybrid's alternation (odd/even by overall slot index) is a deliberate,
  simple, reproducible choice, not a spec-mandated ratio — PROJECT.md §2.1.C
  only says "combines," not how.
- Regeneration/reshuffling of already-`ready` AI content (PROJECT.md §9.5)
  is not implemented, same boundary Phase 5 already documented for original
  content — only generation and retry of not-yet-`ready` days.
- Content moderation beyond `validate_generation`'s structural checks (no
  separate safety/toxicity layer) is not implemented. PROJECT.md §2.1.B asks
  for "an appropriate content review and safety layer before making
  generated content available"; here that is schema/grounding validation
  only, not a review queue or a moderation model call.

## Local verification

- Backend suite: **98 passed, 4 skipped** (same unchanged skip reasons:
  live PostgreSQL, Redis/worker integration ×2, OCR binaries). New coverage:
  `test_generation.py` (9 tests) unit-tests `validate_generation` and both
  adapters directly (request shape, header, response parsing, error-hiding,
  usage capture) without any network call; `test_programmes.py` gained AI
  integration tests via an injected `StubGenerator` — AI-assisted batches
  producing correctly labeled/provenanced content, hybrid's original/AI mix,
  a batch failing cleanly when AI is unconfigured, and a fabricated-reference
  response correctly failing the batch instead of being stored.
- Backend Ruff and mypy (37 source files) passed.
- `test_migrations.py` passed, including `test_all_migrations_match_model_metadata`,
  so migration `0007` exactly reproduces the new model metadata on SQLite —
  this does not verify the `ALTER TABLE` statements against live PostgreSQL.
- Shared API client TypeScript check passed; its test suite passed (**24
  tests**, including new cases for `ai_assisted`/topic creation, the
  `ai_generation_available` limits field, and an AI-generated prayer's
  provenance fields).
- `npm run typecheck` (admin/mobile/api-client/auth), `npm run build:admin`,
  `npm run build:pwa` and `npm test` all passed. `npm run lint` surfaces the
  same two pre-existing, unrelated findings already noted in Phase 5
  (`apps/mobile/metro.config.cjs`, `apps/mobile/tests/secure-storage.test.mjs`)
  — still not touched by this phase.

## Acceptance still required

- A real provider behind `AI_PROVIDER=ollama` or `json_http` has not been
  exercised end to end (create a programme, dispatch a real Celery batch,
  inspect the actual generated text/scripture handling). Docker Desktop's
  engine was not running this session, so the worker/PostgreSQL/Redis stack
  itself is also unverified for this phase, same as Phase 5.
- Device/browser acceptance of the new generation-mode picker, topic field
  and AI-generated labeling in the reader is unverified; only automated
  client tests ran.
- Real generated text has not been human-reviewed for tone, theological
  accuracy or safety — `validate_generation`'s checks are structural
  (count, duplication, verbatim-copy, reference grounding), not a content
  quality or safety review.
- `JsonHttpGenerator` usage/cost tracking is not implemented (see Scope
  boundary); if that gateway is the chosen provider, token/cost visibility
  stays Ollama-only until the gateway's own response contract is extended.
