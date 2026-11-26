# N452 source implementation and payload intake

Native execution remains **UNADMITTED**. Original source base:
`024bbc5d18be9512634bf2886f3d896e26b0470f`. The F1-F4 source repair is based on
`1a2acc27c9d98b3580334e751eed11a57c01d396` for Support
`5fd898e5-5c85-4884-bdaa-cbe4f69c0d79`; see
[the repair dispositions](android-envelope-source-repair-5fd898e5/README.md).
This implements a source-only candidate; it does not
activate an installed operation or claim native QA. No existing deployment or
VM worker source is changed. The accepted N450 policy remains byte-for-byte
unchanged. Both checkouts were inspected; this work belongs to deployment
integration, not an upstream product implementation.

## Delivered implementation

The uninstalled sources live under `candidates/android-n452/`:

- `adapter.py`: closed `android-offline-screen-v1 --source-manifest <path>`
  dispatch, original-peer revalidation, selected APK-only sealing, existing
  Runner reservation/labels/immutable container custody, exact local-image
  inspection before reservation, unconditional `--pull=never`, strict pre-start engine
  readback, framed receipts, bounded capture/encoding and exact-ID cleanup.
  It shallow-copies the Runner so its bounded transport cannot change another
  request's VM transport. A failed or unknown create/removal remains UNSETTLED.
- `sealing.py` / `seal_exec.py`: an independently supervised, finite source-copy child running
  only the existing selected-source sealer. This isolates synchronous source IO
  from the broker's 90-second preparation timer. A fixed exec launches a fresh
  interpreter with three explicit pipe FDs, `close_fds=True`, no `preexec_fn`
  and a minimal environment. No Python/tar work occurs after a threaded fork.
  A lifetime-pipe/absolute-deadline watchdog in the fresh helper handles parent
  death. Original caller loss or the
  preparation deadline kills/reaps that exact child. Failure to reap retains
  its reservation; a PID alone is never accepted as a recovered handle.
- `entrypoint.py`: PID-1 finite supervisor, independent monotonic watchdog,
  self-only kernel/network/mount/descriptor checks before guest boot and again
  before APK installation, foreground private ADB, fresh AVD state, fixed APK
  install/launcher/screenshot actions, aggregate capture, exact child-group
  termination and bounded final framing. There is no caller argv, shell script,
  endpoint, ADB serial, environment or control-plane override.
- `provision.py`, `Dockerfile`, `avd-config.ini`, `inputs.lock.json`: offline,
  ADD-only payload definition and strict material lock. The stager seals pinned
  input archives before reading them, rejects traversal/links through parents/
  special files/setid/collisions, checks SDK binaries and factory userdata,
  normalizes tar metadata and emits identical contexts for identical inputs.
  No downloader, package manager, SDK command or Docker invocation is included.
- `semantics.py`: fixed SDK revisions/build/API/tag/ABI, package/source/build
  properties, image labels, rootfs manifest and ELF interpreter/machine/GLIBC
  symbol requirements. `mount_contract.py` defines the complete built-in mount
  roles and their access/capacity rules; it does not accept arbitrary rw mounts.

The payload must be Linux/amd64 with a minimal glibc/Python root filesystem,
Emulator 35.6.11/build 13610412, platform-tools 36.0.0 and a reviewed AOSP API-35
x86_64 system image/factory userdata. It runs directly in the OCI namespace
using only `/dev/kvm`, with software GPU and no host AVD/home/socket/source
mounts. Nested KVM and the old worker's 12-GiB disk are not used. Actual ABI,
KVM/group permissions and cold-boot compatibility are unqualified until a later
authorized build and isolated acceptance. There is no widening fallback.

## Fixed limits and evidence

The engine configuration requests two CPUs, 4 GiB memory with combined
memory+swap also 4 GiB (zero swap), 128 PIDs, no restart, read-only root, all
capabilities dropped, no-new-privileges, private namespaces and `network=none`.
The entrypoint independently requires finite matching cgroup-v2 limits,
nonwritable cgroup control, enforced default seccomp/AppArmor, only loopback and
no inherited sockets. Caller-defined bind mounts, published ports, alternate networks,
extra devices, proxy environment and shell overrides are rejected before start.

