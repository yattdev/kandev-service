# N450: inert Android execution-envelope repair candidate

Native execution is **UNADMITTED**. This is a source-only review candidate for
Support request `15757af4-9e3e-4c2d-87b1-f2f8e4f2777c`, not an installed runner,
permission grant, retry of the rejected preflight, or qualification of a device.

Deployment base: `41cba7abb23aa3b62591f1a97e8361907aa140a8` on `main`.
The source checkout was also inspected at
`cfd6bdf65ae6f631d7701c105791a099c0325cc3`; the previous qualification examined
cached canonical `upstream/main` at
`9c5ca21a4059dd98d32e800029a95ebc7125af9c`. None identifies a deployed binary.
This candidate changes no existing runtime file, Dockerfile, Compose file,
entrypoint, profile, registration, broker dispatch, or worker policy.

## Implemented source slice and its limits

`scripts/kandev-android-envelope-policy.py` is a pure policy checker and budget
arithmetic module. It has no process, socket, Docker, device, filesystem-read,
timer, authentication, evidence collection, or launch interface. Direct execution
exits unsuccessfully. Even a passing synthetic review returns
`native_execution=UNADMITTED`, `runtime_attested=false`, and
`launch_authorized=false`. Supplied dictionaries are not trusted evidence.

The tests exercise the measured unlimited limits, individual over-limit values,
wrong owner/session/job/payload, missing containment fields, excluded serials,
shared ADB, extra writable mounts, combined output exhaustion, and deadline
boundaries. They run no Android or other workload. Run this bounded test alone:

```bash
timeout 30s python3 -I -B tests/test-android-envelope-policy.py
```

This implements the independently testable policy slice. The actual executor
adapter, finite Android entrypoint, immutable Android payload, and kernel/runtime
acceptance remain provisioning work. Passing these unit tests is not evidence
that any of those components exists or that the current task is bounded.

## Reuse and source ownership

Reuse the deployment's existing worker caller authentication, original-peer
pidfd/launch binding, selected-source sealing, exact job ledger, OCI containment
checks, and identity-scoped cleanup. Relevant integration points:

- `scripts/kandev-agent-guard`: existing outer launch registration.
- `scripts/kandev-agent-docker-broker`: existing authenticated worker dispatch.
- `scripts/kandev-test-worker.py`: `Service.handle`, `Runner.run`, `Runner.prove`,
  `Runner.cleanup`, and accepted native-launch verification.

No new generic controller service or new lease protocol is proposed. Add a
closed Android job kind to the existing worker only after separate review;
preserve the existing VM runner contract and every unrelated fix. Do not treat
`run --image` as an Android runner selector: that option supplies guest image
assets under the current fixed VM runner, not an alternate execution plane.

The current worker is useful implementation material, not an immediately usable
Android route. Its 12-GiB writable work disk and fixed guest payload cannot be
inherited unchanged into this 8-GiB Android scratch contract. A generic Kandev
process start, direct wrapper launch, or unfiltered Docker command is not the
proposed admitted operation. No Kandev upstream feature change is required by
this proposal; the owner is the deployment integration repository.

## Immutable payload and exact custody

Provision one pinned Linux/amd64 glibc Android runner image with a finite,
fixed-action entrypoint. Do not nest the Android emulator inside the existing
test-worker VM: that would require separately qualified nested virtualization.
The Android emulator runs directly inside the OCI boundary with only `/dev/kvm`
passed through, matching the existing worker's KVM containment pattern.

Its reviewed payload manifest must pin the runner OCI digest, entrypoint/policy,
full emulator/QEMU/shared-library closure, platform-tools, system image, AVD
configuration, and blank userdata seed. Prior installed-component reference
pins are Emulator 35.6.11/build 13610412 frontend
`c3f3a3eb48e1076e05f6afa2646bb2f02695f27ef37ad1d7d5547cce5782855b`
and platform-tools 36.0.0 ADB
`372d800c04c3272729afade8a85d95a70fb1c7e74062d9ab17a92eb7b618096c`.
Those two hashes alone do not pin the runtime closure. No image or full payload
digest has been provisioned; placeholder digests must never authorize a job.

