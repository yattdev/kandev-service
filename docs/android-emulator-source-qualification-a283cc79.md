# N468: exact emulator empty-data source qualification

Request `a283cc79-5430-496d-9f55-73cc9950d9c5`. Documentation base:
`12d619c3f05ba3cd472bfa6351b4b9c0b06055a1`; unchanged executable closure:
`695baa2f97e4307f53c3d8c357d1219b48612f58`, replay SHA-256
`ea084b4e90cfc2fa038c6ae035fe038c055d2eb39ae4f21f3ecffb3c78b8bab8`.

## Qualification result

**UNKNOWN for exact Emulator35.6.11/build13610412 with API35/default/x86_64
revision2 and the fixed flags.** The official release-family source collected
below recognizes the marker, but no source manifest/tag/attestation mapping the
publisher build to that exact source commit was established. This report does
not promote a source observation into a publisher-binary compatibility claim.
A remains conditionally selected, default-reject and **UNADMITTED**. B generation
is deferred and is not a fallback.

There is also a material conditional obstacle in the inspected source: fresh
API35 startup clamps userdata to 6 GiB, then can require 7.2 GiB free before
creation. The current candidate's `/scratch` is 7 GiB before other files. If the
publisher binary follows that path, the compatibility job must reject within
the unchanged envelope. Do not increase storage, precreate a data file to skip
the check, or remove wipe/read-only flags to make it pass. Exact applicability
to build13610412 remains unproved.

## Official source and publisher binding

The frozen publisher inputs establish Emulator35.6.11/build13610412, frontend
SHA-256 `c3f3a3eb48e1076e05f6afa2646bb2f02695f27ef37ad1d7d5547cce5782855b`,
full publisher ZIP SHA-256
`2fe2b56fe93ce75e1d478a40162131381d911c355efeaedb54dd1e0d0897a5cf`,
and normalized tar
`d9e597f5cb9ca3abeb3ae53e05c47716a5ae7342ecb7046dfebfa84d1a1cc8c1`.
Those are binary/package identities, not source revision identities. Retained
`emulator/source.properties` explicitly names revision and build ID, but not an
AOSP source commit. A narrowly inspected archive filename inventory did not
supply a build manifest; this is not proof no such provenance exists elsewhere.
No binary was executed and binary strings were not used as source binding.

Official lookup
`https://android.googlesource.com/platform/external/qemu/+refs/heads/emu-35-6-release?format=JSON`
resolved to **`deff40fe1493868e563aa240f3b8cc5c5f4300d4`**. Its immutable
commit metadata names tree `f49825e46ce335e7f129938d74df17b986dfd5a3`,
parents `9812254b3998761c77f851c06b618a75522bf9b1` and
`d09df5c21c766cd56b68e998821e936cd5290b70`. Commit time is March 20, 2025;
the message describes a snap for build13243359 into `emu-35-6-release`.
Neither that build number nor the branch name binds publisher build13610412.

The final allowed request, official tag-prefix lookup
`https://android.googlesource.com/platform/external/qemu/+refs/tags/emu-35.6.11?format=JSON`,
returned HTTP200 with an empty object. It does not establish absence of every
possible upstream tag, build manifest or alternative provenance route. No
repository clone, other release, mirror or extra lookup was attempted.
The retained image metadata's minimum emulator29.1.11 and its `b/326479561`
marker reference likewise do not prove compatibility.

The precise missing provenance input is the **Google Android Emulator release/
build owner's source manifest for publisher build13610412**, mapping its QEMU
revision and relevant build configuration/dependency revisions to the shipped
archive. Deployment integration owns requesting/validating that public evidence;
it cannot infer it from a family branch. No such manifest was established in
this finite cohort. Matching source for filesystem helpers, feature defaults
and ADB key-path resolution is also needed for a full static behavior chain.
These are qualification gaps, not a requirement for product changes upstream
or permission to contact an authenticated build service.

The selected AOSP ZIP remains exactly 782,404,023 bytes, SHA-256
`6dd7de33e63ef105cf2fabea6badda1dbe7665c96d8908e5f6e1407e63ff4556`,
published SHA-1 `2d857d170c0d1b827149565da34b3383e5306f7f`. No
`userdata.img` exists in its retained inventory. Its 107-byte marker hash is
`e4dc7c33a83013f3d9eb9b5a5693c912e83a9c7f978933b5c7600039dbfde903`.
The marker is not relabeled as an image and no normalized system-image or
userdata image was produced.

