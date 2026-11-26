# N467: API 35 revision 2 data initialization proposal

Request: `7f888acd-26a1-4726-b435-a28059d3f9bf`. Deployment source base:
`695baa2f97e4307f53c3d8c357d1219b48612f58` on `main`. This document and its
provenance manifest are the complete change. No executable, test, input lock,
replay manifest, guard, worker, VM or intake file is changed. **Native execution
remains UNADMITTED; build, install, activation and original-caller admission
remain unauthorized.** This proposal does not reopen a material cohort.

## Decision proposed to Root

Recommend **A: a versioned publisher-empty-marker contract**, conditional on
source qualification and later compatibility proof for the unchanged Emulator
35.6.11/build13610412. It describes the publisher's actual input and avoids an
additional filesystem generator/toolchain. It must default to rejection until
those gates pass. Recommendation of a design is not acceptance of its runtime
behavior.

Keep **B: a separately versioned generated-empty-image contract** as an explicit
alternative if A cannot satisfy the selected emulator and freshness contract.
B requires its own source review, immutable generator closure, deterministic
output proof and later runtime proof. Do not automatically switch to B when A
fails. Do not change API, image revision, emulator or platform-tools versions to
obtain a convenient input. A different selection requires a separate Root
review; none is proposed as a fallback here.

| Aspect | A: publisher empty-data marker | B: generated empty image |
|---|---|---|
| Truthful input | Exact revision-2 archive and 107-byte marker; no image seed | Exact revision-2 archive plus an explicitly local, reproducible seed |
| Initialization | Selected emulator creates fresh data in its own bounded scratch after the isolation gate | Offline reviewed build creates an immutable seed; each job derives only private writable state |
| Extra trusted tools | No filesystem generator added | Android image-generation wrapper, filesystem tools and their complete toolchain/libraries/configuration |
| Main uncertainty | Whether pinned emulator understands this marker/layout with retained read-only/wipe/no-snapshot settings | Required filesystem format/features, initial files/labels/encryption metadata and whether pinned emulator accepts the generated seed |
| Determinism target | Immutable input normalization; writable job output need not be byte-deterministic | Same complete generation inputs must yield the same full image bytes before a seed pin is accepted |
| Failure policy | Stop before app initialization; no old AVD or alternate seed | Stop before payload acceptance or app initialization; no generator invocation in a job |

## Accepted evidence and boundaries of acceptance

Root's supplied acceptance covers the `695baa2` source closure and two inert
normalized materials. It does not qualify any native run. Both checkouts were
inspected read-only; this issue belongs to the existing deployment integration
source/provision owner, not an upstream-only platform issue.

| Evidence | Established fact | Still requires Root review/proof |
|---|---|---|
| Source replay `ea084b4e90cfc2fa038c6ae035fe038c055d2eb39ae4f21f3ecffb3c78b8bab8` | Exact 22-file closure; prior independent source acceptance and 53 synthetic passes are supplied evidence | Every proposed executable successor needs its own independent review/replay |
| Emulator tar `d9e597f5cb9ca3abeb3ae53e05c47716a5ae7342ecb7046dfebfa84d1a1cc8c1` | Root accepted inert reuse; revision 35.6.11/build13610412 and full publisher archive checksum were qualified | Marker compatibility, complete host ABI/SDK liveness and native behavior |
| Platform-tools tar `57ab2bb97acfbe718830d73ca4dbd4652cf81681915ea9b216fcc646a63e9290` | Root accepted inert reuse; version 36.0.0, official TLS archive and pinned adb matched | Retrieved release page supplied no publisher archive checksum; do not invent one |
| AOSP metadata and archive below | Selected package/revision and full archive bytes are evidenced | No normalized system-image tar, usable userdata seed or native compatibility has been accepted |

Exact selected package: `system-images;android-35;default;x86_64`, revision **2**,
extension level 13, base-extension true. Retained upstream metadata is
`https://dl.google.com/android/repository/sys-img/android/sys-img2-3.xml`,
189,048 bytes, SHA-256
`7b119fdc282a65432aab52e8bbc64546f7fb6ec74e79e235633c60d06564b111`.
The metadata's minimum emulator 29.1.11 is a declared lower bound, not proof
that Emulator 35.6.11 implements this layout. The marker's `b/326479561`
reference is not independently available technical evidence in this request.