Use a sanitized AVD definition and newly generated userdata/cache/ADB keys
inside the private scratch mount. Mount no host AVD, Android home, task source,
credentials, Docker socket, display socket, or existing runtime. Transfer only
the sealed APK and fixed offline-screen instructions through the existing
bounded worker input transport; reject symlinks, special files and changed bytes.
SDK/system-image licensing and availability must be settled by the deployment
owner before packaging. No download is part of runtime admission.
Construct the entrypoint environment from reviewed image constants only; do not
inherit task HOME/config/proxy values, credentials or provider settings. A new
runner environment is not permission to spoof a source profile or caller.

Derive task/session/workspace/root/launch incarnation from the existing verified
original-peer binding, not environment values or caller-supplied IDs. Compare
against the incident's exact task/session/candidate/APK in the policy module.
Root must separately review a new session if the original one has ended.
Record the immutable container ID, image ID, unique job UUID, original launch
identity, namespace identities, cgroup identity, pidfds/start identities of the
finite entrypoint/ADB/emulator, and hashes of input/payload/policy. Labels help
correlate these handles but do not replace broker custody checks. Revalidate
the original caller while accepting inputs, before start/app initialization,
during execution, before delivery, and before exact cleanup. Never accept a
Coordinator relay or transferred caller registration.

## Enforcement design

| Boundary | Required mechanism and check |
| --- | --- |
| CPU | Job subtree `cpu.max` quota/period <= 2, e.g. `200000 100000`; read back the finite job leaf and ancestors. All entrypoint, ADB, emulator and capture descendants stay in it. |
| Memory/swap | `memory.max <= 4294967296`, `memory.swap.max = 0`. OCI memory and combined memory+swap both 4 GiB. No writable cgroup control path for the job. |
| Processes | `pids.max <= 128` for the same subtree, not a per-process RLIMIT. |
| Scratch | Read-only root plus `/scratch` tmpfs <= 7 GiB and `/dev/shm` tmpfs <= 64 MiB. All other user-writable data paths point into `/scratch`; reject any extra writable data mount. Sum stays below 8 GiB. |
| Outputs | One 50-MiB ledger shared by stdout, stderr, emulator/ADB/logcat diagnostics, screenshots, other artifacts, transport copies and receipts. Reserve 64 KiB for terminal reporting first; charge every chunk before storing/sending it. No Docker logging (`log-driver=none`), uncapped file sink or per-stream reset. |
| Time | One monotonic whole-job origin before sealing/allocation; prepare <= 90 s, startup <= 180 s, run <= 600 s, cleanup <= 30 s, whole <= 900 s including teardown. Each phase obeys both its own deadline and the remaining whole budget. Reserve cleanup time before every non-cleanup phase. |
| Networking | Create with `network=none`, private namespaces, no extra interfaces, published ports, proxy sockets, host binds or inherited connected FDs. Verify configuration before start; entrypoint independently verifies its own isolated namespace before starting ADB/emulator. Keep this boundary through app initialization and teardown. |
| Privilege | UID/GID 1000, drop all capabilities, no-new-privileges, read-only root, default enforced seccomp/AppArmor, only KVM extra device, private PID/IPC/cgroup namespaces, restart disabled. No privileged mode, policy loosening, host namespaces or host control endpoints. |

Tmpfs bytes count against the 4-GiB memory limit: these are upper bounds, not a
promise of 7 GiB usable storage or successful boot. Read-only engine-generated
files and default device/proc mounts must not introduce additional user-writable
data paths. If the runtime cannot meet that mount contract, reject provisioning.

ADB listens only at `127.0.0.1:5037` inside the job namespace. The fixed emulator
uses console/ADB pair 5580/5581 and serial `emulator-5580`, never 5554 or 5556.
The same numbers may exist elsewhere without a collision because no host ports
are used or inspected. Run ADB as a supervised foreground child and target its
exact server and serial for every operation. Neither `--one-device` (USB scope)
nor `adb -s` alone establishes emulator custody. All control stays inside the
finite job; the caller receives bounded artifacts, not a host ADB connection.

