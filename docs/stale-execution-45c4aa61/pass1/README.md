# Escalation audit: native delivery proven; canonical settlement still held

Request `45c4aa61-ca64-4469-be35-2f081b54918e`, automatic escalation pass1. **The first pass's native-read uncertainty is removed. Live recovery remains BLOCKED on a separately bound canonical-bookkeeping operation.** This remains diagnosis/source/private-fixture work: no target write, message, interrupt, launch, restart, profile/caller change, queue drain, implementation installation or provider action occurred.

## Correction to the first pass

The original descriptor scan ran as container root and suppressed individual readlink permission errors. Its empty result did not prove no matching journal. Container root lacks the relevant process-read capability here. A reviewed host sudo read required a password; read-only daemon archive attempts could not expose the live proc executable paths. No credential was supplied, extracted or changed, no process was entered or controlled, and no new privilege was granted to an agent.

The same exact nonsecret diagnostic under existing application UID1000 succeeded, with **zero descriptor read errors**. This is a Support diagnostic process, not adoption of the target's task/session identity. It verified both running executable inodes:

- Backend162 birth175393683: SHA256 `6d234280b9f0b757e6a2f12ab7d1708ba79cb3440faed9f0e28a1e6db855bf8b`.
- Agentctl359 birth175394246: SHA256 `933d38c1551698c7bd761710d91d00dd2c30f2adaf992858a771609435aa0917`.

Controller fd296 identifies `/data/agentctl-journals/713ffaf0-0a21-41bc-a3f6-6bfd023b102c/delivery.bbolt`. The earlier `/data/data` journal-root assumption was wrong; the SQLite database directory is not the journal root. These findings supersede the earlier absence-of-match result. Support host permissions/authentication are no longer the diagnostic blocker.

## Native persisted ownership observed without credentials

The exact journal is a broker-owned regular 0600 file, UID1000, nlink1, 1048576 bytes. Its owner marker and the controller birth/fd inode are verified before and after the observation. The Support-only reader opens the original O_RDONLY/O_NOFOLLOW. It creates a sealed anonymous-memory snapshot, rejects source stat/header changes, checks bbolt structure, and opens only that private snapshot with bbolt ReadOnly. It does not take over the producer's lock, upgrade the journal, write a disk snapshot, export payloads or call any delivery/acknowledgement endpoint. The private diagnostic executable was hash-pinned, used in a self-cleaning Support scratch directory, and never installed.

At `2026-11-26T04:02:47.618070286Z`, native journal v2 transaction40937 proves:

- Session `713ffaf0-0a21-41bc-a3f6-6bfd023b102c`, incarnation `c7e81a06-157e-4ec6-a169-11e92c223eb1`, harness generation2, stream `c7e81a06-157e-4ec6-a169-11e92c223eb1:g2`.
- Exact submission `prompt:internal:4c07f7a7-319c-4b06-bcb4-48fe9f749cba` is **completed**, terminal-event flag true, terminal sequence23619, updated `2026-11-25T23:35:44.111126596Z`.
- Stream high-water23619 equals acknowledged23619; first retained23620. Event bodies have already been acknowledged/pruned; no terminal payload or last-event body was reconstructed.
- Zero unresolved submissions under the source recovery rules. Historical counts include one interrupted_unknown record; the rule honors its recorded retirement rather than converting an unknown outcome into success.
- Snapshot SHA256 `89ad927c8a842c16e0a4bd6f18548e376b07db90fcb68668b868b6e0315511d6`; source remained stable across the bounded read.

This is authoritative persisted delivery metadata at one instant, **not** an authenticated in-memory runtime snapshot or proof that detached host work is absent. The original birth-verified provider tree, including Codex548829 and its retained code-mode helper559434, remains alive. Sleeping process state is not used to establish quiescence. All processes/background registrations are preserved.

## Canonical backend fence, separately verified

Exact-target read-only backend metadata at `04:08:27Z`/`04:09:51Z` shows:

- Canonical submission state/outcome completed, same native submission/incarnation/generation.
- `fully_settled_at` remains NULL; terminal stream/sequence/turn binding remains empty/0.
- Exact sequence23619 terminal effect is `agent_delivery.terminal_settlement`, state **block_resolved**, completed_at NULL, captured turn `dc06a11e-7895-42c2-8ff1-dcce491b1324`, outcome completed.
- No matching `workflow.on_turn_complete:dc06…` outcome proof exists for this exact session. This is missing proof, not authority to manufacture one or advance a workflow.
- Wakeup turn `1ec7817c-eba7-49db-b92e-bbe9d151f718` remains open; the earlier captured turn was already completed. The original source-matched `CAPTURED_TURN_SUPERSEDED` error remains the observed completion rejection.
- Compaction queue entry `bf551a7f-1ff0-4729-a334-10f4a0af3b07` remains position121, queued `02:15:39.692377416Z`. Root sender identity, incarnation, Auto-run true and send-now generation7 are unchanged. The session remains RUNNING while executor `cd570b33-e004-42cd-b42a-b6d2ea126f78` remains ready. No pending move for this exact target was observed.

