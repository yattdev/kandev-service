# N470: feasibility under the unchanged aggregate limits

Request `203a2632-70ca-4adc-9bd8-74957c0fe42a`. Documentation base:
`7b185cacf9b7bb6a3b7c9adf617715248cf74144`. The executable/source contract
remains `695baa2f97e4307f53c3d8c357d1219b48612f58`, with its exact 22-file
replay closure. This proposal and its provenance manifest are the only edits.
There is no network request, new collection clock, allocation, limit change,
implementation, material operation or runtime authorization. **Native execution
remains UNADMITTED.** A remains conditional; B generation remains deferred.

## Decision

Retain the current **7 GiB scratch / 2 GiB AVD** contract, byte-for-byte, with
default rejection. It cannot truthfully be represented as compatible with the
observed release-family path. Present **7.5 GiB scratch / 6 GiB AVD** only as
proposed generation `android-offline-compat-storage-v2`, requiring explicit Root
selection and independent implementation review. This is a design candidate,
not a recommendation to implement a known-over-budget success path.

The larger proposed mount can pass the *arithmetic* free-space threshold with
narrow, separately enforced precreation reservations. It does not prove the
actual helpers, QCOW2 conversion, memory use or controller storage fit. A dense
6 GiB initialization or dense raw+QCOW2 copy fails the hard ceilings. Reject
those paths; do not implement them and hope a timeout/OOM makes them viable.
For a sparse path, the necessary helper/feature/allocation bounds are unknown.
No profile is ready for native admission on the current evidence.

| Choice / case | Source-only conclusion | Root disposition proposed |
|---|---|---|
| Keep current 7 GiB/2 GiB | Observed API>=24 path raises 2 to 6 GiB, conflicting with declared data contract; fresh free-space need exceeds the entire 7 GiB mount | Keep unchanged and reject; no compatibility claim or ordinary launch recommendation |
| Set only scratch to 7.5 GiB, leave AVD2 GiB | Initial free-space arithmetic might pass, but effective data size still violates the unchanged 2 GiB contract | Reject as an incomplete/misleading change |
| Separate 7.5 GiB/6 GiB profile with current pipeline unchanged | Three mount caps fit, but adding the retained generic source archive allowance can exceed 8 GiB; helper/copy/RAM bounds remain unknown | Do not recommend implementation as a fix |
| Separate profile plus phase-separated source storage and a proved bounded sparse initialization | Mount/precreation arithmetic is not ruled out; no actual sparse/helper/RAM/cleanup proof exists | Review this conditional design and proof prerequisites only; no activation or success assertion |
| Any profile whose success needs a dense 6 GiB tmpfs image, or two dense 6 GiB copies | Dense tmpfs alone exceeds 4 GiB memory before guest/process headroom; two dense copies exceed 8 GiB storage | Ruled out; no implementation recommendation under these limits |

## Evidence and exact scope of the source prediction

The existing [N468 report](android-emulator-source-qualification-a283cc79.md)
and provenance are unchanged. Official source commit
`deff40fe1493868e563aa240f3b8cc5c5f4300d4` is a release-family observation,
**not bound to publisher Emulator35.6.11/build13610412**. Its
`android-qemu2-glue/main.cpp:2419–2469` raises first-time API>=24 data size to
6 GiB and checks 1.2 times that size in free space when the data file is absent.
`PlayStore.enabled=false` does not bypass the API comparison. Failed free-space
query assumes enough in that source; this proposal instead rejects missing or
unreliable observations. `main-common.c:1233–1235` enables userdata QCOW2 for
API>=33. `main.cpp:529–616` creates/converts temporary images and can fall back
to an initial image. Helper implementations, sparse-copy behavior, exact
feature defaults and key-path resolution were not fully qualified.

All those statements remain conditional for the exact publisher binary. No
strings, repository minimum-version field or marker digest closes that binding
gap. The API35/default/x86_64 revision2 archive, exact marker, pinned emulator
and platform-tools remain selected. No alternate image/release, fabricated
seed or B generation is proposed.

## Actual source-defined storage and lifecycle inventory

