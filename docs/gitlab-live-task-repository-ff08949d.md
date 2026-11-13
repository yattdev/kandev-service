# GITLAB-LIVE-TASK-REPOSITORY-VERIFY-1686/r1

Broker request: `ff08949d-13ad-4a08-9ec4-5d2a570048a3`.
Coordinator: `8ace1738-e080-47a8-85f4-f4d2e0f133db`.

The exact failure is diagnosed and the supported saved-repository-ID correction
is established and verified. **Support outcome: RESOLVED for the requested
supported correction; native attachment acceptance remains unexecuted.** The
request explicitly reserves that acceptance to the original owner under a NEW
Root contract. Support did not
invoke an attachment, create a source-implementation branch/task, change app
files, change connections, or activate platform code. No new Human consent is
required. This report does not certify a successful attachment.

## Evidence and root cause

Both authorized checkouts were inspected. Deployment is on `main`; unrelated
tracked/untracked changes were preserved. `host.env` is absent, so no sanitized
hostname, user, or IP was used to contact a host.

Read-only Docker diagnostics identified running container
`8409b870b5ce55ce6e1a74203c0844d15085785a4a30fe944c5088c424983b57`, image
`sha256:9a7b489e428439e090157cb96e482f8e21426ac6f75ae27402dee19fd3b3c8d4`,
started `2026-11-12T08:32:13.449867796Z`. Its OCI source revision is
`4f736702fe0ce37a04aa87017a0c3983c744d26f`; the installed backend reports
`v0.101.0`. No binary replacement was attempted. Retired overlay history was
read, not treated as current deployment provenance.

The bounded live log window independently confirms:

- `14:09:00.586Z`: `mcp.add_branch_to_task`, request
  `c4a650c9-5106-44e1-8495-f4f26752adb2`.
- `14:09:00.601Z`: `resolve repository: The selected repository could not be verified.`
- `14:09:00.615Z`: supplied message `178bd07e-ec21-4911-a70f-dcef53e478a1`,
  session `01ac46ab-9bbf-4bf1-8d59-c0bdc2cf50c5`.
- `14:09:00.635Z`: supplied tool call `exec-a3c60e3b-9bf4-413f-9b23-d64927120d04`
  marked error.

At the pinned image source revision, this is the deterministic path:

1. `internal/mcp/server/server.go:addBranchToTaskHandler` translates the public
   `repository_url` argument into wire `github_url`.
2. `internal/task/service/service_branches.go:resolveBranchAddRepoRef` passes
   that value as `TaskRepositoryInput.GitHubURL` to `ResolveRepositoryRef`.
3. `enterprise_repository.go:effectiveRemoteProvider` treats a legacy
   `GitHubURL` without `RemoteURL` as an explicit **github** provider.
   `resolveRepoInputRemote` uses that hint and calls
   `verifyEnterpriseGitHubOrigin`. The parser accepts the host as an Enterprise
   GitHub candidate (and interprets only `clients/socodevi` as owner/repo).
4. `backendapp/github_repository_origin.go` asks the workspace GitHub binder
   to verify `https://gitlab.savoirfairelinux.com`. The workspace's saved
   GitHub connection is `legacy_shared`, active, host `github.com`.
   Host mismatch becomes `RepositorySelectionErrorInvalid`.
5. `repository_selection.go` renders that typed error as the exact observed
   sentence. `mcp/handlers/handlers.go:classifyAddBranchError` has no case for
   this typed error, so it falls through to `INTERNAL_ERROR`.

Escalation audit corrected the first pass's classification of the locator:
`server.go:registerAddBranchToTaskTool` explicitly describes `repository_url`
as **"GitHub repository URL"**. It also documents `repository_id` as the
alternative for an already registered repository, and omission of
`checkout_branch` as creation of a fresh feature branch from `base_branch`.
Thus this is a valid HTTPS GitLab locator supplied through an unsupported
GitHub-only URL argument, not a malformed URL or proof that the documented
generic remote resolver regressed. The first pass's "generic-URL resolver
defect" label was too broad. The secondary error-classification defect remains:
this rejected selection is surfaced as `INTERNAL_ERROR`.

The deployed generic `RemoteURL` preflight can select GitLab through the
workspace verifier, but this legacy add-branch URL argument does not use that
path. It fails **before**
existing-repository selection, repository insertion, host cloning, or GitLab
credential resolution. Neither a GitLab authorization denial nor successful
current cloner authentication can be inferred from this failure. Support made
no provider request and read no credentials.

Canonical `upstream/main` was fetched from `https://github.com/kdlbs/kandev.git`
and verified at `94e35cd2234608185643c91e9f1aeebf1f1956ca`; `origin/main` is
the personal fork and was not used as a base. The legacy alias remains visible
at that upstream revision. No duplicate platform source ownership was created.

