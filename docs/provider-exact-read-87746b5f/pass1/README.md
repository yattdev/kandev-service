# Native exact-read escalation audit

Request `87746b5f-99cc-495e-848d-88c6369b5c79`, escalation pass 1. **BLOCKED for a supported same-original-owner exact read.** This audit removes the prior parser uncertainty and identifies an additional whole-invocation boundary. No installation, owner operation or provider request occurred.

## Changed findings

The installed glab binary, SHA256 `70dd1dd931a8de955098c9e27cc26d346275e8b04f8ae314b746f234409becca`, now completes a private parser-only fixture: `api --help` exits0, while `api --no-redirect` and `api --no-retry` both exit1 with unknown-flag errors. The fixture has no owner HOME/config/task mounts, inherited credential environment, socket or external network. Synthetic update/telemetry/prompt controls and closed stdin allow parser qualification. These are **fixture controls, not a proposed owner workaround or a change to real caller environment**. No API endpoint was assigned.

The original timeout is preserved. Because several synthetic settings changed together, this result does not identify the unique cause of that timeout. It does establish parser availability and absence of the requested switches. Account/source state remains UNKNOWN; this is not an auth, provider, filesystem or role-denial observation.

New pinned public source inspection of `cmd/glab/main.go` and `cmd/glab/telemetry.go` establishes that normal startup registers telemetry finalizers and performs post-command update handling. Their applicability is controlled by configuration, environment and command exclusions. **The actual owner's values were not read.** The main path can use client instances other than the one serving `glab api`. Therefore a gate installed only on that API client's transport cannot certify one response for the whole native invocation.

The original transport component remains SHA256 `8d14166adbf5a4d511b47c094a7537cce3f6759d7965f0b797c5ea4fedc5ce64`. No partial source is relabeled as a complete native feature. New private tests show:

- A late redirect-policy overwrite still cannot send a second request through the gated client.
- A retrying outer transport cannot send a second request through it, including 429/500/503 responses.
- A refresh-shaped request is denied before wire access and cannot be followed by a target GET under the consumed budget.
- A **separate** auxiliary client is outside this per-client budget. The characterization deliberately observes two private fake requests. That is a recorded gap, not a passing whole-process one-request assertion.

All 15 top-level / 74 named source/mock cases pass under the race detector, and vet passes. The passing count includes that explicit gap characterization; it does not qualify the complete required route. Providers are in-memory RoundTrippers/net.Pipe only; no real network, SDK dependency download or installed change is involved. `run-candidate-edge-tests.py` copies the exact original source component and tests into a private temporary module and adds only the new cases. The original candidate and historical receipts remain unchanged.

## Both checkout and authority audit

