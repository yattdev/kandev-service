# N471: isolated DRAFT compatibility candidate and precise stopped branch

Request `1a733769-a934-4553-9b25-1eff02354139`. Base
`3f1a8ca4cbb0fdc58c84198a42facd88f8559504`. New code lives only under
`candidates/android-compat-n471/`; tests are
`tests/test-android-compat-n471.py`. The previous Android candidate, policy,
input lock, replay, tests, common worker, VM/auth/guard and live installation
are unchanged. There is no network, SDK, engine, image, material normalization,
guest filesystem generation or deployment operation.

**DRAFT / PARTIAL / native execution UNADMITTED.** This is a reviewable inert
source candidate, not an effective7.5GiB/6GiB profile. The existing7GiB/2GiB,
256MiB and VM paths remain byte-identical. All CLI entry points refuse. There
is no listener, installed dispatch, engine client, SDK command or native
admission binding. A remains marker-only; B is rejected/deferred.

## Implemented source surface

| Requested boundary | Implemented code / regression evidence |
|---|---|
| A-only v2 immutable draft | `contract.py` requires exact version/state/action/profile/semantics, fixed source-key closure, selected SDK hashes, distinct marker hash and `initial_userdata=absent`. Unknown/B/mixed2GiB/6GiB/7GiB profile fields, duplicate keys, bool counters, null pins and caller-added grant/path fields reject. `provision_review` always refuses actual provisioning even for a fully filled review fixture. No actual-material verification/build function is claimed. |
| Closed no-app dispatch | `candidate.dispatch` takes only the literal compatibility action and source-manifest selector. It uses the existing parent's `valid()` twice and path verifier; changed original owner rejects. It never reserves, creates or copies: the code-owned missing-native-boundary call always raises. No caller JSON/hash/boolean/provider argument can turn it into an admission path. |
| New32MiB serialized pipeline | `pipeline.py` caps exactly one APK/hash/owner before encoding, decoding and existing manifest re-admission/copy. It reuses the unchanged real worker and real v2 JSON identity helper, then enforces archive/APK limits, exact framing and streamed receive. Tests use actual own-temp worker manifests/PAX copy, including32MiB success and32MiB+1 rejection before copy, control inode/byte/ancestor drift and zero/two/hash mismatches. No worker/legacy256MiB limit is changed. |
| Separate resource quantities | `accounting.py` checks code-owned capacity sum plus external bucket under strict8GiB; separate logical per-artifact caps, total simultaneous image logical cap12GiB, block-aligned allocated counters and768MiB writable/64MiB external buckets. Every raw/QCOW/final handle stays charged. Dense or three-copy cases reject. Logical and allocated counters are not summed as one quantity. Missing either never defaults. |
| Joint resources / free space | Review validators require all four disjoint plane identities (OCI/controller/producer/transport), summed RAM/swap/PID/CPU, tmpfs+guest inclusion and fresh timestamps. Free review records require available blocks, free blocks, geometry, identity/epoch, age<=100ms, rounding and early-write reserve/race checks. OCI-only, capacity-only, missing, stale and changed samples reject. These samples are not trusted kernel collectors. |
| Exact disposition mechanics | `Producer` uses an actual authored-child Popen and original pidfd; cached return code alone cannot prove exit. `SealedArchive` opens owned0700 directory and regular0600 single-link archive using nofollow/CLOEXEC FDs, verifies full hash and stable stat identity, requires successful stopped producer, rechecks FD/name/parent identity, unlinks only `source.tar` relative to that directory and verifies unlink/absence. Tests exercise real own child exit/cancel, FD flags, changed mode/inode/symlink and running/boolean producer refusals. |
| No fake ledger discharge | `AllocationLedger.acknowledge_disposition` refuses because the authenticated FD/producer/job-directory-to-ledger binding is absent. Mechanical unlink returns review-only and cannot clear the ledger or grant SDK admission. Runtime use additionally needs exclusive-directory custody: stat-then-unlink is not an atomic compare/unlink against an adversarial concurrent writer. No live use is permitted. |
| Fixed pre-app predicates and finite lifecycle | `candidate.py` validates complete fixed read-only/wipe/no-snapshot/headless/audio/GPU/memory/core settings and inherited FD set. Normalized bounded query parsers enforce ready, exact reviewed user/profile baseline, account count0, candidate absent and typed two-setting factory baseline. Unknown baselines, bool/int aliases, duplicate/secret/extra fields, restored state and all app opcodes reject. `MechanicalSession` models absolute startup/run/whole/cleanup clocks, output six-copy charging, original-peer loss, EOF, cancellation, nonrenewable cleanup and UNSETTLED/no-reuse outcomes. No parser pretends to implement an existing adb output protocol. |

The mechanical child code used by tests is authored stdlib-only Python waiting
on its own pipe. No downloaded source, SDK, workload, engine or existing process
is executed/queried. Legacy53 regressions include the real JSON tuple identity
and nodev/noexec tests, existing finite source-parent tests and VM/fake-engine
behavior.

## Code-owned draft budgets

New draft only: scratch7.5GiB, shm64MiB, dev64MiB, external64MiB, sum
8,254,390,272 bytes <8,589,934,592. Data logical6GiB; raw/QCOW/final each<=6GiB,
combined image logical<=12GiB; at most one live handle per image role. Individual
allocated image budgets<=128MiB, total writable allocation<=768MiB and external
allocation<=64MiB. A retained source tar always rejects at the SDK boundary;
a1GiB overlap rejects the external bucket immediately. These conservative
limits are code guards on review samples, not proof that initialization fits.
The32MiB APK bound is a pipeline/storage bound, not measured host-memory proof.