Official archive:
`https://dl.google.com/android/repository/sys-img/android/x86_64-35_r02.zip`,
782,404,023 bytes. Published SHA-1
`2d857d170c0d1b827149565da34b3383e5306f7f` matched; local full SHA-256 is
`6dd7de33e63ef105cf2fabea6badda1dbe7665c96d8908e5f6e1407e63ff4556`.
Its 24-member inventory has **no `userdata.img`**. Its
`x86_64/source.properties` is 320 bytes, SHA-256
`98d57aac1a56bdff21e948a44332774d7f2127dc28fa413a85ad96bfb81cb7cb`;
API/tag/ABI/revision match the metadata. Embedded `build.prop` identifies SDK
35 and x86_64. The exact `x86_64/data/empty_data_disk` is 107 bytes, SHA-256
`e4dc7c33a83013f3d9eb9b5a5693c912e83a9c7f978933b5c7600039dbfde903`:

> This special file tells the host side to keep the data partition empty.
>
> See b/326479561 for more details.

That digest proves marker bytes, not filesystem-image bytes, blank accounts or
emulator behavior. Other published `data/` files remain part of the immutable
input; an implementation must not discard them on the assumption they are
unneeded. Public bundled `encryptionkey.img` must not be confused with a user's
credential, replaced from a host AVD or treated as proof of encryption behavior.
License reference/text were retained in the intake; no assent was performed
and no personal-assent barrier was established. This proposal makes no legal
compatibility claim.

## Proposed versioned input/provision contract

Name the next contract **`android-offline-provision-v2`**, lock `version: 2`.
This is a proposed schema, not an implemented accepted input. Use a strict
union discriminated by `data_initialization.mode`; no optional-field guessing.
Common fields retain exact source closure, architecture, rootfs and builder
pins, both accepted SDK tar hashes, normalized system-image hash, complete
publisher archive hash/bytes and metadata hash, API/tag/ABI/revision/extension
pins. Retain both published checksum algorithm/value and independent local
SHA-256. A missing pin remains unresolved, never a wildcard.

For A, use mode **`publisher-empty-marker-v1`**:

- Pin the exact package/archive/properties/marker above. The marker path after
  normalization is `opt/android/system-image/data/empty_data_disk`, with exact
  bytes 107 and its SHA-256. Set the semantic representation to
  `publisher-empty-marker`, replacing the v1 boolean only in the new schema.
- State `initial_userdata: absent` as a discriminant constraint. Do not carry a
  fabricated `binaries...userdata.img` digest or use null to mean both absence
  and unqualified material. The marker pin is a separately named marker pin.
- Require the payload inventory to contain no userdata seed, writable AVD,
  snapshots or preexisting writable data overlays. Keep the publisher's other
  data entries byte-identical, rooted under the system-image input.
- Bind the exact emulator archive/tar/frontend/revision/build to this mode.
  Compatibility evidence is an independent later admission prerequisite tied
  to those pins, the implementation head, AVD settings and built payload.
  It is not a caller-submitted assertion or a permission token.

For B, use mode **`generated-empty-image-v1`**. Common publisher pins remain,
including the marker; they do not become the generated seed's provenance.
Require separate `generated_userdata` fields: immutable generator-closure
manifest hash, profile/config hash, input-tree manifest hash, output bytes,
full output SHA-256, filesystem semantics and generation receipt hash. Add a
separate generated-seed input artifact with exact path/type/hash. Null values
are permitted in a review draft only; provisioning rejects incomplete B.
Describe this as a **locally generated seed**, never a factory image supplied
by the publisher. Neither mode makes A and B interchangeable.

## Exact future implementation surface

