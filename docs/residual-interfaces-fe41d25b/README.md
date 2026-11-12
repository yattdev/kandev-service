# Residual interfaces: implementation and preservation gate

Request `fe41d25b-25dc-4f88-bca5-69d0f8fafcdd`. This is new source work,
not another invocation of an old provisioner. Human approval from native message
`fc3116d1-4cd6-5020-a0bd-0038505dc306` is accepted under the requesting Root's
authenticated delegation. Historical approval and namespace evidence remain
UNKNOWN. No historical assertion is reconstructed by this implementation.

The canonical source/operator route remains host thread
`01a1c739-a14c-7922-a1b7-9d92ee9b579f`, as established by the prior contract.
It is not a Kandev task UUID. This source work runs in deployment `main` through
the Support broker; advisory review does not invent native maintenance/Review
assignments or authorize a task-message proxy.

## A. Caller attestation v1

`scripts/kandev-caller-attestation.py` implements the closed candidate operation.
It has no standalone executor and accepts only `inspect`, with no target, PID,
root, session, namespace path, environment, command or body parameters. The
prospective public argv, **not installed or admitted for use**, is:

```text
docker kandev caller-attestation inspect
```

`caller-attestation-routing.patch.txt` is an unapplied source delta against the
exact generation6 client/operations bytes. It retains upstream broker HMAC,
root and cwd checks, then loads only pinned root-owned module bytes. The module
derives the original Unix peer using SO_PEERCRED and SO_PEERPIDFD, with no numeric
PID fallback. It delegates to the existing `RegisteredLaunches` wrapper and
original trusted registrar. It neither creates, renews, collects nor revokes a
registration and does not invoke worker probe/run/manifest/receive operations.

The original verifier supplies the live owner/task/session/incarnation/execution,
environment, ownership generation, exact root and root/workspace inode proof.
It is invoked before and after capture. The kernel parent chain comes only from
that already authenticated peer and its existing trusted ancestry function.
After authentication, a fixed scope ceiling additionally requires the exact
8096dddf task, original af32a1d0 session, workspace and root in this request.
Those constants never authenticate a caller. Other authenticated registrations
are denied before map capture; a caller cannot select or expand the ceiling.
There is no proc-directory enumeration, child discovery, target lookup, new SQL,
namespace entry or credential transport. Original registrar verification remains
internal to its existing authenticated boundary.

Namespace observation opens only already verified process namespace handles,
pins process lifetimes and starts, and uses NS_GET_PARENT to link each edge.
Maps are bounded to 340 nonoverlapping integer ranges and 64 KiB. All created
descriptors close, including failure paths. Original peer/registrar handles are
not closed or replaced. Before/after owner, registration, process and map checks
fence concurrent generation change, ambiguity, revocation, death and PID reuse.

**Mapping-coordinate limitation:** proc uid_map/gid_map observed from another
namespace can be observer-relative. This implementation accepts such a map as
an immediate-parent map only when the kernel parent is that observer. A deeper
edge without a trusted immediate-parent-coordinate witness returns UNKNOWN.
It never infers a missing edge, enters a namespace, or equates overflow65534
with hostGID1000. EPERM or a missing map is not proof of an initial namespace.

A protected operator record at
`/etc/kandev/caller-attestation-host-v1.json` must independently attest the
actual current host boundary, boot and maps. The fixed closed schema, root
ownership, read-only mode, no-follow custody and before/after identity are
checked. A namespace number or identity map alone is not host provenance.
No record was created/published here. The existing operator must qualify the
host-origin capture/publication while retaining its namespace handle; this
source does not fabricate that publisher or take its input from the task.
Missing, stale or unavailable evidence returns UNKNOWN with no partial success
payload. Caller-authentication failure returns DENIED. Neither is replay or
provisioning permission.

An OK result contains only whitelisted scalar leaves: current owner IDs,
launch/namespace identities, map ranges, observation time and evidence hashes.
It expressly grants no execution and supplies no historical attestation.
Original deployment owner qualification remains NOT_RUN. No new deployment
capability or supersession is created by this source work.

## B. Description activation assessment and concrete transaction

`scripts/kandev-description-preserving-activation.py` implements a finite
operator-only assessment and append-only exclusive fsynced journal. Its only
operation is `assess`; there is no apply, signal, restart, reload, overlay,
rollback or acceptance-renewal fallback:

```text
python3 -B scripts/kandev-description-preserving-activation.py assess \
  --evidence /home/ayattara/Code/kandev/docs/residual-interfaces-fe41d25b/activation-assessment.jsonl
```

This assessment was executed once only if a corresponding journal is delivered.
Exit78/HELD is an explicit non-success for activation. Do not replay an existing
operation path. A timeout/unknown observation retains its journal and requires
exact reconciliation, not automatic retry. A torn final append leaves an earlier
complete checkpoint; the reader classifies it UNKNOWN and never authorizes retry.

The fixed observer hashes/stats only the backend, agentctl, broker and unchanged
generation6 controls/policies. It never invokes those files. Docker observation
has a 30-second timeout; content length is capped and file fingerprints are
checked before/after. Reviewed source capture is bounded/no-follow and checks
owner, mode, parent containment and stability. Existing group-writable source
permissions are not normalized to force acceptance; an unqualified source
artifact remains HELD even when its expected hash is known.

The assessment returns the concrete proposed transaction, including exact review
and version guards, immutable backups before effects, an owner-authenticated
preservation vector, atomic admission fence/drain, qualified handover, postcommit
checks, and owner-controlled rollback/reconciliation. It performs none of those
missing lifecycle actions. Source/synthetic GO cannot stand in for them.

The exact unsatisfied lifecycle predicate is preservation of all existing
backend process/executable identities, sessions, FIFO/unread/in-flight work,
registered handles, resources and generation6 bindings across both corrections.
Generation6 pins backend content and inode. A changed compiled HTTP backend
cannot silently inherit the existing binding. Its installed source/hotfix
provenance and a tested binary superset also need authoritative qualification.
No current owner operation supplies that preservation vector/handover. An empty
inventory or caller-supplied true flag is not accepted as proof.

The routing delta for A changes shared client/transport bytes also pinned by
finite generation6 acceptance. It is therefore **not installed** under a claim
that worker6 remained unchanged. The existing owner must provide a preserving
extension/activation operation within the retained no-renewal/no-replacement
contract, or record that this prerequisite cannot be met. No worker controls,
activation, acceptance, process or cache were modified here.

The exact-byte broker commit `89c8cee4b51dfe02543175a505638970da803e0f` and canonical
HTTP candidate base `94e35cd2234608185643c91e9f1aeebf1f1956ca` remain retained.
The HTTP patch and ten passing synthetic race cases are in Root's prior verified
03a65ae7 delivery. Its missing project-pinned pre-commit tooling/publication hold
was not bypassed. No new core source revision or binary installation is claimed.
Known broader suite138/140 USER/LOGNAME failures remain requester-retained
failures; this work neither reruns that suite nor calls it all green.

Only after genuinely qualified installation and Root admission may the original
owners invoke their own acceptance operations. The unchanged mirror command is:

```text
docker kandev workspace description-update PROMPT.md
```

Root independently compares its complete then-current file bytes and live
description. No description update, Ansible syntax/host check, product job,
generation6 probe, task/session/queue operation or lifecycle action ran here.
