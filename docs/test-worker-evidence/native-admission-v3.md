# Local native admission repair

The reviewed generation-3 client, worker and operations plugin are installed.
The first compatibility acceptance covers only the existing INATrace MAIN.
Native owner qualification and product tests remain pending. No Kandev core
patch or binary overlay is installed. Draft core patches were withdrawn and
archived outside the deployment checkout.

## What changed

The local registrar now uses executors_running.agent_execution_id instead of
the stable session inventory ID. It resolves existing upstream
original_workspace_path only when it exactly agrees with the session and
environment workspace records, then verifies canonical path and inode custody.
Optional Git metadata stays optional; missing/conflicting evidence denies.

Existing agents without a normal launch lease use a versioned local transport
through the existing authenticated broker socket. A root-owned finite acceptance
record separately authorizes the exact current runtime; it makes no historical
incarnation claim. Kernel SO_PEERCRED and SO_PEERPIDFD tie every request to the
socket's original peer. The outer installed bwrap, exact controller/backend,
managed launch IDs, namespaces, boot, process starts, owner tuple, filesystem
identities, policy and code hashes are checked on every operation.

The official backend is service-owned in the upstream image. It remains so.
Its process inode and bounded content hash are captured from the same descriptor,
with complete before/after/path fingerprints. The root-owned approval pins the
known official artifact; the caller must see that backend read-only. Changed
fingerprints or content revoke access. Ancestry stops at the verified backend;
it never needs to inspect the root-owned init process above it.

The adapter delegates to the existing runner, admission lock, quota ledger,
resource supervisor, recovery flag and retention. No second supervisor, socket
replacement, core/provider restart, SQL change, credential or private-source
relay was used. The pinned disposable Docker/KVM worker, policy and real
MySQL/Ryuk isolation qualification are unchanged.

Generation 3 has a distinct wire prefix, receipt schema and cached adapter. Its
constructor requires an explicit generation-3 keyword; old in-flight generation-2
handlers cannot create it. Old caches are left untouched. Observed own receipt,
policy, control or runtime revocations persist and cannot be undone by restoring
an old file or retrying. Foreign callers cannot revoke another process's grant.

## Review and verification

The source review is an independent advisory host review by
/root/native_admission_review. It is not an invented Kandev role assignment.
The host source/operator thread is 01a1c739-a14c-7922-a1b7-9d92ee9b579f, UID1000,
acting on the instance owner's explicit local-maintenance request. No native
implementation/reviewer/operator IDs or plan versions were fabricated.

105 offline admission cases, four installer cases and the client regression
passed. Offline fixtures recorded zero forbidden network, live process reads
or dispatch. The full deployment suite passed 136/136 checks, exit 0. Its verification
receipt also retains the initial unrelated test-double failure and correction.
The reviewed artifact manifest pins all three installed scripts and installer;
the installer validates and installs the same captured bytes. Its durable
journal distinguishes failed/unknown stages and never repeats acceptance.

The first local installation a2cdf20d-2bf2-412f-b166-51e0442a16e4 failed read-only
preflight before acceptance. That terminal journal is retained unchanged. A new,
separately reviewed operation installed generation 3 and accepted the exact
runtime after structural readback, official binary hashes and unchanged container
identity checks. These are not a native probe or an application test pass.

## Operation and limits

Do not rerun installation/acceptance automatically. For historical reproduction
only, the operator invocation was:

```sh
python3 -I scripts/install-test-worker-admission.py \
  --reviewed-manifest docs/test-worker-evidence/native-admission-v3-reviewed-manifest.json \
  --accept-existing-main \
  --evidence docs/test-worker-evidence/native-admission-v3-installed.json
```

The exact compatibility approval expires after 24 hours and cannot be refreshed
by a task. It is scoped to MAIN, not all existing sessions. New normal image
builds include the tracked generic registrar fix while preserving upstream core
binaries; use the ordinary safe-deploy and mandatory checks for that later
rollout. Do not restart active MAIN merely to activate a generic rollout.

The existing owner must perform its own single native probe, then qualify the
exact dirty/untracked candidate and unchanged real-MySQL selectors. See
coordinator-launch-repair-handoff.txt for the ready-to-send message.