| Component | Proposed bounded change after separate approval |
|---|---|
| `inputs.lock.json` / `provision.py:validate` | Add explicit v2 dispatch and strict A/B field sets; keep v1 validation unchanged. Refresh successor source pins only in new drafts. Reject unknown mode, mixed fields, missing pins and drift. No edits to accepted intake drafts. |
| `semantics.py:EXPECTED/check/validate_materials` | Make expected semantics version-specific; require image revision 2, API/tag/ABI and retained extension values. For A verify exact marker, publisher metadata and absence of seed. For B verify generated-seed profile and distinct hash/type/size; never accept a text marker as an image. |
| `provision.py:BINARY_PATHS/stage` | Keep the v1 required userdata path. For A the required image members include system/vendor/kernel/ramdisk and the complete qualified publisher inventory, including marker/data; userdata is prohibited. For B require the approved generated seed in addition to the unchanged publisher image. Preserve source sealing, collision/link/setid/special/credential checks and byte accounting. |
| System-image normalization | In a future authorized material phase, deterministically remove only the publisher `x86_64/` container prefix. Preserve every file byte and permission policy with per-file provenance. Derive installed `package.xml` only from pinned source.properties/upstream XML; label it local, not publisher-supplied. New normalized tar digest remains unknown now. |
| `runtime.lock.json` / payload metadata | Carry the strict provision/data mode and its canonical digest into the immutable payload. Derive the existing semantic/payload image-label pins from the new expected semantics. Missing, mixed or stale lock/image/source pins reject before a job reservation or guest launch as applicable. No new caller-controlled image, mode, path or shell argument. |
| `entrypoint.py` | Validate immutable data contract and fresh scratch before initialization; implement a mode-specific fixed preparation path. A permits only emulator-created private data, B only derivation from its immutable reviewed seed. Check isolation before this step and again before app installation/initialization. Record bounded mode/input/ownership evidence, not data contents. |
| `avd-config.ini` / writable state | Keep pinned API/ABI/image path and 2 GiB data-partition ceiling. Fresh config/AVD belongs only to this job under scratch. Retain read-only/wipe-data/no-snapshot/no-snapstorage flags unless a separate design proves an equivalent boundary; inability to operate with them rejects this proposal. Any necessary additional initialization path/flag must first be qualified against pinned SDK source and fixed in code. No unverified CLI recipe is supplied here. |
| `adapter.py`, `sealing.py`, `seal_exec.py`, existing worker | Preserve original-peer binding, exact source selection/copy, task/session checks, source sealing, closed dispatch, local-image pull prohibition, exact reservation/process/port custody and cleanup. Data mode is solely immutable payload configuration; it supplies no new task control plane. VM worker behavior is unchanged. |
| Synthetic fixtures/tests | Add explicit versioned A/B/v1 fixtures and negative cases below; keep existing peer/custody/race/deadline/mount regressions. New fixtures cannot attest real SDK behavior. |

A path rewrite must check traversal, duplicate/colliding targets, links through
parents, hard/special/setid entries and private/credential paths before writing
an output. All original published entries and all local metadata derivations
must remain distinguishable. Do not transplant a system image or data tree
from an installed SDK, host catalogue, another job or existing AVD.

## A: what later proof must establish

First qualify the exact pinned emulator's marker handling from matching
upstream source/release evidence, not strings in a different binary or the
minimum-version declaration. That source acquisition is outside this request.
If source proof is unavailable, mark the compatibility claim unknown; do not
manufacture a static acceptance. Deployment integration owns the handoff; SDK
upstream evidence is an input, not authorization to change SDK releases.

After independent implementation/material review and a separately authorized
payload build, Root may admit a bounded original-caller compatibility job.
Before any emulator/ADB process, establish effective private namespaces,
no-egress, read-only inputs, aggregate limits and exact owned handles through
the existing worker. Fresh scratch must be empty, its AVD/config newly created,
with no imported userdata/snapshots/cache. Initialization consumes the existing
startup/whole deadline, not a new clock.

Before the application can initialize, collect only bounded evidence from that
new job: fixed emulator identity, accepted marker/input digests, command/AVD
settings, created data paths/types/logical and allocated sizes, ownership and
absence of external writable references; boot readiness and the approved
initial account/state checks must pass. The required clean-state observations
must be specified in the implementation review; a launcher screen or boot
success alone does not prove no restored account/data. No real credentials or
shared ADB inventory may be used. No-egress precedes guest/app initialization,
including any constructor's external-service initialization.

A rejects if the pinned emulator ignores or rejects the marker, needs a
legacy seed, writes outside approved private mounts, needs a shared service or
unapproved flags/privileges, restores prior state, initializes from a different
input, cannot demonstrate clean initial state, exceeds any deadline/storage/
output limit, or cannot prove teardown. A failed A job never selects B or a
new SDK image. Failure leaves the exact job unsettled until verified cleanup;
no reuse or new admission while custody remains uncertain.

## B: deterministic generation definition required before any build