Writable data is limited to 7-GiB `/scratch`, 64-MiB `/dev/shm` and at most
64-MiB root-owned `/dev` tmpfs mounts, together strictly below 8 GiB;
`/tmp`, `/run`, HOME, AVD data, keys and APK are inside scratch. POSIX message
queue allocation and host core-dump output are disabled with zero RLIMIT_MSGQUEUE
and RLIMIT_CORE. Tmpfs consumes the
same 4-GiB memory budget, so these maxima do not promise usable capacity.
The `/dev` directory is root-owned mode 0755 and unwritable by UID 1000.
Private devpts kernel objects are constrained by memory/PIDs and a tightened
128-FD hard/soft limit per process. POSIX mqueue objects have zero quota.
Engine-managed hosts/hostname/resolver files must be root-owned 0444/0644,
<=64 KiB each and effectively read-only to UID 1000, even if their bind mounts
show `rw`. No caller bind is allowed, and unknown rw mounts still fail closed.
Actual runc devpts isolation, kernel charging, these built-in mount roles and
SDK liveness with the FD ceiling remain later native-acceptance prerequisites;
representative fixtures are not observations of an engine.

ADB uses job-local loopback 5037 and the emulator uses 5580/5581, serial
`emulator-5580`. Nothing inspects or operates 5554, 5556, host ports or shared ADB.
No-egress is established before guest boot and APK initialization; OneSignal,
the placeholder URL, airplane mode and a public endpoint probe are not gates.

One monotonic origin covers prepare <=90s, startup <=180s, run <=600s, whole
<=900s and teardown <=30s. The parent conservatively limits combined child
startup/run exchange to 600s; it never extends an absolute deadline from a
receipt. Cleanup transport reserves 5s of the 30s allowance for the existing
worker transport's process-reaping tail. The independent PID-1 watchdog bounds
each phase; caller EOF/signals stop the job and PID-1 exit fences its namespace.
Source-copy cancellation time is included in the same cleanup allowance.

Capture is deliberately limited to 8 MiB across all streams/artifacts; a shared
ledger budgets six capture/transport/encoding copies plus 64 KiB control below
50 MiB. Nothing resets a per-stream allowance. Docker logging is disabled and
the finite supervisor drains remaining child pipes under the cleanup deadline.
The only application artifact is a PNG screen; collecting it is not a native QA
pass or admission grant. Independent review must assess screen behavior.

Receipts bind the original owner/incarnation, job, APK, aggregate capture count
and observed boundary;
they include finite cgroup values, writable mount capacities, namespace IDs and
owned ADB/emulator PID/pidfd/start handles. Parent cleanup verifies old worker
labels, image and immutable container ID, force-removes only that ID, then
requires a successful exact-ID absence lookup. Errors/unknown state retain the
reservation and prohibit reuse. Actual kernel/engine cleanup behavior still
requires separately authorized acceptance; synthetic evidence does not attest it.

## Required integration review; nothing is wired or installed

The deployment owner must bind only these seams, not introduce another service:

1. At the existing native worker's **already verified original-peer** boundary,
   pass its `valid` closure, captured root/cwd, existing Runner and reviewed
   source provenance to `adapter.dispatch`. The wrapper must retain the existing
   peer FD, pidfd/launch/incarnation checks and recovered-service gate. Neither
   Coordinator forwarding nor an environment hint can construct this authority.
2. Supply approved image/payload/policy pins from root-owned deployment policy,
   and verify the installed/loaded adapter, sealer, entrypoint and worker sources
   against the reviewed closure. No caller-chosen pin, path or hot-loaded task
   module is permitted. Current `Service.handle` remains closed to this action.
3. At the existing `Runner.recover` per-job branch, route Android jobs to
   `adapter.recover_job` and **continue** afterward; leave VM jobs on their exact
   old branch. A pending/lost source-copy handle stays UNSETTLED: do not invoke
   old VM cleanup or unlink its archive. This conservative recovery hook is part
   of the candidate and cannot be omitted when later reviewing installation.

These are uninstalled Python seams, not a supported current task command. The
source factory and synthetic port injection do not authenticate anybody. No
live dispatcher, guard, registry, profile, provider sandbox, or image was changed.
Installation must preserve the existing worker's fixes and establish new
source/loaded bindings; it is not an instruction to hot-load this checkout.

## Precise payload input dependency and central-intake handoff

`inputs.lock.json` names **every required material**. All source hashes and the
two known SDK frontend hashes are concrete. The following values deliberately
remain null because neither artifacts nor their reviewed hashes were supplied,
and this request prohibits obtaining them through downloads/builds/runtime reads:

| Missing pin | Owning input |
| --- | --- |
| `artifacts.rootfs.tar` | Canonical minimal Linux/amd64 glibc + CPython rootfs; no credentials, setid files or device nodes; `/tmp` and `/run` are the specified image-root symlinks. Flatten hardlinks when producing the canonical archive. |
| `artifacts.emulator.tar` | Full pinned SDK emulator/QEMU/library closure, with paths rooted at `emulator/`. |
| `artifacts.platform-tools.tar` | Full pinned platform-tools closure, paths rooted at `platform-tools/`. |
| `artifacts.system-image.tar` | Reviewed AOSP API-35 x86_64 system image; image files directly at archive root. |
| `binaries.opt/android/system-image/userdata.img` | Factory blank userdata from that exact system image, never an existing AVD's userdata. |
| `builder_sha256` | Exact independently reviewed offline image builder toolchain. |

The deployment owner's central intake must supply those immutable artifacts,
license/provenance/blank-seed review and six hashes, then review the completed
lock. `provision.validate/stage` rejects any missing/null/zero pin before making
a usable context. No placeholder is an OCI digest and none authorizes execution.
The artifact stager itself performs no build. Its private incomplete staging
directory on failure must not be used as a build context.

The revised lock also fixes semantic inputs. Canonical SDK/system-image archives
must include version-bound `source.properties`, `package.xml`, and system-image
`build.prop`. If published archives omit package metadata, intake must separately
review and record its derivation from checksum-bound official release metadata;
there is no SDK-manager invocation or silent metadata fabrication. The rootfs
must contain `etc/kandev-android-rootfs.json` declaring Linux/amd64, glibc,
the glibc version/path, `/lib64/ld-linux-x86-64.so.2`, CPython and its complete
version (minimum 3.11.0). Offline ELF checks resolve only sealed in-image links,
require ELF64 little-endian x86_64 and the selected interpreter, and check needed
GLIBC symbol versions against the supplied libc. Metadata validation is not an
execution-based ABI test. Drafts/materials bound to the old 1a2 source must be
reconciled to this revised closure before use; this repair does not edit them.

After material intake, a separately authorized build can call
`provision.stage(repository, approved_inputs, new_private_destination, lock)`.
It emits canonical `rootfs.tar`, the ADD-only Dockerfile, an exclusionary
`.dockerignore`, build lock and a payload-manifest hash, with `oci_digest=null`.
Use the pinned offline builder, linux/amd64, SOURCE_DATE_EPOCH=0, network disabled,
no pulls and no provenance/SBOM side fetch. Record the actual resulting OCI/image
IDs and complete closure in a reviewed build receipt. Image reproducibility
across builder versions is not claimed; the builder itself is an input pin.

## Recipient replay and later original-caller acceptance

`candidates/android-n452/replay.json` is the complete replay closure, including
the unchanged existing worker and N450 policy. Its file records have byte sizes
and full SHA-256 values. Copy only those regular files into a new review root,
preserving relative paths; lstat/hash all files before executing any test. The
manifest's own hash is returned separately with the terminal result.

On Linux with CPython 3.11+ and stdlib only, from that review root run exactly:

```bash
timeout 30s python3 -I -B tests/test-android-envelope-n452.py
```

The new tests use a new private temporary ledger, the real existing Runner's
reserve/create/owned behavior, an in-memory engine, substituted kernel syscalls,
synthetic clocks/children and tiny synthetic archives. They do not invoke
Android, KVM, ADB, Docker, a backend, source-copy exec, a live registry or the
accepted 13-test suite. They cover closed dispatch, original-peer/custody races,
pre-init gate order, fields/mounts/interfaces/sockets, output accounting,
absolute phase deadlines, EOF/caller death, blocked source-copy cancellation,
failed forced teardown, recovery/refusal to reuse and deterministic provisioning.

After independent review and input/build completion, Root must separately
authorize installation/activation and then a new **original-caller** acceptance
attempt. That future proof must establish source/installed/loaded/payload
equality, the actual execution plane, effective kernel limits, isolated ADB and
process custody, deadline/output failure behavior and verified teardown before
the real APK is admitted. It must first use the reviewed synthetic acceptance
payload inside a fresh job, with no public-network probe or borrowed runtime.
No replay of N450, connected fallback, sync-fixture admission, task relay or
one-off Android operation through Support is authorized by this source result.


## N462 successor source correction (8d5088ad)

The independent review of `050d13b` confirmed a JSON identity representation
failure in Android source sealing and missing `nodev`/`noexec` checks on its two
data tmpfs mounts. Both are corrected in this successor; see
[the findings, exact synthetic results and complete recipient closure instructions](android-envelope-source-repair-8d5088ad/README.md).
The worker/VM implementation remains byte-identical. Exactly one changed suite
passed 53 tests; Root must independently review/replay this revised head again.
Six material pins remain null and separate intake drafts require reconciliation
to the refreshed source pins. Native execution remains UNADMITTED; no installed
or runtime operation was supplied.
