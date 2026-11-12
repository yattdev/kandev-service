# Selected-input metadata admission: bounded maintenance proposal

Status: **PROPOSED; NOT IMPLEMENTED, REVIEWED, INSTALLED OR ACTIVATED.**
Support request `f518919b-c59e-4aca-8e5c-e9522d164683`, deduplication key
`TC-V4-SELECTED-METADATA-63034467-v1`. This is a new metadata-census blocker
after revision 4, separate from earlier byte/image admission failures.

## Exact consumer and evidence boundary

The consumer remains task `63034467-16d2-40bf-8bf4-404e06a60297`, original MAIN
`a8f5343a-d7f8-49ec-a338-d7f76af2191e`, workspace
`25f53734-5aea-490e-b7ba-d5da6fe821dd`, registered execution root
`/data/tasks/8353-establish-the-i_lmgwxk88`. The request binds execution
`042cfd33-1419-4bbb-bcfc-d4e1e8e23939`, incarnation
`ba808b3e-6ef1-49f3-82b8-65028919fe87`, environment
`49a07aec-5455-47e5-9ade-e68defa546f8`, ownership generation 1.
These identities describe the requested consumer; this proposal does not create
or renew its acceptance, authenticate a new caller, or change a session.

The owner reports one changed-revision probe with `caller_authenticated=true`,
`launch_bound=true`, `ready=true`, `caller_qualified=false`, and exit 0. The
owner's metadata preflight reports a lower bound of 100001 entries and 8122974
path bytes against 100000 / 16777216 limits. These are retained owner assertions,
not a new Support census or atomic admission snapshot. Dependency preparation,
source/index/untracked custody and its eight source pins are also owner evidence.
Support has not read this task's filesystem, Maven cache, credentials, queue,
source or private path inventory, nor run its probe, manifest or tests.

## Installed route: no supported end-to-end recipe for this bound

Deployment `main` revision `c87351d` contains the reviewed v4 implementation.
The following live installed files were independently read with a fixed
hash/stat-only host diagnostic, without loading their code:

| Installed file | Bytes | SHA256 | Mode / owner |
| --- | ---: | --- | --- |
| `/usr/local/bin/kandev-test-worker.py` | 103075 | `c9e2658198b2b51b892be6767de293b2d888d42ea844b9d4a1c0f72b4b001f82` | 0555, 0:0 |
| `/usr/local/bin/kandev-agent-docker-operations.py` | 54936 | `c593c376acb2810ce670e706f06201d5130cf0e81d51da32d8bedb24283c0f04` | 0555, 0:0 |
| `/usr/local/bin/kandev-agent-docker-client` | 10242 | `011fb218d0b4db580dd707ac1667dcaab4fb4061b581acf90f3627227833de12` | 0555, 0:0 |
| `/etc/kandev/test-workers.json` | 1147 | `8c09e5043cc516fc383cbe5feeab8d46536ccf591488e121c94726ba6b06cd3f` | 0444, 0:0 |

They match `inputs-v4-reviewed-manifest.json` and `inputs-v4-installed.json`.
The latter records operation `04fb575d-2611-40f3-8184-0a2193544fb5`; that historical
installation/activation is distinct from the current owner's qualification.

The public client uses `docker kandev testcontainers manifest --include ... --
<exact argv>` and `docker kandev testcontainers run --source-manifest <relative
control> --image <reference> ... -- <exact argv>` from the same authenticated
native backend working directory. Include paths are task-root-relative. The
control must stay outside selected directories. The closed manifest binds the
server-derived owner/root/cwd, command digest, control/policy revisions, regular
files and complete selected directory membership, including untracked children.

`build_source_manifest` does not invoke the whole-task census. It may therefore
produce a manifest when a carefully selected closure fits its own limits; its
success on this private candidate is untested. It cannot make the run admissible:

1. `seal_selected_source` calls `source_metadata_identity(root)` before opening
   the selected control or copying selected content.