This table is a static inventory of declarations, not an observed mount or
capacity census. Paths are inside a hypothetical future job unless stated.

| Source-defined writer or allocation | Existing declaration / lifecycle | Accounting consequence |
|---|---|---|
| `/scratch` | Policy `WRITABLE_CAPS`, adapter `create_args/prove_config`: 7 GiB tmpfs, UID/GID1000, mode0700, rw/nosuid/nodev/noexec | Hard filesystem capacity is shared by all children; it is not guaranteed free space or a memory reservation |
| `/dev/shm` | Adapter shm-size and mount contract: <=64 MiB, private IPC, nosuid/nodev/noexec | Included even if initially empty; shared-memory pages also consume memory budget when charged |
| `/dev` | Mount contract `DEV_BYTES`: <=64 MiB tmpfs; root-owned 0755 directory unwritable by fixed UID, specific device access only | Included in capacity sum; device nodes are not a license to add data storage |
| `/dev/pts` | Private devpts role, no writable directory by UID; fixed nofile128 and PID limit | Kernel objects, not an unbounded data mount; charge kernel memory/FD/PID usage and reject unqualified instance isolation |
| `/dev/mqueue` | Recognized mqueue mount; msgqueue soft/hard0 | No additional message storage allowance; unknown effective limit rejects |
| `/proc`, masked proc entries, cgroups | Recognized control/kernel roles, no cgroup write authority; masked entries checked as character devices | No extra persistent byte sink accepted; kernel costs still count toward memory/PIDs. Unknown writable mounts reject |
| `/etc/hosts`, hostname, resolv.conf | Engine-managed file binds can be rw at engine level; contract requires root-owned bounded files <=64KiB each, effectively unwritable by UID1000 | Three immutable-to-job input files, not writable scratch. Include their bounded storage/metadata in conservative controller reserve; access/ACL drift rejects |
| `/tmp`, `/run`, HOME, Android/AVD homes | Aliases/environment resolve into `/scratch`; startup creates fresh 0700 home/tmp/run/android/avd paths | Not independent capacities. Shader/cache/key/temp writes there share scratch and RAM |
| Candidate APK | `receive_apk`: exclusive `/scratch/candidate.apk`, <=256MiB, verified hash, before SDK spawn | Present bytes consume precreation headroom; no installation is needed to incur this storage |
| AVD/config/pstore/data/SDK caches | Entry setup writes INIs; collected source creates pstore and initial-data directory, keys and image files | All copies, metadata, cache, encryption/data and temporary paths must be in the aggregate ledger; totals are not established by the template |
| Raw userdata plus conversion output | Collected source can hold ext4 and `.tmp.qcow2` concurrently, then copy/replace/delete | Count simultaneous *allocated* bytes and transient copies. Six-GiB logical size is not an allocation proof, nor is sparse behavior established |
| SDK/application writable state | Current screen action later installs APK and generates data/results | Compatibility-only design below never installs/launches an app; boot/helper/cache writes still exist |
| Logs/capture/transport | Entry buffers logs in RAM; capture ceiling8MiB; outer framing/JSON/base64 and six-copy output accounting | Not all logs are files. Copies still count in memory and the <=50MiB output ledger; stderr overflow fails |
| Controller `source.tar` outside OCI | Existing worker's v2 combined selected content+PAX+control bound is1GiB; generic MAX_ARCHIVE is1GiB+64MiB. Android helper writes a sealed tar before OCI creation; existing retention keeps it | This is additional task-owned storage, not covered by the OCI tmpfs cap. Do not hide it on the host or assume its generic allowance disappeared |
| Host source/IPC buffers | Parent sealing accumulates framed APK bytes up to256MiB+64KiB, partitions/copies them, and helper reads the APK; controller retains bytes during the job | Memory overlap must include these producer/controller allocations. OCI memory.max alone does not attest the host-side copier/service's per-job aggregate |
| Host ledger/result/atomic writes | Existing job records and result.json are outside OCI; atomic writes can overlap old/temp/new data; log driver is none | Bound exact task-owned files including simultaneous temporaries. No shared queue or sibling scan is needed or permitted |