B is a larger alternative, not an authorized generator invocation. A concrete
candidate tool family is the AOSP `mkuserimg_mke2fs` wrapper with its matching
`mke2fs`/`e2fsdroid` dependency closure for an ext4 seed. Whether ext4 and this
family are correct for the exact image/emulator remains **unqualified**. Do not
substitute a generic empty disk, the text marker, a host utility or an arbitrary
local `mke2fs`. No tool release/revision, binary hash or output hash is invented.

The implementation proposal for B must complete this immutable profile:

| Required item | Proposed specification / unresolved value |
|---|---|
| Source provenance | Official AOSP release/commit for wrapper and every tool/dependency, full source archive/commit hashes, license provenance; exact matching commits are unresolved |
| Tool identity | Full executable and library/toolchain archive hashes, build recipe/entrypoint hash and builder provenance; all unresolved, with no lookup from host PATH |
| Source data | Exact image archive above and explicit canonical input-tree manifest derived from its published `data/` entries; exact file inclusion/exclusion and necessary filesystem config/SELinux contexts must be justified and pinned |
| Format/size | Candidate ext4, 2,147,483,648 logical bytes, 4,096-byte blocks; reject if the selected emulator/image needs another format or semantics. This is a proposed profile, not evidence of support |
| Reproducibility inputs | Fixed UUID/hash seed, all timestamps, directory ordering, owner/mode/labels, inode/journal/features, initialization and discard policy, environment/locale and complete config. Exact supported settings/values must be source-qualified and pinned before generation; no host entropy/time/default feature inference |
| Source marker | Preserve its provenance separately; explain its interaction with the generated seed. Reject conflicting empty-data/seed interpretation rather than deleting the marker to force boot |
| Output proof | Two separately fresh generation directories must yield identical full bytes/size/hash with the same closure. Output SHA-256 is **unknown** until a separately authorized generation, and remains a required unqualified pin now |
| Generation location | A future explicitly reviewed offline payload-build preparation stage, owned by deployment integration, with no host SDK/task data, no credentials, no network and only sealed public inputs. It is not an SDK invocation in this intake or a per-job generator/controller |
| Output custody | Stage immutable seed plus per-file/input/config/tool receipts; hash/verify before payload sealing. Worker payload omits generator/tooling. Each future job writes only its private derivative; no shared writable seed |

An empty filesystem without the exact Android initialization files/labels may
not be equivalent to the publisher's intent. AVB/encryption/SELinux behavior
must be preserved and proved; disabling protections to achieve boot is not an
option. A generated seed passing a byte-hash check still needs the same
original-caller boot/freshness/resource/cleanup proof as A. Reject B if required
config inputs cannot be qualified, outputs differ, input provenance is mixed,
capacity is exceeded, initialization is incompatible or cleanup is uncertain.

Generation itself would require separately stated finite CPU/memory/PID,
scratch/output/time ceilings and no-egress proof within the future reviewed
build scope; no unlimited build step is implied. During any future native job,
the fixed worker ceilings below apply unchanged. Account simultaneously for
seed copies, guest writes, overlays, temporary files, APK/captures and buffers;
sparse logical sizes alone are insufficient. Do not increase the data size or
scratch ceiling to hide amplification.

## Invariants, migration, rejection fixtures and rollback

All future native jobs keep aggregate CPU <=2, memory <=4 GiB, swap=0,
pids<=128, scratch **<8 GiB**, total outputs<=50 MiB, startup<=180 s,
run<=600 s, whole<=900 s and cleanup grace<=30 s. All descendant SDK processes,
initial-data writes and capture/transport copies are included. Absolute deadlines
remain anchored to original admission; no phase, retry or initialization may
reset the whole clock. Future enforcement is not attested here.

Retain private ADB/network/port/PID/AVD custody, no externally connected
interfaces, no host display/socket/catalogue, read-only payload, unchanged
seccomp/AppArmor/no-new-privileges/capability policy and fixed descriptors.
Every failure, caller death or EOF follows exact owned teardown; failure to
verify absence remains UNSETTLED and refuses reuse. No new generic controller,
listener, arbitrary command, relay or permission expansion is needed.

Migration must be explicit: old v1 validators continue to require actual
factory-userdata hashes and reject revision-2 marker inputs. New v2 validators
reject unknown versions/modes, omitted discriminator fields, legacy booleans,
A+B mixtures and partial pins. No automatic v1-to-v2 conversion or mutation of
695/accepted material records. A new implementation gets a new source closure,
semantic digest, material draft, payload identity and independent review. Prior
53-test/source acceptance does not transfer to that successor.

