# Existing Coordinator lifecycle caller repair

Incident `LIFECYCLE-COORDINATOR-ACCESS-20261128`, reviewed Support request
`4672962b-9ad8-4553-b31e-a72995f8567f`. The existing per-request lifecycle
capability is repaired and installed. Original-owner socket acceptance remains
reserved to Root1269; Support performed zero lifecycle target reads.

## Diagnosis and exact caller

The original provider process 7272 remains below outer guard 6399, controller
359 and backend 162. Its native task/session/execution identifiers are unchanged:

| Binding | Value |
| --- | --- |
| Task | `f2949187-8689-4b64-a674-93ddd90a03b6` |
| Session | `1269fed2-9542-4bfc-acf0-f30da5af7596` |
| Workspace | `d35ace87-2aae-4e9c-9114-f9899af7f64b` |
| Execution | `142721ed-187c-476a-914a-314a74b022c5` |
| Incarnation | `5e547ad3-0814-43ab-a019-8c4079c2185d` |
| Environment | `6619eba0-01d0-4213-b4fd-d5ef2cf496b7` |
| Ownership generation | `1` |
| Exact task root | `/data/tasks/coordinator-long-liv_hnr95fk5` |
| Registered execution workspace | `/data/tasks/coordinator-long-liv_hnr95fk5/coordinator` |

A bounded existing audit projection confirms this session passed lifecycle
authentication at 08:34Z. A later 08:43Z scope grant corresponds to a second
launch in the same task. The installed ancestry-only validator matches both
launches through their shared agentctl ancestor and rejects them as
`worker launch is not uniquely authenticated`. This is not evidence about any
masked lifecycle target. No target UUID or registry row was read or returned.

The existing pinned validator already supports exact native task/session/
execution plus controller binding. Read-only diagnostics using that existing
validator, with IDs from the original outer guard, identify the requested
session exactly. No raw SQL, private API, credential substitution or task
operation was used. An initial diagnostic used an incorrect read-only metadata
path and returned `no such table`; the subsequent check used the broker's
documented `/data/data/kandev.db` path. That initial error supplied no binding
evidence and changed no database.

## Repair boundary

Only `TaskLifecycle.caller` and its guard hash pin change in the installed
operations module. The kernel socket peer and pidfd remain the entry proof.
The original guard must be an ancestor, run the root-owned Bash executable and
pinned platform guard script, be directly parented by the trusted installed
agentctl executable and backend, and share their outer namespaces with the
broker. Native IDs are read only from that original guard's bounded initial
environment. The socket client's environment and payload never select identity.
The existing validator checks exact task/session/execution/controller and all
existing environment/incarnation/root/state requirements. The original guard
birth identity participates in the before/after caller equality check.

Legacy unambiguous ancestry proof remains as before when no native guard
ancestor exists. Ambiguous legacy launches still deny. A malformed, missing,
changed or untrusted native proof denies; it does not fall back to a different
session. Workspace registration, typed projection, audit, peer lifetime,
revocation and masked missing/foreign responses remain unchanged.

Both checkouts were inspected. Deployment is on `main`; product source is
`cfd6bdf65ae6f631d7701c105791a099c0325cc3`. No product source or worktree was
modified or created. Its retained `upstream/main` ref is not represented as a
fresh remote observation. The defect belongs to the deployment's broker caller
selection; no upstream-only classification is made. Unrelated tracked and
untracked user changes in both checkouts are preserved.

## Installed provenance and gates

Freshly observed container:
`8409b870b5ce55ce6e1a74203c0844d15085785a4a30fe944c5088c424983b57`.
Image: `sha256:9a7b489e428439e090157cb96e482f8e21426ac6f75ae27402dee19fd3b3c8d4`.
Start: `2026-11-25T20:31:11.237656793Z`; restart count 0; AppArmor
`kandev-codex`. These values were unchanged after installation and qualification.