Read-only SDK/rootfs/system-image files are immutable inputs, not new scratch
copies. Their mapped pages and emulation processes still have memory costs.
A new writable mount or host-file copy cannot be excluded merely because it is
outside the container. Scope of this budget is this job's newly allocated
mutable state and its controller preparation/results; shared immutable input
bytes are not counted repeatedly as newly allocated scratch.

## Numeric storage and precreation budget

MiB=1,048,576 bytes; GiB=1,073,741,824 bytes. The aggregate storage limit is
**strictly less than** 8,589,934,592 bytes, not a rounded 8GB. None of these
values changes an existing declaration. Versioned proposal values require
separate review and enforcement; the old generation stays unchanged.

| Quantity | Current generation | Proposed generation / constraint |
|---|---:|---:|
| Scratch filesystem capacity | 7,516,192,768 (7 GiB) | 8,053,063,680 (7.5 GiB) |
| `/dev/shm` capacity | 67,108,864 (64 MiB) | Same |
| `/dev` capacity | 67,108,864 (64 MiB) | Same |
| Sum of three data mount caps | 7,650,410,496 (7.125 GiB) | 8,187,281,408 (7.625 GiB) |
| Separate host controller journal/result/metadata reservation | No complete joint storage proof | Proposed64MiB=67,108,864, including atomic-write overlap and engine-file metadata; must be enforced, not presumed |
| Proposed mount caps + external reservation | Not an active new rule | 8,254,390,272 (7.6875 GiB), leaving335,544,320 (320 MiB) below8GiB |
| AVD declared data logical size | 2,147,483,648 (2 GiB) | Separate6,442,450,944 (6 GiB) contract; no silent rewrite of old template |
| Conservative ceil(1.2 ×6GiB) free-space threshold | 7,730,941,133 | Same conditional source threshold |
| APK precreation reservation | Up to268,435,456 (256 MiB) | Same conservative charge if the existing exact APK selection/copy is reused |
| All other precreation scratch usage reservation | Not proved | Proposed33,554,432 (32 MiB), including INIs, pstore, keys/caches, directory/FS metadata and any early helper/temp writes |
| Free after those proposed precreation reservations | Even empty mount is below threshold | 7,751,073,792 (7.21875 GiB), only20,132,659 bytes (~19.2MiB) above rounded threshold |
| Existing retained archive allowance + proposed mount caps | Not joint-admitted | 9,261,023,232 (8.625 GiB) before host journal/result reserve: fails8GiB |
| Two densely allocated6GiB images | Fails | 12,884,901,888 (12 GiB): fails8GiB before everything else |

The 32MiB early-write reserve is a **proposed obligation with no proof yet**.
A shader cache or helper allocation can exhaust the ~19.2MiB threshold margin.
Use actual available-to-effective-UID filesystem bytes and allocation granularity;
capacity minus selected file lengths is not a free-space measurement. Require a
fresh exclusive mount, known bounded writes between observation and the source
check, and trustworthy free-space observation. Missing/stale/unreliable query,
concurrent unaccounted writes or unknown overhead means reject, including the
source's “assume enough” branch. No precreated userdata path may skip that test.

### Proposed phase separation, not a hidden retention exemption

For a compatibility-only successor, finish the **existing** authenticated v2
source selection/copy and retain its custody/hash receipt. Before reserving the
SDK envelope's storage, prove its producer stopped and remove only that exact
job-owned sealed tar after validating bytes into the fixed input transport.
Removal would need recorded inode/path/owner and nofollow/descriptor custody;
unknown deletion or producer state means UNSETTLED and no SDK admission. The
original task input remains untouched; the parent must never reread mutable
original bytes to replace the sealed input. No sibling or broad retention
cleanup is proposed.

This is a proposed Android-compatibility lifecycle change, **not current
behavior** and not permission to change VM retention. Enforce the1GiB combined
preparation allowance before SDK storage admission, then require zero retained
source-tar storage overlap with the later7.6875GiB allocation plan. Journal and
result/temp writes must stay within the external64MiB bucket throughout. If
Root requires retaining the generic1GiB archive concurrently, this7.5GiB plan
is arithmetically inadmissible as stated. A tighter alternate host-input bound
would need its own proof/selection; none is silently substituted here.