RAM<=4GiB, swap0, PIDs<=128, summed CPU<=2, output<=50MiB, preparation<=90s,
startup<=180s, run<=600s, whole<=900s, cleanup<=30s remain unchanged hard ceilings.
Free-space review uses available blocks and conservatively reserves all
unconsumed early32MiB before comparing against ceil(1.2×6GiB)=7,730,941,133.
The smaller APK does not authenticate a statvfs sample or guarantee sparse
behavior. No old logical cap is weakened: only the separately named DRAFT
profile carries6GiB; mixed old/new fields reject.

## Precisely stopped implementation branches and owner handoff

The current reviewed worker cannot supply an authenticated per-job combined
controller/producer/transport+OCI memory/CPU/PID/storage boundary. Its service
can serve multiple tasks and the OCI memory limit alone omits host preparation
and controller allocations. This request forbids changing the common worker,
authentication or guard, and forbids a new privileged controller/service.
Consequently the candidate **stops before reservation** at
`UNIMPLEMENTED_TRUSTED_JOINT_CONTROLLER_OCI_FREE_SPACE_AND_HELPER_BOUNDARY`.
There is no success constructor, callback registration or proof-token endpoint
for this boundary. Review validators' successful results always retain
`review_only=true`, `launch_authorized=false`.

The existing deployment integration source/provision owner must hand off a
separate narrowly reviewed **existing-worker integration** for:

1. Per-job host producer/controller/transport isolation or equivalent proven
   joint coverage, kernel/FD-origin measurement and immutable job association;
   source-file snapshots, caller JSON and local hashes cannot establish it.
2. Exclusive private job-directory and stopped-original-producer ownership
   binding to the sealed APK/FD, atomic lifecycle reservation and verified
   exact disposition before SDK storage overlaps. The supplied FD mechanics
   alone do not authenticate that directory or connect an arbitrary stopped
   child to an archive, and cannot authorize a live unlink or ledger release.
3. A no-egress/native gate collecting current available blocks, mount/cgroup
   identity, bounded early writes and every allocated/logical/copy observation
   from trusted execution planes; qualification of helper/key/path/feature/
   fallback/sparse-copy behavior. Unknown facts remain rejection. No proposed
   SDK process exists in this partial candidate.
4. A fixed, independently reviewed SDK query bridge for the normalized records,
   true factory baseline and actual child/guest lifecycle. The current parsers
   are strict stdlib mechanics, not a fabricated guest command implementation.
   `finish_cleanup_model(True)` is explicitly a synthetic outcome, never kernel
   absence evidence or reuse authority. Actual SDK supervision is absent.

These are named missing source components, not a generic profile choice or
Human approval request. No shadow implementation is added to evade the
shared-worker restriction. Root must independently review this partial code,
then separately scope any worker integration; that does not itself authorize
material build, installation or a run. Existing source-to-publisher binding
remains UNKNOWN. Rootfs, normalized system-image/data contract, builder,
kernel/device/private-ADB/custody and sparse behavior proofs are still missing.
The inert draft's material/proof fields remain null; the marker is not an image.

## Test evidence and recipient replay

Two suite invocations, both bounded60s with combined stdout/stderr cap256KiB:

| Attempt | Result | Outer elapsed | stdout / stderr | Why another run |
|---|---|---:|---:|---|
| 01 |95 tests, exit0 |1,174,535,083ns |0 /194 bytes |Initial implementation; preserved |
| 02 |100 tests, exit0 |1,246,999,794ns |0 /200 bytes |Fixed flag list completed with old audio/GPU protections, strict typed factory schema/bool aliases, unique plane identities and new FD/expired-cancel/missing-counter regressions |

Final suite is47 new mechanical/rejection tests plus53 unchanged legacy tests.
No failure was discarded; there was no failed suite invocation. No third run
was made. Raw output, complete hashes, exit/elapsed and edit-to-rerun reasons
are in `docs/android-compat-n471-evidence/attempt-*.json` and corresponding
stdout/stderr files. No library/package/network/runtime tests were used.

Copy every regular file listed in `candidates/android-compat-n471/replay.json`
with the same relative layout, checking each full byte count and SHA-256 before
and after independent replay. Run only:

```sh
timeout 60s python3 -I -B tests/test-android-compat-n471.py
```

Replay needs Python3.11+ stdlib/Linux pidfd support and `timeout`. The tests
spawn only their authored local Python child/CLI-refusal mechanics; no SDK or
engine payload is needed. A failed pidfd/owned-child capability must be reported,
not skipped. The replay manifest includes all new files and unchanged source,
policy, helper, old tests and docs dependencies; its own hash is returned
separately. A passing fixture cannot admit a runtime.

The post-commit `docs/android-compat-n471.identity.json` is a separately hashed,
inert public commit/tree/blob export for Root to verify the new commit, exact
parent and changed scope without host Git. It cannot be embedded in the commit
it describes without a hash cycle; it is intentionally a post-commit sidecar,
not an executable/source dependency. Its own SHA-256 is returned separately.
Only public committed objects are exported. Recipient artifact pickup uses the
reviewed regular-file workflow; it grants no host Git/socket access and is not
an installed transport service.

All22 old source-closure files,65 frozen intake members and the closed a283
source evidence are verified unchanged. No source/material cohort reopened,
no task data was read and no actual native/process/port/host-capacity census was
performed. The original source/VM/installation and unrelated edits are preserved.