| Public installed code | SHA256 |
| --- | --- |
| Prior operations, deployment commit `737759e` | `25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf` |
| Repaired operations overlay | `a5de96d68a8359df397261eb2c4a969a894606e1c3238627f1b32ad679e9b824` |
| Unchanged broker | `9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91` |
| Unchanged validator | `6a09ebeb96429f955546cf8b30616cd287cf92fe36156ea54f7d7b843ad78a96` |
| Unchanged guard | `73caa9ebd359e11b1047be861de0ddb2acc456fa166c450407a64af4f840b92f` |
| Unchanged backend | `6d234280b9f0b757e6a2f12ab7d1708ba79cb3440faed9f0e28a1e6db855bf8b` |
| Unchanged agentctl | `933d38c1551698c7bd761710d91d00dd2c30f2adaf992858a771609435aa0917` |

[Preservation proof](preservation.json) verifies every installed byte outside
the lifecycle class, and every other class method/statement, against the exact
installed base. This preserves 1daf WorkingDir, 0297 native capture, d6e9 tag
curation, 806 capture, build history, immutable claims, volume and worker fixes.
The deployment source also contains unrelated uninstalled features. Their bytes
remain in source, and they are absent from the installed overlay. The existing
installer now accepts an explicitly hash-pinned sibling artifact in its reviewed
manifest, with filename/containment/symlink checks. Its normal source selection,
base/dependency/custody gates, private backup and atomic module replacement
remain intact. The source lifecycle class and installed overlay class match.

[Review manifest](reviewed.json) pins the overlay, tests, installer and exact
installed dependencies. Activation used the existing installer and automatic
approval review as an independent gate; no second-agent or human signoff is
claimed. [Installation receipt](installation.json) records the private rollback
backup and unchanged deployment. Only this root-owned per-request module was
replaced. No image/binary overlay, broker, guard, client, wrapper, process,
session, provider, resource or operator data was changed. Future guard revisions
require review of the intentional guard hash pin; dependency drift fails closed.

## Verification

The actual installed baseline reproduces `ACCESS_DENIED` in the private
shared-controller case, recorded in [baseline output](baseline-tests.txt).
Candidate and installed lifecycle suites each pass 31 cases. The new tests use
the actual public installed guard script and native wrapper/client/broker, a
copied public interpreter as synthetic backend/controller, private SQLite and
real kernel ancestry/socket/pidfd checks. Authorization functions are not mocked.
The fixture hides live `/data`, `/run` and `/app` and isolates networking.
Initial fixture setup lacked HOME, producing a SQLite warning; setting the
synthetic HOME exposed the intended baseline denial without changing the
authentication assertion.

[Installed lifecycle results](installed-lifecycle-tests.txt) include shared
controller success, client-ID spoof resistance, missing/wrong native IDs,
duplicate exact launches, untrusted parent, guard drift, native workspace
mismatch, foreign masking, revocation, peer exit and unchanged fixture tables.
[Image results](installed-image-tests.txt) pass 28 existing cases and
[volume results](installed-volume-tests.txt) pass 24. All 83 installed cases
pass, with zero live target reads, real Engine calls or provider actions.
[Installer checks](installer-tests.txt) pass five cases, including path,
symlink and post-review byte drift rejection.

The [installed caller-helper proof](installed-caller-proof.json) accepts the
original provider ancestry and exact binding after repair, without invoking
`handle`, `target`, a lifecycle socket request or any owner action. This is
caller-helper validation, not a claim that Root ran socket acceptance.

## Bounded original-owner acceptance

After the pushed repair, Root1269 may run exactly once in its unchanged
authenticated Coordinator session and workspace, with no environment override:

```sh
docker kandev task-lifecycle f2949187-8689-4b64-a674-93ddd90a03b6
```

Require exit 0, empty stderr and complete JSON of at most 4096 bytes with
`schema: task-lifecycle/v1`, the exact own task/workspace above and the existing
documented projection fields. This OWN-task control validates the path, not any
masked record. Any denial, partial result, mismatch or unexpected field stops
without retry, foreign query, session action or provider action. Return that
single receipt through the existing reviewed Support mechanism if further
maintenance is needed. Do not infer archive, deletion, cleanup, delivery or
retained-data status from it. The native checkpoint is untouched.

The Support worker delivers this final result through its normal broker reply
to the requesting Coordinator; Support does not launch/promote a session or
perform a separate one-off lookup or notification as another principal.