## Allocation, memory and conversion feasibility

The source's6GiB data size is logical. A7.5GiB tmpfs can report enough free
blocks while the job has only4GiB memory and swap0. A filesystem-capacity check
does not reserve physical memory. Conversely, two logical6GiB sparse files do
not alone prove12GiB allocated storage. Their simultaneous allocated blocks,
copy behavior, filesystem metadata, cgroup charges, helper heap and guest RAM
must be bounded. Treat all mutable tmpfs pages as memory-charged unless the
actual qualified kernel accounting proves a stricter applicable rule; do not
claim an accounting escape. A dense6GiB tmpfs allocation is not a viable success
path under4GiB, irrespective of storage free space.

The following is a **conditional feasibility witness**, not measured demand,
a per-process reservation, a promise from the SDK, or an implemented limiter.
Each bucket must be justified and enforced/observed across the original worker
and its exact children before any success claim. If required minima exceed a
bucket or total, reject the design instead of moving bytes to an uncounted
plane. OOM/ENOSPC may be fail-closed test results; they are not a working design.

| Aggregate memory obligation | Proposed maximum MiB | Byte maximum |
|---|---:|---:|
| Accounted guest RAM | 2,048 | 2,147,483,648 |
| Emulator native/GPU/libs and initialization helpers | 512 | 536,870,912 |
| Host controller retained sealed APK/source state | 384 | 402,653,184 |
| Entry/control/pipe/result buffers | 128 | 134,217,728 |
| All writable tmpfs allocations including shm/dev | 768 | 805,306,368 |
| Unallocated safety allowance | 256 | 268,435,456 |
| **Total** | **4,096** | **4,294,967,296** |

Guest `-memory 2048` is a configuration value, not proof of the first bucket.
Soft GPU/helper peaks and all host-side controller/copy allocations remain
unknown. The current parent/controller is not shown to share the OCI cgroup;
per-job aggregate accounting/control across these planes is an unresolved
kernel/custody prerequisite, not permission to limit the shared service or
create a new privileged controller.

A possible division of the768MiB writable-pages bucket, solely to make the
unknown obligations explicit:

| Simultaneous allocated mutable pages | MiB cap |
|---|---:|
| APK data in scratch | 256 |
| Raw ext4 image (despite6GiB logical size) | 128 |
| Temporary/conversion QCOW2 | 128 |
| All other scratch data, cache, metadata, pstore, encryption/key/temp state | 96 |
| `/dev/shm` | 64 |
| `/dev` | 64 |
| Safety | 32 |
| **Total** | **768** |

No source evidence proves either image stays within128MiB. Final copy/replace
can add another simultaneous image; it must fit these same buckets rather than
receive an extra allowance. Collected code calls `path_copy_file`; its sparse
preservation and failure paths are unqualified. If conversion or replacement
materializes a dense6GiB file, reject this plan. Raw plus temporary plus final
copies can fail even if an empty raw filesystem starts small. Do not recommend
implementation of that dense success path. A sparse path is not ruled out by
arithmetic alone, but currently has no capacity proof and remains default-reject.

## Other complete numeric boundaries

| Resource | Unchanged hard bound / proposed compatibility use |
|---|---|
| CPU | Aggregate quota<=2 CPUs, including initialization helpers; do not infer this from `-cores 2` |
| Memory/swap/PIDs | <=4,294,967,296 bytes /0 /128 across admitted job work; external preparation/controller accounting must be qualified |
| Scratch | Aggregate<8,589,934,592 bytes; capacities, external mutable files, allocated bytes and transient copies accounted as above |
| Output | <=52,428,800 bytes combined logs/receipts/artifacts/transport copies; log driver remains none |
| Current capture arithmetic | 65,536+6×(8,388,608+65,536+1)=50,790,406 bytes, below50MiB; no new free output bucket |
| Compatibility result target | Proposed<=1MiB capture, no screenshot/app output; retain the existing global50MiB ceiling, six-copy and receipt accounting |
| Source preparation | <=90s, including producer cancellation/ownership transitions; no clock reset |
| Startup/init/boot | <=180s under original whole deadline; data creation is part of startup |
| Run/measurement | <=600s hard bound; compatibility profile proposes<=60s measurement within it, not extra time |
| Whole | <=900s from original admission; phase maxima are not additive entitlements |
| Cleanup | <=30s within900s; existing25s inner cleanup and remaining outer verification must share that grace |
| FDs/message/core | Fixed nofile128, msgqueue0, core0; kernel object and pipe costs still counted |