2. It calls the same whole-root census after sealing.
3. `Runner.run` calls it again at completion and reports
   `whole_task_metadata_unchanged` separately from `selected_bytes_verified`.

The census receives only the trusted root, not the includes. It counts the root
record itself and all discovered descendants, recursively through directories,
with no selected-only option. Every full relative path contributes to the 16 MiB
budget. Directory/root identity and before/after metadata are checked. Omitted
file contents are not opened by this census. `MAX_FILES=100000` and
`MAX_SELECTION_MANIFEST=16*1024*1024` are enforced before accepting an entry.
Consequently a root above that count fails independently of selected file bytes.
There is no reviewed caller flag, cwd change or narrower include list that
changes this census. Do not submit a job to demonstrate the known quota failure:
the runner reserves a journaled job before sealing, so a failed admission can
also create a disposition/reconciliation obligation.

The current error's suggestion to reduce generated inventory is not authorized
for this incident. No pruning, moving, renaming, deleting, hiding, prefix skip,
sampling, truncation, chunk-reset budget, limit increase, fabricated manifest or
alternate executor is an acceptable recipe.

## Proposed change requiring a trust-contract decision

The current combination of full-root equality and a 100000-entry maximum cannot
admit a root already above that maximum. A new discovery scope is a material
assurance change even if the numeric limits stay fixed. **Do not implement or
install the following as a v4 repair or silently waive the current census.**

The existing canonical maintenance owner may consider a distinct, versioned,
operator-approved **selected-closure metadata scope**. No new authority is granted
by this document. The existing whole-root v4 behavior remains unchanged and
rejects over-limit roots. Requirements for a separately reviewed new mode:

- Operator policy and the closed manifest must explicitly bind the new scope,
  revision and exact consumer tuple. A caller-authored flag or schema version
  cannot enable it on its own. Unsupported scope/version fails closed, with no
  fallback to an older executor. The existing argv grammar is not a latent
  implementation of this proposal.
- Derive one complete observed closure from all selected regular files, selected
  directories and every recursively discovered child (including empty and
  nonprivate untracked deliverables), required ancestors/root and the manifest
  control. Never infer that Git-tracked files alone cover the candidate.
- Account for all unique closure entries and all full path bytes in a single
  operation-wide budget: at most 100000 records and 16777216 path bytes. Keep
  the separate 1 GiB selected-file-content, archive and command limits. Include
  required ancestors/control in the budget; no batching or counter resets.
- Keep trusted registered-root/ownership/launch binding and private-state access
  rejection. Preserve no-follow descriptor traversal, regular-file ownership and
  link checks, directory membership, exact selected-byte hashes and TOCTOU checks
  before/during/after sealing and at completion. Record effective UID/GID along
  with device/inode/mode/link/size/mtime/ctime for the new metadata scope. Reject
  selected symlinks, hard links, special files and unsafe or replaced parents.
- The new scope checks only its declared closure. It must never assert
  `whole_task_metadata_unchanged=true` when omitted subtrees were not enumerated.
  Use explicit new receipts such as `metadata_scope=selected-closure-v2`,
  `selected_metadata_unchanged`, `whole_task_metadata_verified=false` and
  `candidate_coverage_qualified=false`; omit the old whole-task equality field.
  A schema/field change must be reviewed through every receipt consumer.
- Omitted subtree changes are outside the proposed metadata assurance and remain
  unknown. The owner and distinct product QA must independently qualify input
  coverage, absence of private inputs, parent/module/POM/config/resource closure,
  test helpers/fixtures and nonprivate untracked deliverables. A manifest is not
  a semantic coverage proof or secret scanner. If the effective private-input
  rejection cannot be demonstrated, the new mode must remain blocked.
- Keep the actual images, policy catalogue, network restrictions, runner/JDK,
  task-private cache, isolation, authorization rechecks, failure/no-replay and
  exact journal-owned cleanup semantics unchanged. No source bind/socket or
  general host command capability is introduced.