## Static behavior, with exact paths and line bounds

All observations below apply only to collected commit
`deff40fe1493868e563aa240f3b8cc5c5f4300d4`. Gitiles TEXT bodies were decoded
as Base64 without executing them. Line numbers refer to decoded bytes, not the
Base64 response. Full bodies, transport headers and hashes are retained in the
private evidence stage named in the provenance manifest.

| Source | Lines | Observation and boundary |
|---|---:|---|
| [android-qemu2-glue/main.cpp](https://android.googlesource.com/platform/external/qemu/+/deff40fe1493868e563aa240f3b8cc5c5f4300d4/android-qemu2-glue/main.cpp#472) | 472–498 | `creatUserDataExt4Img` checks for `empty_data_disk` in the data directory and excludes the Pixel Fold predicate. The selected branch calls empty-ext4 creation with `disk_dataPartition_size`; the other branch creates an image from the directory. It checks resulting file size, deletes a failed result and returns false. Marker recognition is affirmative at this source commit, not at the unbound binary. |
| Same file | 432–469 | `prepareDataFolder` copies initial data and obtains/generates ADB keys through helper paths. Their resolution/credential isolation was not fully traced. A future job must use only fresh job-owned state; this report neither accesses keys nor authorizes host-key reuse. |
| Same file | 564–616 | `createUserData` gets the initial directory, prepares it in a writable data path, attempts creation, deletes the temporary directory and can convert to QCOW2. If creation fails it may try an existing initial image. Wrapper/return behavior is not a sufficient fail-closed end-to-end proof. A's implementation must explicitly reject unintended fallback or missing/invalid output. |
| Same file | 529–560; 2491–2495 | Conversion invokes a bundled `qemu-img` process and uses a temporary QCOW2 path. Those descendant processes and simultaneous file footprints belong inside existing limits. A does not imply initialization involves no helper executable; it avoids adding a separate offline generator. Helper implementations/libraries and conversion error handling remain to qualify. |
| Same file | 1822–1827; 1853–1874 | Read-only disables restart, creates a temporary hardware INI, sets multi-instance/read-sharing state and disables snapshot saving. This is not a kernel read-only/no-write guarantee for all data paths. Fresh private AVD, namespaces and mount limits are still required. |
| Same file | 2210–2237 | Pstore is created under AVD data; first-time setup is wipe requested or data image absent. Account for these writes before application initialization. |
| Same file | 2239–2417 | Downloadable/local-snapshot feature branches can manipulate firstboot paths. Fixed no-snapshot flags alone are not static proof these branches cannot import state. Initial snapshot inputs and effective features must be checked/default-rejected. |
| Same file | 2419–2437 | For first setup, API>=24 **or** PlayStoreImage raises data size below 6 GiB to 6 GiB and writes config. `PlayStore.enabled=false` does not bypass the API>=24 condition in this source. |
| Same file | 2439–2469 | When data path is absent, free-space test requires 1.2 times the chosen data size. If querying free space fails, source assumes enough space. The outer boundary must never treat that assumption as resource admission. |
| Same file | 2496–2501 | Calls initialization and aborts on nonzero return. Other paths/output validity still need proof; success status alone does not establish clean state. |
| [android/android-emu/android/main-common.c](https://android.googlesource.com/platform/external/qemu/+/deff40fe1493868e563aa240f3b8cc5c5f4300d4/android/android-emu/android/main-common.c#971) | 971–1037 | Missing data image selects a default writable AVD path and sets wipe. Explicit initdata must exist. Wipe forwarding depends on DownloadableSnapshot. Configured data size/partition-size is processed here, but the later 6 GiB clamp above can override it. No `-partition-size` workaround is established. |
| Same file | 1233–1235 | API>=33 enables userdata QCOW2. Raw+temporary/overlay amplification must be measured; sparse logical size does not establish peak allocation. |
| Same file | 1927–1945 | `-no-snapshot` sets no-load and no-save; comment notes dynamic console snapshot operations are separate. Private console/closed control behavior must still be proved. |
| Same file | 1947–1983 | `-no-snapstorage` clears supplied snapshot/storage choices but actual code sets no-load for historical compatibility. Combined fixed flags and namespace/custody controls are required; the preceding comment is not proof all dynamic snapshot paths are disabled. |
| [android/emu/avd/src/android/avd/info.c](https://android.googlesource.com/platform/external/qemu/+/deff40fe1493868e563aa240f3b8cc5c5f4300d4/android/emu/avd/src/android/avd/info.c#1434) | 1434–1458 | Writable/default image paths come from AVD content; initial image/directory paths use content/SDK helpers. Imported image-name mapping/helper implementations were not fully collected. Exact final path resolution remains unqualified. |
| Same file | 1858–1869 | Data-size changes are persisted to config. AVD config can change during initialization even with a fixed starting template. Bound and observe final effective values. |

Decoded source SHA-256 values:

- `info.c`, 65,609 bytes:
  `5e2cc773310177448915b2d7599cacc5fb2323459cccadb00f3f41ebb24b09e8`.
- `main-common.c`, 80,960 bytes:
  `932ba0a29ae7fed3e49a38ca734fbe296e73088c434a30f705ebbeccc85e71d4`.
- `android-qemu2-glue/main.cpp`, 140,396 bytes:
  `649e1c26e6f60fe541db34fd7338ccb61aa8b00f166b73bceeb86f22d05e4168`.

### Conditional sizing implication

Six GiB is 6,442,450,944 bytes. The branch's 1.2 safety factor asks for about
7,730,941,133 bytes (7.2 GiB) free. Current `/scratch` cap is 7,516,192,768
bytes (7 GiB), with total writable mounts below 8 GiB. Thus a successful free
space query at a fresh absent userdata path under those conditions would reject
before creation even before APK/AVD/log overhead. This is a conditional source
prediction, not an observed native failure. Do not assume sparse files solve a
pre-creation free-space comparison or infer RAM use directly from logical size.
If pinned-binary binding confirms this behavior, keep A rejected under the
current design until Root reviews an explicit source/design response; there is
no authorized capacity increase or alternative SDK/image here.

## Later proof design, without an application-run prerequisite

A safe compatibility-only job can be designed from these hypotheses; it does
not require a prior successful application run. Its admission is a separate
Root decision after implementation/material/kernel prerequisites, not a
current operation. It must use the existing original-caller binding, exact
source copier and pinned local image; no relay, generic command or new service.

1. Independently review the future strict v2 implementation and complete
   material closure. Seek the exact official publisher build/source manifest
   or equivalent provenance. If unavailable, preserve UNKNOWN statically and
   let Root explicitly decide whether a bounded black-box compatibility-only
   measurement of the exact hashed binary is warranted. Such a measurement
   cannot manufacture upstream source provenance.
2. Admit only a task/session-owned fresh envelope with effective CPU<=2,
   RAM<=4GiB, swap0, PIDs<=128, scratch<8GiB and bounded output<=50MiB.
   Verify no-egress/read-only inputs/private namespaces and custody **before**
   ADB, emulator, initialization helpers or guest boot. No shared catalogue,
   ADB, existing AVD, snapshots, host credentials or other task state.
3. Use the fixed `-read-only -wipe-data -no-snapshot -no-snapstorage` settings,
   fresh AVD template and private paths. Other existing headless/no-metrics/
   CPU/memory flags remain fixed. No additional flag or feature override is
   qualified by this report. Specify unsupported feature/device predicates,
   absence of initial userdata/snapshots and helper/tool paths in the reviewed
   implementation. Do not precreate a fake image to bypass first-time checks.
4. Run compatibility initialization/boot only. Do not install or launch the
   application, invoke app constructors, contact endpoints or require account
   credentials. Observe bounded logs, effective data size/config, created file
   types/paths/ownership and peak allocated scratch, child handles/helpers,
   readiness and clean initial-state observations. Bound every observation;
   do not dump userdata or census unrelated processes/devices. Define fresh
   account/state predicates before admission; boot success alone is insufficient.
5. Treat marker ignored/rejected, 6GiB/space amplification, foreign paths or
   keys, prior data/snapshot restoration, unintended legacy-image fallback,
   feature ambiguity, resource/clock/output exhaustion and unverified cleanup
   as rejection. No automatic B, SDK change or flags/privilege weakening.
6. Anchor startup<=180s, run<=600s, whole<=900s and cleanup<=30s to original
   admission; compatibility initialization gets no fresh clock. On EOF/caller
   loss, tear down exact owned handles. Unverified cleanup remains UNSETTLED
   and refuses reuse. Record failure as useful compatibility evidence; no app
   run is required to finish this gate. A separately reviewed app proof follows
   only if Root accepts compatibility, freshness and isolation evidence.

Still unresolved: exact source-to-build binding; uncollected image-name/path,
filesystem-helper, key-path and feature-control implementations; pinned-binary
marker/sizing/flags behavior; clean initial-state predicates/results; full
kernel/cgroup/mount/private-ADB/port/process custody; rootfs/CPython and builder
materials; normalized system-image/data contract and eventual implementation;
all actual deadlines/output/peak-storage/teardown results. No output image,
material pin or runtime attestation is invented. No license barrier was inferred.

## Finite collection and immutable inputs

One new private source-evidence cohort was admitted, with its own monotonic
origin and no old-cohort resumption. Exactly **12 HTTPS requests** were used,
including one HTTP404 for a guessed `.cpp` filename. The single explicitly
permitted alternative was a directory lookup, followed by confirmed filenames;
the failed path was never retried. There were no integrity, framing, size,
deadline or TLS failures and no redirects/delegations. Collection closed on
exhausting the request allowance; no further request is authorized.

Raw HTTPS bodies: **382,624 source bytes** (Gitiles Base64 transport) and
**11,289 metadata bytes**, under 256MiB/4MiB. Decoded copies and all stage
files count toward 512MiB scratch. Review text, line excerpts, receipts and
object-transport evidence remain under 2MiB. Full content-length/framing,
status, available cap, URL, timestamps and TLS/credentialless facts were
persisted before body reads. No downloaded content was executed. The source
client and exact terminal receipt are hashed in the provenance manifest.
Whole admission-to-sealing elapsed time is recorded there; no clock was reset.

All 22 original source-closure files and all 65 members of four frozen intake
stages are verified against their frozen manifests; the companion provenance
records the unchanged-input check. They
are read-only evidence references, not copied into source scratch. Reused
publisher archives were inspected only as data. No runtime query, network
probe, material intake, build, install, activation, source change or suite rerun
occurred. The two accepted inert tar pins and four unresolved material fields
remain as before. The original N450 rejection and excluded existing resources
are untouched.

## Prior docs acceptance: inert Git-object transport

`android-emulator-source-qualification-a283cc79.git-objects.json` carries eight
public committed objects: exact `12d619c3f05ba3cd472bfa6351b4b9c0b06055a1`
and parent `695baa2f97e4307f53c3d8c357d1219b48612f58`, both root trees,
both docs trees, and the two added docs blobs. Raw canonical payloads are
Base64-encoded with sizes and SHA-256; Git SHA-1 IDs are independently checked.
The artifact verifies that only the docs root entry changes and exactly two
regular docs blobs are added, with no other removal/change. Unrelated tree
entries are opaque public object-ID equality evidence, not exported contents.

Root can verify every object hash, parent, tree and exact two-doc delta with
ordinary local byte/hash parsing after the reviewed inert-file handoff. It
needs neither host Git nor access to `.git`, the Docker socket or wider host
paths. Artifact verification instructions are embedded as data, not a new
execution/transport API. This is the same regular-file artifact workflow used
for the supplied docs; recipient pickup itself has not been exercised here.
If the current reviewed recipient transport cannot copy this exact artifact,
that transport limitation must be reported rather than bypassed. No permission
expansion or retry of Root's denied host-Git operation is requested.

## Review disposition

This qualification is complete as a source-evidence report with an explicit
UNKNOWN exact-build result. Root must independently review it before any
implementation. The existing deployment source/provision owner should next
obtain official build13610412 source provenance, or return that precise
unavailable input to Root for a bounded compatibility-only design decision.
The observed sizing/feature/initialization risks must remain rejection cases.
No app success is a prerequisite for designing that safe job. A conditional
selection is not admission, and B remains deferred.