## Fixed compatibility-only original-caller design (not authorized)

A bounded measurement can be designed without a prior app run. Root may later
choose an exact-hashed-binary black-box measurement despite UNKNOWN upstream
binding; its result cannot fabricate source provenance. It still needs an
independently reviewed implementation/material/kernel/custody envelope and a
concrete success hypothesis that is not already over budget.

1. **Closed operation.** Propose one literal compatibility-only action, not a
   general command or flags API, through the existing authenticated worker,
   original peer/task/session verification, source copier, exact local image
   pin/pull-never check and owned OCI lifecycle. No new service/controller or
   borrowed resources. Retain the exact APK selection/copy if that is the
   reviewed smallest reuse; receiving its inert bytes is not installing it.
   There must be no install, app launch, monkey, app screenshot, backend,
   fixture or credential action in the compatibility dispatch/command map.
2. **Before any SDK or guest initialization.** Require selected profile and
   source/material hashes, complete rootfs/builder/normalized image gates,
   marker-aware input contract and absence of preexisting userdata/snapshots.
   Reconcile new profile source/semantic/payload pins explicitly. Verify
   effective no-egress/private namespaces, read-only inputs, exact ownership,
   kernel CPU/memory/swap/PID/FD limits and every writer/capacity/host bucket.
   Enforce preparation-to-runtime storage phase separation; no unknown source
   producer or retained archive. Preserve seccomp/AppArmor/no-new-privileges.
3. **Reject uncertainty before launch.** Qualify the helper executable/library
   set, data/key/cache path resolution, device predicates and features against
   this exact payload. Host key access, unintended legacy init-image fallback,
   Pixel Fold/DownloadableSnapshot or snapshot restoration ambiguity rejects.
   Do not substitute assumed defaults. Observe free space and bounded
   precreation allocations; missing free-space evidence or unknown helper/copy
   amplification is rejection, not permission to discover a dense path live.
   The exact upstream-binding gap may be a Root-chosen black-box uncertainty;
   that does not waive helper/path/resource isolation predicates.
4. **Fresh state and bounded readiness.** Create a new job-owned AVD/config and
   private ADB/process/port handles, with empty scratch before setup and fixed
   read-only/wipe/no-snapshot/no-snapstorage/headless/no-metrics protections.
   Keep original image/emulator versions. Capture bounded effective config,
   helper identities, filesystem available/allocated counters, cgroup peak and
   bounded startup errors. If trustworthy observation cannot distinguish
   precreation from later writes within the reviewed bounds, reject. No live
   host/runtime census is needed or allowed by this note.
5. **Clean-account/no-restoration predicates before any app initialization.**
   Source inputs must contain only the exact accepted publisher initial data,
   with no imported writable image/snapshot/account store. Require the fresh
   guest's reviewed user/profile baseline (no unexpected secondary/restored
   users), account-service count zero, and the candidate package absent.
   Provisioning/setup flags must match a qualified factory baseline rather
   than an invented universal zero. Use only a fixed finite set of reviewed
   read-only guest queries with strict output parsers, deadlines and size caps;
   return counts/booleans, never account names, tokens or data dumps. Unknown
   response/permission/timeout is failure. These observations plus pristine
   input custody provide a scoped freshness claim; they do not prove absence
   of every possible hidden secret. If the required clean-state assurance
   cannot be established that narrowly, reject rather than broaden access.