## Existing saved registration and remaining checks

A read-only SQLite connection (`mode=ro`, `query_only=ON`) selected only the
identified tasks/session, registrations, and nonsecret connection metadata.
At `2026-11-13T14:16:21.813537Z`, both tasks belonged to workspace
`25f53734-5aea-490e-b7ba-d5da6fe821dd`; SAME session `01ac46ab…` was primary,
RUNNING, and belonged to SAME task `8096dddf…`, with root
`/data/tasks/8353-co-up-and-inatr_jobh9tr5` and environment
`4d067edc-439b-49ee-802a-ecf75a98e216`.

| Repository ID | Saved local registration | Saved remote URL |
|---|---|---|
| `774ba0e9-0761-4f5a-84e5-2aeabd5513b4` | frontend, `/data/home/Code/Inatrace/inatrace-frontend` | `ssh://gitlab.savoirfairelinux.com/clients/socodevi/laravel/inatrace-frontend` |
| `22c12c8f-17e2-4a27-9cf7-024c92b48d07` | backend, `/data/home/Code/Inatrace/inatrace-backend` | `ssh://gitlab.savoirfairelinux.com/clients/socodevi/laravel/inatrace-backend` |

Both are nondeleted `source_type=local` rows in that exact workspace. Their
provider/provider-project-ID fields are empty. This is an attributable saved
registration mapping to the exact canonical path supplied in the intake,
not a fresh numeric GitLab project-1686 attestation or a read of current Git
origin/object availability. Support did not access either app checkout.

Task8096 still had exactly these two original attachment rows:

| Task-repository row | Repository ID |
|---|---|
| `c54de21e-4232-410f-86b4-3eadc9b3c539` | `068f54d0-bfde-41d6-902c-ce7e49187105` |
| `315fd218-e094-4dcd-a848-45597e37d4b9` | `223e1702-2726-4c06-8381-3b8e15a442c4` |

Both retain base `master` and empty checkout-branch selectors. The source
ordering proves the reported resolver error happened before any repository or
worktree write. The fresh row readback reconciles registration effects for
this failed attempt; no filesystem cleanup or speculative orphan deletion is
warranted. Original physical Git state was not inspected by Support.

`repository_id` is a documented alternative on the normal add-branch tool.
It selects an already registered local source, then `resolveBranchRepo`
requires the same task workspace. It does not assert an unverified remote
provider descriptor. This corrects the locator/identity category and avoids
the erroneous GitHub interpretation, without changing a trust decision.

The task-bound MCP check, worktree-executor gate, preflight target, active
session/environment checks before/after clone, normal registration transaction,
and rollback remain intact. Explicit base selection uses strict fallback
policy. In `host_repository_materialization.go`, local sources intentionally
use their registered local path; provider sources continue through
`EnsureRepositoryClonedForSession` with exact task/session and a server-built
credential request containing workspace/repository/provider identity. This
correction changes none of those checks and supplies no caller identity.
It does not attest access to remote objects missing from the local source.

## Offline verification

The pinned deployed source was exported into a disposable `/tmp` directory,
without a branch/worktree registration or modification to either source owner.
The accompanying diagnostic test is an evidence artifact, not a proposed
production source patch. Its fixtures contain only synthetic registrations and
test-owned SQLite; no real source, provider, session, or attachment was invoked.

`go test ./internal/task/service ./internal/mcp/server -run
'TestSupport1686|TestAddBranchToTask_|TestResolveRepositoryRef_RemoteSelection|TestBaseBranchSelection_AddBranchInputForms'
-count=1` passed both packages (service `1.104s`, MCP `0.082s`). This includes
the exact legacy-field rejection before writes, no GitLab-verifier call on
that path, successful saved-local-ID selection with the explicit immutable
base and preservation of two synthetic deployment rows, rejection of a foreign
workspace, and successful generic GitLab preflight. Existing coverage includes
task-bound MCP rejection, duplicate/executor gates, active-turn legacy
materialization, rollback, and strict base input forms.

`go test -trimpath -p 2 ./internal/orchestrator/executor -run
'^TestHostAttachmentRepositoryRecovery' -count=1 -json` also passed (12 test
and subtest results, zero failures/skips). It exercises missing scope,
foreign paths, absent validators, cancellation, persistence refusal, and denied
credential scope with exact server-built task/session/workspace/repository
identity. Fixture credentials are synthetic; no live provider was contacted.

