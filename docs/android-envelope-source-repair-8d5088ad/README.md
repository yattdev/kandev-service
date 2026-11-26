# N462 source correction — 8d5088ad-3bbc-44af-b949-240299287255

This is an uninstalled deployment integration review candidate above
`050d13bff80b1d32ade9f769684cbedfee8d17fc`. It fixes the two findings on that
head; the old 43-test acceptance does not approve this successor. Native
execution remains **UNADMITTED**, runtime_attested=false and
launch_authorized=false. No material staging, installed operation, worker,
engine, SDK, device, activation or deployment was accessed or changed.

## Findings and changes

**N462-F1 BLOCKER — confirmed and corrected.** The worker returns its selection
control identity as a tuple; JSON turns it into a list. The old helper forwarded
that list to the actual copier, whose tuple equality check rejected even an
unchanged legitimate control. The worker and its VM copy behavior remain
byte-identical. The Android exec helper now checks the complete decoded outer
selection schema and reuses the existing worker's v2 manifest loader to
revalidate the complete document, paths, command, owner/provenance, file and
directory identities, ancestor closure and accounting. It compares the entire
readmitted record against the wire record in canonical JSON, then passes the
loader's canonical tuple identity to the existing copier. It never merely
converts a supplied identity and trusts it. The unchanged parent owns original
peer and authority verification; its private pipe supplies the original record.
Changed controls cannot replace that record during revalidation. The original
copier repeats metadata, full control identity and digest checks, retaining
fail-closed behavior for drift after revalidation too.

`selected_copy` is the helper's actual admitted copy step, called by `copy`
after fixed source/path/custody checks. New tests call that same step with a
supported v2 selection generated and loaded by the real worker on an owned
TemporaryDirectory. They use the parent's JSON encoding, duplicate-rejecting
decoding, real archive copier and real APK archive reader. Only the inert
synthetic APK hash is substituted in a fresh in-memory adapter module; no
source/authority/path checks are mocked. No helper process is spawned.

The new regression methods cover successful copy/archive bytes, identical-byte
control identity drift, control byte drift, drift between revalidation and
actual copy, selected-file and ancestor replacement, and malformed/extra wire
fields, bool identities, invalid paths, command, owner and provenance changes.
The fixed helper hash and dependent source pins are refreshed.

**N462-F2 HIGH — confirmed and corrected.** `/scratch` and `/dev/shm` data tmpfs
now require `nodev` and `noexec`, in addition to the existing tmpfs/rw/nosuid,
capacity, aggregate accounting, ownership/access and namespace/cgroup checks.
The existing distinct `/dev` intrinsic-device role is unchanged. Four separate
negative tests remove each flag at each data mount from the existing
engine-faithful synthetic mountinfo fixture and require rejection. The valid
fixture already carries both flags. Fixtures provide no real engine evidence.

## Verification

Exactly one changed-suite attempt:

```sh
timeout 30s python3 -I -B tests/test-android-envelope-n452.py
```

Result: **53 tests, exit 0**, elapsed **489545689 ns** externally measured;
stdout **0 bytes**, stderr **152 bytes**. The raw stdout/stderr and measured
receipt are preserved beside this document. This includes ten new regression
methods above the prior 43; no old-suite rerun was substituted. No failed suite
attempt occurred or was discarded. No real helper spawn or workload ran.

## Complete recipient replay closure

Use `candidates/android-n452/replay.json` from the returned commit. Its file
list includes every changed file and unchanged code/test/doc dependency needed
for independent review and replay, with full bytes and SHA-256; its own digest
is returned separately to avoid self-reference. Each relative path must be a
regular, non-symlink file; verify size and hash before and after an independent
private copy and the bounded command above. Preserve the listed relative
layout: the test locates candidate/worker/policy files relative to itself.
Standard-library Python 3.11+ and `timeout` are the only replay tools. No
network, Android payload, engine, credentials or installed helper is needed.
The execution receipt remains historical owner evidence, not a recipe to run
its JSON as code. No original-caller preflight is part of recipient replay.

The six missing input pins remain null. Root must independently review and
replay this successor, reconcile any separate intake draft to this revised
source closure, and separately authorize any eventual payload build,
installation, activation and original-caller native admission. Earlier actual
engine mount/cgroup/UID/private-devpts and SDK liveness/cleanup prerequisites
remain unresolved; this source correction supplies no OCI or runtime proof.
