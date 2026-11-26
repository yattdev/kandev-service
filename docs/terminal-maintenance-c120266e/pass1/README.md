# c120 escalation pass1: real queue writer qualification

Request `c120266e-5f09-424f-bde0-0257e5c3c672`. **Source work advanced; complete recovery remains BLOCKED.** This preserves the original c120 and historical45c4 results. No target probe, queue/state write, delivery, installation or restart occurred in this pass. No publication was attempted.

## Changed source result

The earlier core left reservation and domain atomicity entirely behind a synthetic Store interface. This pass implements a concrete backend-internal queue writer seam, `messagequeue.Service.WithExactOrdinaryHeadTransaction`. It is unregistered and has no public tool/API caller. It neither settles a turn nor dispatches a prompt by itself.

The seam requires the exact existing SQLite writer handle and task/session/incarnation. It holds normal queue admission and repository/session guards, validates active task, transfer, auto-run, edit and send-now state, and checks the exact ordinary FIFO head, original position and full dispatch-input hash. It never skips or cleans a stale head. It creates the ordinary durable pending-dispatch claim and removes only that original row. Bounded domain SQL then runs on the same writer transaction. Callback error, failed deferred constraint or panic rolls back together. Queue/claim/policy fingerprints reject callback mutation of the preserved session FIFO, claim set or queue policy. Missing dispatch schema denies rather than installing schema during the operation. Other drivers are explicitly unqualified.

The callback receives metadata and the transaction, not prompt/attachment content. Trusted lifecycle integration must still hold exact authenticated custody, cancel/reset/route and task admission guards; verify the canonical terminal and orphan; create legitimate workflow proof from this actual reservation; and journal an admission fence atomically. A successful seam call is not proof of canonical full settlement, native acceptance or permission to dispatch. Existing ordinary reserve/dispatch paths are unchanged.

## Timestamp qualification

An added real SQLite test found that the inherited edit-lease SQL text comparison can misorder a future expiry with a non-UTC offset. The new seam now parses the exact lease expiry as an instant. It rejects malformed/zero parsed timestamps, denies a still-active lease, permits a truly expired lease, and leaves the registration intact. Explicit offsets make these cases independent of the test host timezone. The correction applies only to this new seam, without changing legacy queue policy.

## Tests and their limits

- **13 focused tests,31 including named subcases, pass with the race detector** against real private SQLite files and the actual queue repository/service. Tests cover durable original-claim/domain commit; callback/deferred-commit/panic rollback; tampered tail, claim and policy; wrong task/session/incarnation/head/hash/position; no tail bypass or duplicate consumption; same-writer/SQLite-only enforcement; no schema installation; archive/auto-run/reserved/attempted denial; local/durable edit leases and timestamp qualification.
- The domain callback uses synthetic marker/audit tables. These tests do not establish actual canonical settlement, native custody, workflow authority or original-owner acceptance. The prior engine's28 tests/59 named cases remain synthetic trusted-adapter qualification. Focused existing reservation/transfer/stale-claim guards also passed.
- `go vet` passes for both changed queue and maintenance-core packages. Normal repository commit hooks are used without bypass. Exact commit/hook receipts accompany this directory.
- **The complete queue package is not green.** Its existing `TestAutoSortMergeDurableLeaseBlocksChosenTarget/sqlite` fails at `repository_auto_sort_merge_test.go:72`: expected `ErrQueueFull`, got nil. Exporting the verified canonical base `f675a554a5b984cdb6d141c6e9f6a91e50d33694` to a private source fixture reproduces that same failure without any candidate files. The test was neither skipped nor weakened; the failing run and baseline reproduction are retained. PostgreSQL cases were not qualified because no private PostgreSQL fixture is configured. The new seam rejects that driver before mutation.

## Remaining exact maintainer dependency

The shared writer closes a real part of the adapter gap; it does not complete production Store, auth, custody or delivery adapters. The existing **Kandev orchestrator/lifecycle maintainer** must qualify these together:

1. Genuine authenticated custody from the original retained controller, including original birth, foreground/accepted/cancel/reset/route ownership and complete, versioned background/unregistered-work coverage under a lease. Existing snapshot data has only workloads/captured_at; per-item revisions and discovery capabilities do not establish collection completeness or a freeze. The native list can return empty/nil on closed/unavailable/mismatched context. No current detached-work absence is established. Adding asserted booleans to source cannot retroactively instrument the retained runtime.
2. Production canonical Store integration using the new shared transaction: exact domain CAS, legitimate actual-reservation workflow outcome, only the proven orphan closure, canonical full settlement, immutable operation audit and durable admission fence honored by normal admissions/startup recovery. The seam alone cannot safely replace that fence or justify a workflow receipt. Unknown commit/provider outcomes must retain the journal and never auto-requeue or resend.
3. Independent semantic/integration review and preserving compiled-core/controller exposure. Hooks and these local tests are not independent reviewer approval. No preserving handover into the retained controller is qualified; ordinary recreation changes its original birth identity. The deployed core's complete source/build provenance must be attested before replacement. Broker operations d6e9/0297 and all unrelated controls remain outside this patch and were not replaced.

This is not a Support host-permission blocker or renewed approval of compaction. Additional host access does not supply a missing runtime custody protocol or make a synthetic domain callback canonical. A source-only public endpoint backed by asserted proof would widen authority, so none is registered. The current request reserves activation and cannot make the unchanged retained runtime implement a new lease by editing source.

## Frozen future operation and rollback

The exact incident IDs remain in the parent evidence's intentionally invalid preparation template; no prefixes, fresh operation ID or current hashes are fabricated. The full source activation contract is copied here. Its prerequisites remain unsatisfied; **there is no executable owner command to issue now**.

After reviewed custody/domain/exposure qualification, Root may separately bind one exact original-entry operation. Require canonical fully_settled_at and exact terminal binding, completed effect and legitimate workflow proof; only the proved orphan closed; one durable original-entry consumption/delivery; one linked original-session compaction receipt; one supported complete current-plan read strictly below200000 bytes; original task/session/profile/cwd/source, queue tail and background registrations preserved. Do not send a replacement prompt or use reconnect as settlement.

Before commit, a failed predicate aborts the whole writer transaction. After uncertain commit or dispatch, preserve the immutable operation journal/fence; no blind inverse, resend or requeue. A future adapter must resolve operation identity and native acceptance before any continuation. Rollback of installed code must retain compatible committed journal/fence semantics; no live rollback was needed or performed.

Source patches, exact hashes and test transcripts below are local review artifacts. Existing deployment/source user work is preserved. Installed hashes in the parent directory are the prior read-only preparation snapshot, not a fresh readback claim this pass. Source additions do not establish a reproducible installed hotfix superset.

Source head **62273d775c5681702af48f8b87ff843dae890a18**, based on verified canonical **f675a554a5b984cdb6d141c6e9f6a91e50d33694**. Escalation commits:

- `25c95df7246ac220cba149e709a72be88686660f feat: add exact FIFO shared-writer transaction seam`
- `bf7bbe0b6225149b74b6d2140b7ea8c7e0b30d17 fix: qualify exact queue lease timestamps as instants`
- `62273d775c5681702af48f8b87ff843dae890a18 docs: distinguish ambiguous transaction outcomes`

`complete-source.patch` applies cleanly to the private canonical source fixture. `escalation-source.patch` is the delta after the initial8b candidate. Normal hooks passed for all three commits without bypass. The candidate worktree is clean; the temporary tooling symlink was removed without touching its target.

The escalation delta uses zero context (`git apply --unidiff-zero`); the complete candidate uses normal context and passed the canonical fixture check. Failed test transcripts are JSON-escaped byte-preserving captures with independent raw SHA256/length, avoiding changes to their original whitespace. Decode `raw_utf8` as UTF-8 to reproduce each original transcript.