Evidence artifacts: [metadata receipt](gitlab-live-task-repository-ff08949d/metadata-receipt.json),
[offline diagnostic test](gitlab-live-task-repository-ff08949d/diagnostic-test.go.txt),
[resolver test output](gitlab-live-task-repository-ff08949d/resolver-tests.txt),
and [source-cloner test output](gitlab-live-task-repository-ff08949d/identity-tests.jsonl).
The final read-only container check retained the same container/image/start
epoch above and restart count zero. No existing live operational hashes,
finite grants, or handlers were republished or changed.

## One conditional native acceptance recipe

Accountable executor: **task `8096dddf-62d8-4418-b0e2-6be6229942d9`, existing
session `01ac46ab-9bbf-4bf1-8d59-c0bdc2cf50c5`**. Root supplies a NEW contract
referencing this broker receipt and its native plan
`b6eb80be-f5eb-4cf3-9141-faccfddfccb0`. This is a contract correction for the
already approved objective, not a new Human approval loop. Support and Root
must not execute the attachment on the owner's behalf.

1. SAME owner checks its normal task/session view still identifies that exact
   session, workspace, root and the two original rows above. Preserve the
   owner's existing before-state of its two deployment checkouts, including
   their dirty staging gitlinks. If another turn has since created an
   attachment, reconcile its actual receipt before any new call; do not retry
   an uncertain effect or reparent anything.
2. From SAME session's native tool surface, execute **once**:

   ```javascript
   add_branch_to_task_kandev({
     task_id: '8096dddf-62d8-4418-b0e2-6be6229942d9',
     repository_id: '774ba0e9-0761-4f5a-84e5-2aeabd5513b4',
     base_branch: '903ab5b8476830e3593f758faf6ad91ca4e0c589'
   })
   ```

   Omit `repository_url`, `local_path`, and `checkout_branch`. The native
   worktree manager generates the isolated branch. No session/actor identity
   is supplied as an argument. No alternate clone, workspace-source fallback,
   provider lookup, or registration edit is authorized by this recipe.
3. Require an actual success receipt with nonempty new `id`, exact task and
   repository IDs, exact base, `worktree_path`, `task_workspace_path`, and
   `agent_cwd_changed=false`. Read back exactly one new frontend attachment
   alongside the unchanged original two. Empty paths/deferred registration
   alone are not acceptance. The row's empty checkout selector is not the
   effective generated Git branch; record both separately.
4. Inside **only the newly returned registered worktree**, use normal Git
   readback: `rev-parse --show-toplevel`, `rev-parse HEAD`,
   `rev-parse 'HEAD^{tree}'`, `branch --show-current`,
   `status --porcelain=v1 --untracked-files=all`, and `remote get-url origin`.
   Require top-level equal to returned worktree path, HEAD
   `903ab5b8476830e3593f758faf6ad91ca4e0c589`, tree
   `a46210478a3c47b058a2b41fad32ac6bcb91c73e`, a nonempty generated branch,
   clean status, and canonical frontend origin after normal SSH/HTTPS URL
   normalization. Reject a backend or truncated `clients/socodevi` origin.
   Preserve the owner-visible Git before-state of both original deployment
   checkouts; no app630 files or runtime effects are needed.
5. Publish one native receipt containing task, session, root, environment,
   new row, repository, returned paths, checkout selector, effective branch,
   commit/tree, clean Git result, original-row preservation and original Git
   state comparison. On error/partial effects, stop and return that exact
   receipt for reconciliation. Do not reset/retry/clean up speculatively.

Until that owner-produced receipt exists, live attachment acceptance is
**pending and unverified**. The smallest next action is Root's corrected
contract to SAME owner/session for this single supported-ID call and readback.
No restart, installer,
shared-control publication or repair of the separate cd17684f preservation
mechanism is needed for this existing route. If a later failure identifies a
different cloner/identity boundary, that new evidence must be diagnosed without
treating this locator diagnosis as authorization to bypass it.

## Automatic escalation pass 1 audit

The initial Support response used BLOCKED solely because the original owner
had not yet performed the future native acceptance. That was an incorrect
completion boundary for this intake: the request explicitly permits establishing
the supported repository-ID correction and supplying the precise owner-only
acceptance recipe, while prohibiting Support or Root from executing it.

The audit inspected both checkouts again and reviewed the pinned tool schema,
workspace-membership enforcement and preserved test evidence. The tool schema
settles the missing distinction between a valid GitLab URL and a supported URL
argument. No new live diagnostic, provider request, attachment, source-owner
creation, publication or runtime change was needed or performed. No additional
host escalation or Human approval is missing for the established ID route.

The supported correction is complete as a Support deliverable. This does not
assert that the immutable commit is locally available, that current cloner
credentials succeed, or that a new worktree already exists. Those claims
require the SAME owner/session's receipt specified above. The original source
implementation ownership is unchanged; no platform source patch is required
to use the already documented saved-registration route.
