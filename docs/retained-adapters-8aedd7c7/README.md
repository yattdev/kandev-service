# N384 production-adapter compatibility result

Request `8aedd7c7-539e-43af-ae04-6f34afefd1df`. **BLOCKED: a complete preserving original-controller custody producer and production Store/journal/fence are not implemented or qualified.** The concrete source correction below is independently reviewed and committed; it is not presented as those missing adapters. No target operation or activation occurred.

## Changed completed-compaction objective

Root supplies that the original owner's compaction already completed:168595 bytes, version `5ef558ec-fd21-4f8f-9878-a258a7f8bee0`, SHA256 `19abcfd7f55d6d631ea2beecc2120babd544eb7860abe18d1241c8f6bf5b1b2c`. This was not refreshed here. Original-entry linkage and canonical full settlement remain UNKNOWN. Historical wakeup/FIFO/ack23619 evidence is history, not a current queue census or instruction to consume an entry.

The old c120 delivery/new-compaction acceptance checklist is superseded **for this incident**. Preserve the existing result; unknown linkage must never cause another reservation, delivery or compaction. The retained historical45c4/c120 evidence is unchanged. The supplied frozen pass2 README was verified byte-for-byte at11977 bytes/SHA256 `d87ba1a37655edbddbba56ca410615bcea8fbe6993a38a99838e34e78aaa9b41`.

## Actual source implementation

Source commit **7f742e03c88a163687123a889bb2a8be8745ac51**, parent **44b95676d70f8110546cbb1058d947181d9bf97c**, adds a server-owned `Snapshot.InstructionDisposition` guard. Only explicit `required` permits a new-instruction path. Completed linked/unlinked, unknown, invalid or unavailable history denies before Commit; post-Commit/post-claim changes or read failures stop delivery and retain an uncertain, lookup-only operation. No caller field or completion boolean was added; strict request parsing rejects such input.

The Store contract now explicitly requires instruction disposition in the authoritative revision/CAS and revalidation under the same writer/admission fence. It must describe the bound instruction's causal history, not queue presence, generic terminal state, plan length, body booleans or historical intent. The positive synthetic fixture explicitly supplies required so the no-delivery negatives have reachable side effects. Repeat UUIDs remain lookup-only. Reinspection is sampled detection, **not** a substitute for native custody or the normal-admission fence.

Persisted phase strings are unchanged; constants remove duplication. A revision helper preserves the previous boolean predicate while keeping normal complexity limits. No ordinary public queue/reconnect contract, API/tool registration, native RPC, schema, workflow writer or intake/startup policy was changed. This is an unregistered maintenance-core safety fix, not a live recovery or a completed production adapter.

The exact reviewed11-file manifest SHA256 is **dee0b26e7b78b66dfcfb43587877c6c66b19aac2d4756c200568903df04d6e9c** (sorted compact path-to-SHA256 JSON, no trailing LF). `reviewed-source-manifest.json`, `source-delta.patch` and `complete-source.patch` provide all hashes and exact zero-context deltas; apply review patches only with the appropriate source base and `git apply --unidiff-zero`, never as an activation recipe.

## Why the requested retained-runtime adapter cannot be certified

Distinct independent source review re-examined genuine existing mechanisms rather than treating host permissions as a blocker:

- RuntimeLease pins a runtime binding/epoch and detects retirement. It does not freeze the exact execution's prompt/accepted/cancel/reset/route and foreground/background registration admissions.
- Authenticated descriptor/native-journal readers supply exact delivery evidence; they do not produce a coherent full per-execution custody lease.
- BackgroundWorkSnapshot contains workloads/capture time. Per-item Revision is not a complete collection revision/coverage certificate. The Codex source reader releases its map lock before returning and can return the same empty result for healthy-empty and unavailable/mismatched states, while preserving a nonempty internal registration. The tests here exercise actual legacy source methods on private fixtures, not the target's provider or actual registrations.
- CloseAdmission is permanent teardown: it cancels owned lifetime work and invokes BeginStop. Calling it as a temporary lease would violate preservation.
- Retained-runtime adoption reconnects to an existing controller; it does not load new compiled handlers, reconstruct previously unobserved background admissions, or install a complete producer. No supported source mechanism was found for the needed preserving hot-code/state handover. A Python per-request module cannot activate newly compiled Go. Restart/recreate changes the retained process identity, and new-observer injection or actor replacement is forbidden.

Thus a **newly implemented compiled producer has no qualified activation path into this old actor under the unchanged contract**. Writing a registry class or adding a protocol response type would not make it a genuine original-controller coverage producer. Nor can a later observer certify complete prior registration coverage from a snapshot or sampled liveness. A safe unsupported result is not an implementation of the requested complete lease.

The historical deployed core/controller hashes are not a complete reproducible source/build/capability attestation. This request forbids target capability probes and process/descriptor reads, and none was done. We therefore do **not** claim that the unqueried real controller was proven to lack a particular endpoint. The proven incompatibility concerns the available new-code activation methods; existing retained support remains unqualified without authoritative matching provenance. `activation-supplement.md` records that distinction explicitly.

