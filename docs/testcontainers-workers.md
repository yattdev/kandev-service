# Isolated Testcontainers workers

The current combined-budget repair is documented in
[test-worker-combined-budget.md](test-worker-combined-budget.md), with its
[consolidated installation/image evidence](test-worker-combined-result.json).
Use `docker kandev testcontainers capabilities` for the actual loaded revision
and complete nonsecret contract, followed by the supported selected-source
`preflight`. Earlier generation-6 candidate packets are historical evidence.
The current code is installed and policy-enabled; the original caller must
supply its own loaded-capability and application results. No repeated Human
approval is needed for already-authorized isolated tests. Normal Docker remains
a separate standing option under AGENTS.md section 9.

This is a deployment capability on `main`. It does not change upstream Kandev
or give an agent the host Docker API. The broker copies an authenticated task's
complete root by default, including untracked deliverables, into one disposable
Linux guest. A reviewed manifest can instead select the owner's exact build
inputs when unrelated files make the root too large. Maven, Docker, MySQL,
Ryuk and published test ports run inside that guest.
The worker container receives only `/dev/kvm`, never a host socket or source bind.

## Caller commands

Run from the native task's authenticated guarded shell:

```sh
docker kandev testcontainers probe
```

`installed`, `activated`, `caller_authenticated`, `ready` and
`caller_qualified` have separate meanings. A successful probe authenticates
the launch; it does not qualify a product candidate. The local admission
extension also supports an explicit finite operator acceptance of a verified
existing guarded process, without restarting its conversation. An unbound
caller needs an operator diagnosis, not an improvised stop/reset/resume.
The operator does not mint replacement credentials or change task lifecycle.

The guest has Java 21 and Maven 3.9.9. The existing owner must check that these
match the native project requirements and stage dependencies in its own task:

```sh
mkdir -p "${KANDEV_AGENT_DOCKER_ROOT}/.kandev-test-worker/maven-repository"
mvn -Dmaven.repo.local="${KANDEV_AGENT_DOCKER_ROOT}/.kandev-test-worker/maven-repository" dependency:go-offline
```

This is dependency preparation, not a test pass. Never copy a shared global
Maven cache or another task's files. Plugins that resolve dynamic dependencies
may require additional preparation in this same private cache. Guest networking
is denied; missing dependencies fail visibly. The cache is included in the
sealed candidate. The guest fixes HOME to `/home/worker` and links only this
task-owned cache to its Maven repository, preserving the test command's argv.

Declare the project's actual unchanged image pins with repeated `--image`:

```sh
docker kandev testcontainers run \
  --image mysql:8.0.41 \
  --image testcontainers/ryuk:0.11.0 \
  --image alpine:3.17 \
  -- mvn -B --no-transfer-progress test
```

Those versions are the public qualification fixture, not instructions to change
a product's pins. Up to four explicit non-latest official Docker Hub library or
Testcontainers references are accepted only when their exact canonical
reference and immutable source digest appear in operator-reviewed policy.
Unknown refs fail before any acquisition; tags are fetched with the reviewed
digest while the original test image tag remains available inside the guest. The trusted
provisioner acquires and verifies exact manifests, blobs and image identities in
a separate constrained container with bridge networking and no task input,
credentials, source mount, devices or engine socket. Bridge networking is not
an origin firewall; the pinned provisioner and approved source policy form the
acquisition trust boundary. The worker receives the sealed assets read-only.
Its loopback registry supports native tag/digest, pull/re-pull and AlwaysPull
operations without a guest NIC. No CONNECT proxy is installed.

### Selected build inputs

For a root larger than 1 GiB, the original owner first inventories the exact
dirty candidate, including untracked tests, then selects every required build
file, parent POM, `.mvn` configuration, source/resource tree and own dependency
cache. Paths passed to `--include` are relative to `KANDEV_AGENT_DOCKER_ROOT`,
even when the command runs in a nested backend directory. Include existing
required paths only; no project layout is inferred by the broker.

From that same build working directory, a layout example is:

```sh
docker kandev testcontainers manifest \
  --include backend/pom.xml --include backend/src \
  --include .kandev-test-worker/maven-repository \
  -- mvn -B --no-transfer-progress test \
  > "${KANDEV_AGENT_DOCKER_ROOT}/.kandev-test-worker/source-manifest.json"

docker kandev testcontainers run \
  --source-manifest .kandev-test-worker/source-manifest.json \
  --image mysql:8.4.11 \
  --image mysql:8.4.11@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d \
  --image testcontainers/ryuk:0.12.0 --image alpine:3.17 \
  -- mvn -B --no-transfer-progress test
```

This is a layout example, not a replacement for a product's exact command or
image pins. Manifest and run require identical command arguments and working
directory. Keep the manifest outside selected directories, as in the example.
Selected directories include their untracked and empty children. A later added,
removed or changed selected child invalidates the manifest. Selected symlinks,
hard links, special files and unsafe parents reject rather than disappear.
Missing dependencies fail visibly; preparation may need exact project-specific
plugin dependencies in this same private cache before a new manifest is made.

Selection preserves the 1 GiB copied-byte and 100000 archive-member limits.
A full-task metadata census still covers omitted/untracked entries, with a
100000-entry and 16 MiB aggregate path budget; omitted file contents are not
read. Receipts distinguish `selected_bytes_verified` and
`whole_task_metadata_unchanged` from `candidate_coverage_qualified=false`.
Only the original owner and independent product QA can qualify semantic input
coverage and the current candidate. Selection cannot establish that by itself.

The revision-4 catalogue retains the three earlier pins and adds only the
exact MySQL 8.4.11 spellings above and Ryuk 0.12.0. Both MySQL spellings resolve
to the required `0744ee…` digest, even if the public mutable tag later moves.
The reviewed policy is [test-worker-v4-policy.json](test-worker-evidence/test-worker-v4-policy.json).
The Ryuk digest is `sha256:dd3f023a6ed7015b3f95a49ccd65a2daf0c56e681422c12952b19a810dfa6298`.

Stdout/stderr retain the command output. A JSON receipt on stderr contains the
job ID, sealed source hash/count/bytes, runner image, artifact provenance,
containment and exact cleanup status. A changed source candidate fails with
exit 78 even if the sealed snapshot's command succeeded. Retrieve only this
same launch's retained result with:

```sh
docker kandev testcontainers status <job-uuid>
docker kandev testcontainers receive <job-uuid>
```

The receipt is an isolated process result, not cryptographic execution
attestation. Native test assertions, failures, skips and Surefire summaries
still determine whether the product passes. No test files are rewritten,
database substitutions applied, Ryuk disabled or assertions skipped.

## Operator installation and activation

Build from deployment `main` using fresh output directories:

```sh
scripts/build-test-worker-appliance /tmp/kandev-appliance-reviewed
scripts/build-test-worker-runner /tmp/kandev-appliance-reviewed /tmp/kandev-runner-reviewed
```

Keep the produced manifests and package locks for review. Independently review
the source hashes and exercise synthetic identity denial, lifecycle,
concurrency, revocation, recovery, MySQL and Ryuk on the exact image before
activation. Installation, security approval, activation and native caller
qualification are distinct records. No foreign worktree inspection is needed.

Stage the reviewed image ID and the SHA256 of its runner `manifest.json` in
the ignored `.local-test-workers/registry.json`:

```json
{
  "version": 1,
  "enabled": true,
  "runner_image": "sha256:<reviewed-image-id>",
  "runner_manifest_sha256": "<reviewed-manifest-sha256>",
  "network": "none",
  "max_workers": 2,
  "timeout_seconds": 1800,
  "retention_seconds": 86400,
  "artifact_fetch_enabled": true,
  "approved_images": {
    "docker.io/library/mysql:8.0.41": "sha256:bf577825b52ab281d6281fb281eabbfdc73507eda8f2c2745790251533ef0306",
    "docker.io/testcontainers/ryuk:0.11.0": "sha256:2eaec4fc2cf1f67eb6624d4463467ea8aac999a01b2ff74b5973e9a563b7c2b5",
    "docker.io/library/alpine:3.17": "sha256:8fc3dacfb6d69da8d44e42390de777e48577085db99aa4e4af35f483eb08b989"
  }
}
```