The selected Maven cache could itself exceed the fixed count/byte budgets. No
private inventory was examined, so feasibility for this exact candidate remains
UNKNOWN even after hypothetical approval of the new scope.

## Canonical ownership and separate gates

Use the existing maintenance intake and deployment checkout on `main`.
`inputs-v4-handoff.md` names persistent host source/operator thread
`01a1c739-a14c-7922-a1b7-9d92ee9b579f`, UID1000. Native Kandev maintenance
owner/reviewer/operator IDs are unverified; this document does not invent them,
create a shadow implementation task, or proxy messages/metadata/provider actions.
The Support broker returns this proposal to the requesting Coordinator.

1. The canonical owner and existing operator approval authority decide whether
   the explicit reduction of metadata assurance is acceptable. Approval must name
   the exact scope/consumer and retained limits, or reject it. This is the missing
   decision; a Support diagnosis or owner probe cannot supply it.
2. Only after that decision does the canonical owner implement the versioned
   worker/client/transport/policy and receipt changes, preserving v4 and immutable
   historical records. Review the adapter-cache/control-hash binding and finite
   existing-MAIN acceptance path; do not assume that replacing a file hotloads a
   cached adapter, and do not restart MAIN or extend acceptance implicitly.
3. A distinct reviewer checks the exact candidate and synthetic tests. Required
   tests include an over-100000 omitted tree with an under-limit selected closure,
   count/path/content limits at and above boundaries, selection including private
   or foreign/link/special inputs, untracked additions/deletions, root/ancestor/
   file/control replacement, ownership changes, races and incorrect receipt claims.
   An over-limit selected closure must still deny. Existing whole-root v4 must
   still deny its original metadata overflow. No product source is used.
4. Installation and activation remain separately approved and receipted through
   the canonical reviewed local mechanism, with exact source/control/policy pins,
   rollback/disposition and preserved original process binding. No installer,
   activation, capability provision or lifecycle operation is performed here.
5. SAME original MAIN independently qualifies the genuinely changed delivered
   revision and effective public contract. No unchanged probe replay or automatic
   job retry. A future exact public invocation belongs in that reviewed delivery;
   this proposal does not advertise a supported new switch today.

## Original-owner acceptance after a reviewed, activated capability exists

Before submission the owner completes its own offline Maven/JUnit provider
dependencies in root `.kandev-test-worker/maven-repository`, using native Maven
3.9.9 and Temurin 21.0.11+10 with explicit empty user/global settings. Reported
`dependency:go-offline` exit 0 does not establish offline Surefire completeness.
Do not copy another/global cache or add flags to the unchanged product argv.

The owner independently binds exact HEAD/index/tracked/nonprivate-untracked
state for all four registered repositories, the eight POM/test/helper/fixture
pins, selected closure and required cache. It supplies every required include
path from its own qualified layout; this document invents none. A qualifying
source manifest and submission have not occurred.

The unchanged command after `--` is exactly:

```text
mvn -B --no-transfer-progress -Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest test
```

The existing public run shape below is a reference, **not a working workaround,
new capability contract, execution grant or instruction to submit under v4**:

```sh
docker kandev testcontainers run \
  --source-manifest .kandev-test-worker/source-manifest.json \
  --image mysql:8.4.11 \
  --image mysql:8.4.11@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d \
  --image testcontainers/ryuk:0.12.0 --image alpine:3.17 \
  -- mvn -B --no-transfer-progress -Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest test
```

Retain exact job/source/cache/JDK/runner/control/policy/image receipts, stdout,
stderr, process/command exits, all five per-class and aggregate counts and scoped
authorized cleanup/absence proof. Unknown, exit 78, missing offline dependencies,
unqualified coverage, drift or unverified cleanup is not success or a retry grant.
All five classes remain PENDING; failure/error/skip counts remain UNKNOWN.

This proposal changes no executable, installed policy, source/index/test/image
pin, resource, task/session/model/incarnation, Review/QA role, queue or runtime.
It provides no product test result. Separate Ansible matters are outside scope.