No-egress depends on containment before either guest boot or app initialization,
not airplane mode, the placeholder URL, delayed OneSignal shutdown, DNS failure,
or an attempted public-network request. The first action is an offline/no-account
screen. Synthetic sync is a later, separately reviewed job; it grants no network
exception to this offline profile.

The existing SDK versions and host KVM path are compatibility references only.
Future isolated acceptance must establish KVM permissions without new host
privileges, the pinned system-image ABI, glibc/library dependencies, software GPU,
headless operation, and boot within the fixed CPU/memory/time budget. Start with
2 virtual cores and at most 2 GiB guest RAM. A boot failure is a failed candidate;
do not widen limits or borrow a running emulator to obtain a pass.

## Fail-closed lifecycle and teardown

The existing broker must own the whole deadline, original-peer liveness and
aggregate output sink. A finite PID-1 entrypoint must independently handle EOF,
signals and the remaining absolute deadline. It exposes no arbitrary shell or
post-start network/configuration action. Neither component is implemented here.

On lost caller, mismatched custody, exhausted budget, deadline, malformed input,
or unexpected child exit: stop app/control actions immediately, close producers,
TERM exact owned children, and force termination of the exact container/cgroup
within the reserved 30 seconds. Use handles and the original ownership tuple,
not PID/port/name searches. Do not reset a deadline at a phase transition.

Verify all descendants are gone, the owned cgroup is empty, and the exact job's
scratch namespace has been destroyed before declaring cleanup successful or
returning a successful QA receipt. Export remaining bounded evidence before
destroying tmpfs; never delay termination to finish an export. If forced cleanup
cannot be verified (including daemon failure), record `UNSETTLED`, retain only
the exact nonsecret handles needed by the existing worker recovery path, fail
the job, and refuse reuse/retry. Never claim a hard teardown guarantee from a
successful signal/API acknowledgement alone. New jobs must not bypass an
unsettled job's existing concurrency reservation.

## Deployment-owner handoff and separate original-caller acceptance

Missing deliverables are named: **Android worker adapter**, **finite Android
entrypoint/watchdog**, and **pinned Android payload**. These need a separately
reviewed source/provisioning phase; Root retains activation/admission. This
patch alone supplies no callable installed operation and changes no registry.

1. Review this commit and the three missing deliverables. Pin the complete
   payload and reviewed source; preserve the old worker's behavior. Complete
   synthetic adapter tests for original-peer rejection, identity races, added
   mounts/sockets/interfaces, shared controls, output floods, deadline expiry,
   EOF/caller death, failed forced teardown and exact-only recovery.
2. After Root separately authorizes provisioning/activation, use the existing
   original-task worker transport, with one bounded acceptance attempt. This is
   a new operation after repair, not a retry of the unchanged N450 preflight.
   Require source/installed/loaded policy and payload equality and exact active
   caller binding. Review the returned observed execution plane; do not replace
   it with a selected profile name. Bound admission metadata to 30 s/64 KiB.
3. Admit the container only after exact config/cgroup/mount/namespace checks;
   do not install or initialize the APK on any missing/unknown observation.
   First run the reviewed finite envelope acceptance action with a synthetic
   APK: verify private ADB/serial/process custody and startup, aggregate resource,
   scratch/output, deadline and cleanup enforcement inside the new job only.
   Use no host/device census and no public-network probe. Fail on truncation,
   dropped evidence, fallback, any inequality, or unverified teardown.
4. Only following acceptance and Root's separate candidate admission, seal and
   rehash candidate `351de0b0d7ce3d80e91331f684d98812a125348f` / APK
   `f1b434a13a688825e8934d9645acc8c99a632e5afa6ace62346b64c6d9513767`
   and perform the fixed offline-screen job. Report native evidence and exact
   teardown outcome; no connected fallback or synthetic-sync admission follows
   automatically. Touch no existing emulator or shared ADB state.

All steps above are review instructions, not actions performed in this request.