Deployment main was re-inspected at `5e06b6660488af80f09d101ec0bae23490915cf0`; primary Kandev source remains `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. No clean worktree was created, no origin fork was treated as canonical, and no unrelated source was edited. The public glab files resolve to `9b430a11f95ec78d87f19be071d1c381d8803630`; `source-audit.json` records exact URLs and hashes. Glab is externally packaged in the deployment, not implemented by the provided Kandev backend checkout.

The Kandev backend GLabClient still extracts a glab token and passes it to another PAT client. It is ineligible under this request's same-transport rule; none of its token/diagnostic functions was run. More host authority does not make that substitution permissible.

Existing Kandev source has kernel-peer/pidfd and launch metadata primitives. The operations module's `TaskLifecycle.peer/caller` demonstrates their use, but its public lifecycle path is Coordinator-gated. It is **not** a supported ordinary Review-owner native glab identity adapter. Glab's current `DefaultFactory.ApiClient` takes a host and builds its original client; it has no authenticated task/session/workspace/profile argument. The missing item is a narrow native binding/exposure using existing verified launch context, not a reason to invent a new signed grant, copy exported IDs as proof, invoke a Coordinator route from the Review owner or substitute Root's account.

The full glab module declares Go1.27.0. The isolated tests use the existing Go1.26.0 with downloads disabled. The inspected standard platform SDK paths did not expose a Go1.27 SDK; this is not an exhaustive cache inventory or a claim that no such SDK exists anywhere. A complete pinned native build, resolver integration and full guard/CLI acceptance remain unqualified. No toolchain/package download was attempted.

The newer Polygon WorkingDir fix remains installed as operations SHA256 `25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf`, preserving the earlier dc838296/0297/capture/history/lifecycle/volume superset. This escalation did not change it. Glab, guard, broker, wrapper and client hashes are unchanged. No credentials, target files, task/session metadata, actual account/source presence, proxy settings or provider data were queried.

## Exact maintainable component and next action

The remaining owner action is **one native-source integration and review**, before any installation:

1. The **GitLab CLI native client/command maintainer** must integrate the transport component through the original `internal/api/client.go` resolver/builder and fixed `internal/commands/api` entry, preserving configured host, environment/config/keyring/CI/OAuth precedence and original AuthSource. Factor a non-networking local-presence phase from the existing resolver rather than using `auth status`, invoking AuthSource.Header, copying tokens or creating a task auth wrapper. Stop on missing/ambiguous source, refresh need or an unqualified proxy without fallback or configuration mutation.
2. That maintainer must close the **native invocation lifecycle** at `cmd/glab/main.go`/`telemetry.go`: the exclusive operation must not register/send telemetry, check updates, start a pager, expand an executable alias or print raw debug/auth errors. Use a narrow code-level command exclusion consistent with existing native skip mechanisms; leave normal CLI/operator settings unchanged. Merely advising caller environment changes does not provide this contract.
3. The **Kandev launch/guard maintainer** must qualify the original recipient binding supplied to that native entry using existing authenticated launch/peer primitives. Bind exact task/session/workspace and the actual effective profile; do not use another task's default, a caller PID/ID string, a new actor or fake User attribution. No supported ordinary-owner native glab exposure was found. This is a separate integration boundary, not a new approval of dev-pin or a license to broaden Review privileges.

These are specific source/package responsibilities, not a general provider proxy or speculative auth redesign. The provided Kandev checkout cannot complete the native client semantics by substituting its PAT transport. The unregistered core alone has no executable owner entry. A separately qualified full native source package/build must include the original resolver and startup path, with a real trusted producer; synthetic callbacks and an original binary's parser result cannot establish that integration.

Independent review must prove zero HTTP in LOCAL presence and exactly one fixed GET in the read phase across the **whole invocation**, including finalizers and auth refresh. Retain all source-case negatives; add actual native resolver fixtures for env/config/keyring/CI/OAuth and source failure, original guard binding negatives, operator policy preservation, and output/log redaction before ordinary startup can emit private details. A complete Go1.27 native build/dependency/provenance receipt and reviewed preserving binary/binding installation recipe are prerequisites. Installation remains outside this source-only request.

## Root-bound phases remain conditional

`future-acceptance.json` preserves the original user-supplied Review task/session/profile/workspace and the fixed HTTPS host/project1635/branchdev. These declarations are not fresh live observations or authenticated grants.

No current executable command/reference is qualified. After native integration, complete source/build review and a separately admitted installation, Root may bind one LOCAL source/account-presence qualification with zero HTTP and credential-free category/boolean reports. It must not contact a provider or report secrets, values or source paths. Unknown is a stop condition. A later separately bound exact GET may proceed only with unchanged original client/account/source/caller and the fixed request/deadline/size/no-follow/no-retry constraints. All raw errors and responses must stay behind the curated report boundary.

No owner retry, existing glab API invocation, task message, target probe, install, restart, caller/profile change or token transfer is authorized by this result. No external publication was attempted. The blocker is the missing complete native capability, not Support's host-read permissions or renewed Human approval of the metadata objective.