The image installs this policy root-owned and read-only. Missing/disabled policy
fails closed. Then run `scripts/kandev-safe-deploy --build`, verify HTTP 200 and
installed hashes, and run `bash test.sh`. Do not hotpatch old guards: new guards
must hide the private worker state and register through the trusted launcher.

The first catalogue above contains only the public qualification fixture's
reviewed pins. A product requiring another existing pin should report its exact
nonsecret image reference to the deployment operator, who reviews its source
manifest digest and adds that exact catalogue entry. This does not require a
Kandev login, cross-workspace relay or relaxing the task guard.

The existing deployment's revision-4 upgrade uses
`scripts/install-test-worker-inputs.py` with an independently reviewed exact
artifact manifest and `--accept-existing-main`. This host-only operation holds
the safe-deploy lock, disables admissions, checks the existing worker ledger,
installs only the three local broker/client controls, publishes the exact
reviewed catalogue and creates a separate finite version-4 acceptance receipt.
It keeps the original supervisor/runner, provider, core binaries and earlier
receipt. Source/acceptance backups and unknown dispositions are journaled before
effects. It neither recreates Kandev nor automatically retries an unknown step.
Installation and activation still require the existing native owner to qualify
the new revision and its selected inputs. Other sessions receive no new grant.

The activation authorization is the operator's explicit deployment instruction;
it does not imply that any native task has qualified. To revoke, stage
`{"version":1,"enabled":false}` and redeploy through the same health gate.
Policy changes or dead/revoked launches stop active workers at the next one
second authorization check. No task can edit this policy.

## Boundaries and recovery

The trusted pre-sandbox registrar validates kernel peer credentials, pidfds,
process ancestry, namespaces and installed helper/guard inodes. Its root,
task/session, workspace, environment ownership generation, executor and
incarnation must match live metadata. Neither a shared UID, environment claims,
an opaque lease alone nor a localhost address authenticates a caller. Partial,
stale, ambiguous and foreign identities fail closed without logging submitted
secrets. No cross-workspace messaging, intake relay, credential minting or task
lifecycle API is part of this capability.

The outer worker has no network, privileged mode, capabilities, host namespaces,
host filesystem binds or published ports. Effective seccomp/AppArmor/NNP and
cgroup limits are checked before QEMU starts. QEMU exposes fixed minimal devices
and no NIC/monitor. Its sandbox denies elevation, spawning and resource control.
The guest Docker socket is available only inside that disposable guest; test
mounts, privileges and resources consequently cannot name host resources.

At most two workers and one per task are admitted atomically. Each outer worker
has 4 GiB RAM with no swap, two CPUs, 128 PIDs and a fixed 12 GiB guest disk.
Source admission is 1 GiB/100,000 members, with bounded paths and safe relative
symlinks; hard links, special files, traversal, races and root replacement reject.
Artifacts add at most 4 GiB disk, with bounded acquisition scratch. Duration is
30–3600 seconds (default 1800), output is bounded, and Docker logging is disabled
for all source-bearing workers. Results stay in broker-private `/data/test-workers`,
hidden by guards including Coordinator and host-utility scopes; they expire
after the configured retention plus at most 30 seconds while the service runs.
The ledger keeps at most 32 recent completed results subject to a 60 second
receive grace period. Source archives are removed on completion/recovery.

The durable journal records exact image, nonce, owner, container IDs and volume
creation identity before cleanup. Cleanup never uses a prefix or prunes unrelated
resources. Restart invalidates leases and marks unfinished jobs `UNKNOWN`; it
never automatically replays the command. Exact known resources are reconciled.
An unknown create without proof of absence retains its capacity reservation and
requires an operator to reconcile that exact journal record. An inspect error
alone is not proof of absence. A completed test with unverified cleanup returns
exit 78, not a clean success.

Each product's existing owner must finally run its native command against the
exact dirty candidate and report counts, exit, failures/skips and the worker
receipt. A compiled fixture, installed policy or another commit's CI is not
that qualification.