The production Store requires both genuine custody and a lawful causal disposition for the already-completed instruction. The real same-writer FIFO seam and canonical SQL reader remain available, but they do not supply either missing fact. Creating journal/fence tables or a callback that returns proof flags would not establish lawful workflow/full settlement. Queue presence cannot mint `not_required`. No partial writer, synthetic producer or another reader is relabeled as the requested production Store. A full writer/admission integration is therefore stopped at this incompatibility boundary rather than fabricated.

## Verification and review

**69 focused top-level tests /180 named observations pass under `-trimpath -race`:** maintenance core38/95, canonical real SQLite reader10/42, exact FIFO real SQLite seam13/31, existing fake-process-table probe limits4/4, legacy background source methods4/8. The prior61/152 remain covered; added cases cover completed linked/unlinked/unknown instruction history, post-commit/post-claim completion or failed readback, request-field rejection, repeat UUID no-replay and legacy collection ambiguity/admission limits. The inherited full-queue auto-merge failure remains separately recorded as a canonical-base failure; no full-queue green or PostgreSQL qualification is claimed.

The no-replay tests first fail in a private Go overlay with the new guards removed: the counterfactual returns DELIVERY_ACCEPTED for already-completed/unknown work. Corrected code stops without native dispatch. No old source checkout or live process was altered by that overlay. Authentication, custody, mutation Store/fence and native dispatch in core fixtures are still explicit fakes. Canonical/queue tests use real private SQLite domain methods. Background cases use private in-memory data/protocol only. Passing tests do not approve an actual producer, background completeness, current workflow cause or live acceptance.

Vet for the affected packages and final core, SQL guard, and normal pre-commit/commit-msg hooks pass without bypass. The first commit-hook attempt caught complexity/repeated-literal issues; the exact failure is retained and the fixes were independently re-reviewed. Cached validation tools and an owned temporary source dependency symlink were used; no tool/package installation or provider access occurred, and that symlink was removed. Source worktree is clean.

The distinct reviewer examined source/custody/Store-contract/normal-admission boundaries and found no remaining safety correction in the guard package. This is **not** independent approval of nonexistent production adapters or activation. Their exact scope/hash receipt is `independent-review.json`.

## Canonical base and still-required fixes

Both checkouts were inspected. Canonical `https://github.com/kdlbs/kandev.git` upstream/main was freshly fetched and verified at **f675a554a5b984cdb6d141c6e9f6a91e50d33694**, still the existing source worktree's merge base. The candidate preserves every earlier c120 engine, custody-copy/partial-acquire, canonical reader and FIFO transaction fix. The primary source checkout remains `cfd6bdf65ae6f631d7701c105791a099c0325cc3` with unrelated edits intact. Deployment documentation remains on main; no new worktree or personal-fork base was substituted.

`build-provenance-limits.json` distinguishes historical binary hashes from a source-complete deployed-pair manifest. The retired `.local-hotfix/README.md` explicitly describes historical overlays; it cannot certify the current pair. No newly reproducible all-hotfix binary superset or preserving rollback can honestly be supplied without that missing attestation and a qualified handover. Nothing was built for live replacement or replaced.

The separate Python lineage remains untouched: reported/previously observed operations25fdd24 includes1daf and earlier0297/d6e9/capture/history/lifecycle/image/volume controls. This request made no fresh installed/runtime read and does not claim one. The e880 source-only module candidate and877 work are unchanged. A module swap is neither proposed nor capable of activating the Go lease/Store code.

## Precise remaining owner action

The execution owner is the existing **Kandev orchestrator/lifecycle maintainer**. The smallest preserving action is to retain the old runtime, background registrations, original queue/history and completed result, and disposition this exact compatibility/provenance gap:

1. Establish from authoritative matching source/build/protocol provenance that the retained actor **already** has a compatible complete custody mechanism, or separately disposition a work-preserving alternative that changes the incompatible custody/birth premise. A prospective protocol for future controllers cannot retroactively supply the missing old-execution proof. This is not another approval of compaction, a request for an ordinary target probe, or authority to inject an observer.
2. With genuine custody and actual causal evidence, independently qualify the production same-writer Store/journal/admission fence against normal intake/startup, rollback/ambiguous commit and revocation/crash paths. For this already-completed objective it must reconcile existing canonical/linkage evidence **without new delivery**; unknown linkage stays unknown rather than fabricating a workflow cause.
3. Supply exact deployed-pair source/hotfix/build provenance and a preserving exposure/rollback contract before any separately bound activation. A conventional deployment, if ever separately admitted, must use kandev-safe-deploy and still resolve the retained-birth conflict; service health alone cannot qualify custody.

**No runnable preparation/acceptance command is qualified now.** After those substantive conditions and a separately bound operation, future acceptance must prove canonical full settlement and original-entry linkage of the already-completed result, then one supported complete current-plan read below200000 bytes. A missing link is a stop, never an instruction to resend the payload or recompact the plan.

No target probe, descriptor RPC, process/environment read, owner contact, message, reservation, delivery, plan read/write, queue/domain mutation, registration deletion, controller launch/reconnect/restart, installation or publication occurred. No credentials, APP_KEY, source product, staging/prod/Ansible, database/storage or background work was accessed. Historical45c4/c120 results remain unchanged. No live rollback is needed.