Consequently, “native prompt completed” and “canonical terminal fully settled” are different facts. Neither a raw RUNNING→WAITING rewrite nor closing a turn alone is a qualified repair.

## Existing supported source boundaries

Both checkouts were re-inspected; unrelated files remain preserved. Source analysis is tied to the previously remotely verified official v0.101.0 source commit `3c2f7e98689aab4e7bc97ece277c4f5abe04e951`. The observed running binary hashes match the installed pair. That does not by itself establish an independent build attestation for the release source.

The source supplies preserving domain primitives, but not a public Root operation that bypasses these fences:

- `verifyExpectedTurnOwnership` protects the wakeup successor from an older captured completion.
- `RetrySessionDelivery`/`session.recover` action `retry_connection` can reconcile delivery; it is not certified to fix this case. Its initial settled-state convergence requires no open turn, and its terminal settlement still needs exact workflow-outcome proof. Ordinary resume/fresh-start may take launch paths and is not the preserving remedy.
- `CompleteAgentDeliveryTerminalSettlement` cannot mark fully_settled until an exact completed workflow outcome (`applied`, `no_automatic_transition` or `not_required`) matches all terminal identities. No such proof was observed.
- `deliverySessionStateRuntimeIdle` additionally requires the same live ready execution, no initial dispatch pending, and **no open turn**. The observed wakeup turn fails that guard.
- `CorrectSettledAgentDeliverySessionState` rechecks canonical terminal, generation, projection, archive, turn and successor evidence transactionally. Preserve it; do not replace it with SQL.
- Existing incarnation-bound FIFO drain is available only after the session is genuinely promptable. A drain, Auto-run toggle or duplicate message does not repair these preceding fences.

Eleven private journal-reader tests passed (owner/stream/event mismatch, nonterminal and unproven outcomes, private-field exclusion, stable/sealed snapshot, concurrent change, symlink rejection and honoring the ordinary writer lock). Seven tests run selected real convergence methods with dependency fakes, confirming the open-turn, changed owner, not-ready, pending-dispatch and uncertainty guards. Together with the first pass's six captured-turn cases, there are24 focused source/private cases. These are not an installed repair or actual owner acceptance.

## Exact missing authority and finite next action

**Existing owner:** Kandev orchestrator/lifecycle maintainer. **Missing scope:** one explicitly bound canonical bookkeeping reconciliation for this terminal/open-wakeup pair, optionally followed by delivery of the one existing compaction entry. There is no remaining need to ask the Human to relay logs, approve compaction again or choose another profile. This request explicitly forbids the live mutations needed for recovery.

The follow-up must first refresh exact primary/profile/execution/birth/incarnation/generation, native submission/high-water/acknowledgement and canonical effect/open-turn/queue identity. Under existing session/turn/delivery/cancel/reset/successor guards, stop if any evidence changed or a new accepted prompt/work owner exists. Preserve all background registrations and the retained runtime.

Only with that proof may a qualified operation settle **only** the identified orphan wakeup turn; establish the exact old terminal's legitimate **no-move** workflow disposition from the existing authorized metadata-only/workflow contract; finish that same terminal effect through existing idempotent settlement; and use the existing guarded state convergence. Do not fabricate an outcome, replay an old agent-ready/completion event, invoke workflow promotion, sweep another turn, mutate SQL directly or change a guard. If the no-move disposition or operator exposure is unavailable, return that precise dependency; do not force progress.

Root may then separately bind delivery of **the existing entry bf551… once**, using the original session/profile/runtime and unchanged incarnation. No second prompt, actor, host/source/deploy/Ansible operation, automatic retry or replay is permitted. A combined bookkeeping+delivery scope must explicitly name that effect; diagnosis scope does not authorize it.

Finite Root acceptance after such qualification: one native original-session receipt tied to the consumed entry/new compaction turn; one bounded supported plan read checking compaction and retained facts; exact entry consumed once with no unrelated queue/lane/task/resource change. A matching runtime/journal/canonical-settlement receipt must accompany it. No acceptance command is certified now because the live reconciliation has not been authorized, exposed or performed.

No target plan/source, staging/prod checkout, dirty role, local commit, APP_KEY, database content, storage or deployment artifact was accessed or mutated. No implementation, service or module was installed. Evidence is committed locally only; the prior external-publication rejection is respected and no push was retried.
