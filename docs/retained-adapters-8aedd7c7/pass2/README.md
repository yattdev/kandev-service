# N384 final escalation — ordinary SQL admission component

Request `8aedd7c7-539e-43af-ae04-6f34afefd1df`, escalation pass2. **BLOCKED for the complete retained-runtime reconciliation route. SOURCE_COMPONENT_QUALIFIED for the bounded ordinary SQL admission extension; NOT_INSTALLED; no preparation or acceptance command admitted.** This result preserves the already-completed compaction and all prior incident history.

## Concrete source progress

Source commit **ab0d1c1c49eeb628813371767d6339df7bac93ba**, parent `6fdb7487743385495f6fa2a314ae1807729db900`, extends the existing real queue-side fence into normal task-repository admissions:

- `messagequeue.GuardMaintenanceAdmissionTx` reuses the original fence predicate under the caller's existing SQL transaction. It never supplies authority, custody, canonical proof, a reservation or a release. The original queue call sites reuse that same predicate.
- All four ordinary turn-creation paths, including conversation receipts and workflow-step stamping, pass through `insertTurnRow` with a real `*sqlx.Tx`. Its guard precedes manual-creation bookkeeping, the turn insert and session activity update. `CreateTurnWithStepStamp` uses the equivalent `BeginTxx` wrapper so this path retains the original transaction.
- `PrepareAgentDeliverySubmission` now checks the fence before either a new row or the matching-existing admission result. The real orchestrator ignores that creation boolean and can advance the existing record, so this method cannot be treated as a historical lookup. Actual `GetAgentDeliverySubmission` remains available.
- Transitions toward `Prepared`, `Accepted` and `Dispatching` check the same fence using the record's stored session inside the writer transaction. Existing completion, cancellation, interruption/uncertainty, projection and receipt handling remain outside this new-admission guard. The shared session/conversation lock was deliberately not broadened into a blanket denial of existing work.

The exact five-file reviewed manifest is **`5dd7d11cbe80a675e8026a60dba5507615508af90fc2ee8237815a2a3a8057fa`** (sorted compact path-to-SHA256 JSON, no LF). There is no new schema, API/tool registration, native RPC, release, dispatch or compaction operation. Legacy compositions before queue initialization retain their existing behavior; other SQL errors propagate. The admitted maintenance writer remains SQLite-only; PostgreSQL maintenance is not qualified.

This closes actual source bypasses beyond the prior queue-only component. It is **not** a complete prompt/runtime/startup fence or production reconciliation Store.

## Verification and distinct review

**108 focused tests /268 named observations pass under race detection**, retaining all prior80/208 (including61/152). The new component contributes5/11; additional ordinary-turn and managed-input regressions contribute23/49. Persistence conformance passes12/314 with47 skips, including PostgreSQL without a DSN. Vet, SQL guard and normal mandatory source commit hooks pass without bypass. Exact commands, raw-log hashes/paths, named observations and prior-case superset comparison are recorded locally.

The new private cases use the real queue maintenance transaction/schema and the real task repository, rather than inserting a fake fence or mocking the methods under test. They demonstrate four reachable ordinary turn admissions becoming denied with canonical rows unchanged, matching and new submission admission denial, denied dispatch-state advancement, preserved history/uncertainty/completion, unrelated-session admission, malformed-storage errors, and a concurrent normal admission observing the committed fence or successful maintenance rollback.

Raw non-JSON failure logs are stored losslessly inside JSON strings with original byte counts and SHA256. The original behavior-red log reproduces the four turn bypasses and prepared-submission reuse. After those first guards, a second red log reproduces the remaining transition bypass. Initial fixture mistakes (missing queue recovery schema and a nil synthetic payload) remain recorded as fixture failures, not product failures or passing evidence. The fixture setup now uses the normal queue recovery schema initialization and a nonnil synthetic prompt; no assertion was relaxed.

Distinct reviewer `/root/review_e880` inspected the five exact files, transaction boundaries, real caller behavior, historical reads, terminal/uncertainty preservation, and tests. Component-only review passed. It is independent source/hash review, **not independent execution of the test suite**. Separate reviewer `/root/binding_producer_70dc` audited original-controller capability and fresh canonical source. Neither review approves the missing complete route or actual target acceptance.

The prior canonical-base full-queue failure remains separately recorded as `TestAutoSortMergeDurableLeaseBlocksChosenTarget/sqlite` on `f675a554…`. It is not relabeled as green, newly reproduced on today's upstream, or a maintenance success. PostgreSQL and live runtime qualification remain absent. No actual process probe was run: inherited probe-limit tests use fake tables/readers only.

## Remaining source boundaries

The independent integration audit identifies exact paths outside this component:

- A fence committed after queue-claim enumeration can still conservatively abort the existing startup recovery loop. The queue lists preserve fenced claims, but full startup control flow is not qualified.
- Startup unknown-outcome recovery-block writes and clarification/unpublished-turn recovery do not all participate in this fence. A pre-loop SELECT would leave a race; they need appropriate transaction-local domain integration and custody, not a new boolean.
- Native stream turn projection intentionally records already-received evidence through a separate path. Treating it as new-prompt admission would suppress legitimate completion/recovery evidence. Already-admitted provider RPCs also remain beyond this SQL gate.
- The existing terminalmaintenance Store interface reserves the FIFO head and dispatches. Its no-replay guard correctly rejects completed or unknown instruction history. That interface cannot become a safe writer for this incident merely by implementing its methods: this incident needs a distinct **no-reservation/no-delivery** causal-link and canonical-settlement reconciliation. Queue presence, a reported plan size or an asserted completion flag cannot supply its workflow proof.