Before independent native admission, synthetic regressions must cover:

1. Exact A marker/archive/properties and complete member closure accept as a
   source contract; wrong API/revision/build/ABI/extension/hash/size reject.
2. Missing marker, text substitution, marker-as-image, added userdata/snapshot/
   writable overlay, contradictory modes, duplicate keys and unknown fields
   reject. Legitimate publisher data configuration files are retained.
3. Normalization traversals, prefix collisions, symlink/hardlink/special/setid/
   credential entries and unexpected byte or permission changes reject.
4. v1/v2 migration/mixed-image labels/stale source pins reject; v1 and VM
   regressions retain existing behavior. Incomplete rootfs/builder pins reject
   independently of A/B data mode.
5. Fresh AVD/scratch prerequisites, foreign owner/path or existing data reject;
   A/B never choose a fallback on EOF, unsupported SDK or initialization failure.
6. For B, incomplete tool/config/context/input pins, zero/fake output hashes,
   nondeterministic simulated outputs and wrong filesystem/size reject; no
   generator executes in stdlib synthetic tests.
7. Keep real v2 JSON selection/copy and changed-control regressions; keep
   original-peer races, before-init mount/no-egress failures, aggregate logical/
   allocated scratch and output amplification, absolute deadlines, cancellation,
   exact-child cleanup failure and refusal-to-reuse tests.

Rollback here is simply rejection of this proposal; no active source changes
exist to undo. For a later source implementation, retain the old v1/VM path
and revert only its bounded candidate commits after review, preserving unrelated
fixes. A future activated v2 failure must stop admissions, tear down the exact
owned job or remain UNSETTLED, and require independent custody/readiness proof.
It must not downgrade automatically to v1, borrow an existing runtime or run a
live SDK fallback. Any later deployment remains a separate Root-authorized
transactional safe-deploy decision; no deployment is part of this proposal.

## Root review checklist and unresolved proofs

- [ ] Select A or B explicitly; approve the strict versioned schema and reject
  policy before authorizing implementation. Accepted evidence above is not
  design/implementation approval.
- [ ] Qualify pinned Emulator35.6.11's revision-2 marker/data behavior, fixed
  flags and 2 GiB AVD semantics; repository minimum-version metadata is insufficient.
- [ ] Specify the complete initial-data/clean-account observations and how they
  are bounded, task-owned and collected before app initialization.
- [ ] For B only, qualify source/toolchain/config/labels/format/encryption and
  reproducibility, then separately authorize finite offline generation; no
  output image/hash exists now.
- [ ] Independently review/replay the eventual implementation and material
  normalization; authorize build separately only after required material pins.
- [ ] Qualify full rootfs glibc/CPython>=3.11 linux/amd64/library closure and
  immutable offline builder. Those **two material gaps remain separate** and
  were not investigated after the intake's mandatory first-layout stop.
- [ ] Independently prove actual engine/mount/cgroup/UID/device/private-ADB,
  parent-death, aggregate budgets, SDK liveness and exact cleanup in a later
  Root-admitted original-caller job. No synthetic suite can provide that proof.
- [ ] Authorize installation/activation only as later explicit steps; preserve
  the original N450 rejection, excluded existing resources and closed intake
  counters. A new cohort, if needed later, requires its own explicit scope.

The existing deployment integration source/provision owner owns the next source
proposal/implementation handoff; Root owns design selection, review and future
admission. Static inputs supplied here cannot resolve the SDK compatibility,
blank-state behavior, generator semantics, missing rootfs/builder pins or actual
kernel/runtime proofs. These remain named technical gaps, not reasons to infer
personal license assent, relax isolation or ask for generic Human reapproval.

## Documentation verification and provenance

The companion `.provenance.json` records this document's full bytes/hash, base
and both checkout revisions, all 22 unchanged source members, the old replay
manifest hash, and all four frozen intake manifests plus their member hashes.
All retained members were streamed and verified before and after writing this
proposal. Archive inspection was via stdlib ZIP reads of named members and
inventory only, with no host extraction, downloaded-code execution or network.
Checks also confirm only the two authorized document files are staged, the
schema/lock/replay/worker sources are unchanged, and the diff is whitespace-clean.
No 53-test rerun was performed for this documentation-only change. The new
commit and provenance manifest's own digest are returned separately to avoid
self-reference; no OCI digest or runtime receipt is fabricated.