6. **Stop and clean.** Boot readiness is necessary but not sufficient; finish
   measurement within its<=60s sub-budget. Any dense allocation, external
   writer/interface/key, unexpected helper/feature/fallback, changed identity,
   restored state, missing observation or bound breach rejects. EOF/caller
   death cancels only exact recorded child groups/pidfds; whole/cleanup clocks
   never restart. Prove child/container/data cleanup and exact absence through
   existing custody. Unknown cleanup means UNSETTLED, retained reservation and
   refusal to reuse. No automatic retry, smaller seed, other SDK, B generation
   or live fallback. No app installed/launched even after compatibility success;
   a later original-caller app admission remains a separate Root decision.

## Smallest later implementation surface and negative cases

Only if Root selects a qualified profile and reviews implementation:

- Add an explicit versioned immutable profile selector to policy/semantic/input
  expectations and adapter creation/inspection; update mount collector and
  payload pins consistently. Keep old7GiB/2GiB validators/template and VM path
  unchanged; reject mixed versions and caller-provided limits/paths.
- Add a closed compatibility branch to adapter/entrypoint that shares the
  existing authentication, copier and lifecycle, but has no install/launch
  capability. Add pre-SDK joint storage/memory/free-space/feature/path gates
  and bounded result predicates. No arbitrary shell or new runtime service.
- If selected, add exact Android-compat source-tar disposition after stopped
  producer/verified transport and before SDK storage admission; retain hashes
  and identity evidence, not a host-storage loophole. Independent host-side
  accounting/custody remains prerequisite. Do not refactor shared VM cleanup.
- Add synthetic negative cases for unknown profile/mixed2GiB vs6GiB contract;
  three mount caps plus controller bucket>=8GiB; retained1GiB tar overlap;
  free-space failure/staleness/race and below-threshold rounding; early writes
  beyond32MiB; dense/three-copy conversion, unqualified sparse copy, missing
  helper/fallback/key/feature proof; total memory/buffer/tmpfs double counting
  and undercounting; account/profile/package predicates; any install/launch
  dispatch attempt; caller races, missing observations, absolute deadlines,
  forced cleanup failure and refusal to reuse. Retain real v2 copier drift,
  mount flag and VM regression coverage. Fixtures provide no native proof.

No implementation should be recommended for an already impossible dense
success path. The executable names above identify a future review surface,
not changes authorized or made by this request.

## Root review checklist and exact remaining capability gaps

- [ ] Keep current default rejection, or explicitly select the *separate*
 7.5GiB/6GiB generation; do not reinterpret the old2GiB contract.
- [ ] Obtain Google Emulator build13610412 source/config/dependency provenance,
  or explicitly retain that gap for a bounded exact-binary measurement decision.
- [ ] Qualify a sparse initialization/QCOW2/copy path whose simultaneous
  allocated pages, helper memory and metadata fit. A dense path fails; absent
  helper/fallback/free-space proof remains rejection.
- [ ] Prove joint host copier/controller and OCI accounting plus exact source
  archive phase separation, or reject the proposed whole-job budget.
- [ ] Validate precreation reserve/observation semantics and actual filesystem
  accounting; no general available-space or host-capacity census substitutes.
- [ ] Complete marker-aware source implementation and independent review,
  rootfs/CPython, builder, normalized system-image and other unchanged gates.
- [ ] Review the fixed no-app compatibility operation and clean-state parsers,
  then separately decide any build/activation/original-caller admission.

Owner: existing deployment integration source/provision owner, with Root
selecting design and later authority. Google Android Emulator release/build
provenance is the missing authoritative upstream input, not a request for a
product feature upstream. The missing technical capability is a proven bounded
initialization/copy/accounting path for this exact binary/layout within the
unchanged ceilings. Both currently available concrete profiles remain rejected
as usable configurations; the sparse alternate is only a conditional design.
No generic Human approval or license barrier is inferred.

## Verification

The companion provenance records source-defined constants, exact rational
arithmetic and assertions for every budget total, source and retained-evidence
hashes, and both checkout revisions. All22source/65intake members and the
sealed a283 source-evidence collection remain unchanged. The source cohort's
12requests and all material cohorts remain closed; no new counter or limit was
created. Checks are static/diff/hash/arithmetic only, with no SDK, filesystem
allocator, downloaded executable or test-suite run. Only this proposal and its
own provenance are committed; unrelated edits are preserved.