No partial phase writer, synthetic observer or permissive callback is relabeled as a production custody/Store adapter. Unknown original-entry linkage remains UNKNOWN.

## Exact retained-controller compatibility disposition

The source audit distinguishes existing useful fences from the required lease:

1. `RuntimeLease` pins one authenticated shared runtime binding/epoch/birth and detects retirement. It does not hold execution-level foreground/background admissions.
2. `process.Manager.CloseAdmission` is permanent teardown: it cancels lifetime work and invokes Runner/Shell stopping. There is no preserving release/reopen counterpart. Its managed-process registry does not cover every provider-created detached workload.
3. Backend reset/prompt locks serialize backend operations, not provider registration admission. Codex background snapshots copy observed maps, release the mutex and return workloads/time. Missing/unavailable/wrong-session can resemble healthy-empty, and the response has no complete collection revision, coverage certificate or held custody.
4. OpenCode plugin admission is a genuine bounded fence for one plugin observation and its durable commit. It is not complete execution/background custody and does not cover this original execution.
5. Retained adoption reconnects to existing compiled code. The per-request Python loader cannot add Go code to that controller. Recreating/replacing the controller changes the pinned birth; injecting a later observer cannot reconstruct unknown earlier registration admissions. Those are incompatibilities of the available new-code activation methods, **not proof that the unqueried deployed binary lacks a particular endpoint**.

The authoritative missing input is matching retained core/controller **source/build/protocol provenance demonstrating a compatible mechanism already present from original execution admission**. Historical binary SHA256 values alone do not establish it. No target descriptor, process, environment or capability probe was authorized or performed. Source-only preparation cannot certify the old actor by inventing new registration coverage.

The existing **Kandev orchestrator/lifecycle maintainer** owns this disposition. If no compatible pre-existing mechanism can be established, the smallest preserving alternative must separately address the incompatible original-birth/historical-coverage premise while retaining actual work. Another root script, reconnect, sampled process list, background snapshot or prospective registry is not a qualified substitution. No renewed approval of compaction is requested.

## Canonical provenance and preserved hotfixes

Both checkouts were inspected. The existing isolated candidate keeps canonical base `f675a554a5b984cdb6d141c6e9f6a91e50d33694` and every c120/N384 source correction. Canonical `https://github.com/kdlbs/kandev.git` was freshly fetched without owner credentials and pinned for this audit at **`735a07998744ab2a697a56acd36dc49c17d0300d`**. No new worktree, rebase, fork-base substitution or source replacement was performed. A concurrently advancing remote-tracking ref does not change this recorded reviewed revision.

Unlike the earlier f675→da549 comparison, this canonical revision changes relevant files. The fresh audit covers its new ACPv2 background projection, command/update concurrency, lifecycle configuration preservation, cancelled-terminal convergence, stopped-worktree cancellation/resumption, failure attribution and absent-queue-schema deletion handling. These do not introduce the required reversible complete custody contract. The principal RuntimeLease, BackgroundWorkSnapshot, Codex snapshot and bounded OpenCode fence remain unchanged. `canonical-source-audit.json` records scope and hashes. No claim of no relevant upstream changes is made for735.

The primary source checkout and unrelated user files remain preserved. The Python operations lineage, including1daf/0297/d6e9/capture/history/lifecycle/image/volume and e880, is untouched. N385 native integration/source broker work is also untouched. Source hashes and historical installed pins are distinguished in `preservation.json`; there is no fresh installed/runtime read in this pass.

No current complete core/controller source/build/hotfix attestation, all-hotfix replacement build or preserving rollback is certified. The retired `.local-hotfix` history is not current deployed-pair attestation. The new source component cannot be activated by a module swap. Rollback to code that ignores a committed durable fence would be unsafe; no live rollback or installation is attempted.

## Finite continuation boundary

`future-contract.json` contains preparation dependencies, **not a runnable live operation**. First establish authoritative matching retained-controller capability/provenance or disposition the incompatible birth/coverage premise. Then qualify the genuine custody producer, completed-instruction causal Store, immutable phase journal and all normal/startup admission paths together, including revocation, crash and ambiguous commit. Only a separately Root-bound preserving activation may follow a concrete independently reviewed recipe and full hotfix provenance. Conventional deployment, if ever admitted later, must use `kandev-safe-deploy`; health alone cannot qualify custody.

Root's supplied completed result remains168595 bytes, version `5ef558ec-fd21-4f8f-9878-a258a7f8bee0`, SHA256 `19abcfd7f55d6d631ea2beecc2120babd544eb7860abe18d1241c8f6bf5b1b2c`. This pass made no fresh target observation. Future acceptance must prove original-entry causal linkage and canonical **full settlement** of that existing result, followed by one supported complete current-plan read below200000 bytes. Missing linkage is a stop, never permission to reserve, redeliver or recompact.

No target access, messages, task/state/queue mutation, reservation, delivery, compaction, registration change, process/descriptor/environment read, recipient launch/reconnect/restart, database/runtime/provider operation, production installation, activation or publication occurred. Private synthetic SQLite tests are the only database operations. Historical45c4/c120 and prior N384 results remain intact.
