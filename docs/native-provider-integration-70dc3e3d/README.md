# N385 native provider integration — source components, whole route blocked

Escalation pass1 adds a supported private-source dependency repair and narrows
the initial regular-file trace claim: XDG could follow an authentication-file
alias or block before main. See [the newer source/build/review result](pass1/README.md).
The historical plain-build recipe does not produce that repaired artifact.

Request `70dc3e3d-d51a-47c0-a69c-a90723494dac`. This is the separately authorized native integration/build phase after terminal `87746b5f`. **SOURCE COMPONENTS QUALIFIED; WHOLE ROUTE UNQUALIFIED; NOT INSTALLED; owner acceptance NOT ADMITTED.** The original Review account/source presence remains **UNKNOWN**.

The supported SDK and complete-source build gap is resolved. The authentic original-launch issuer boundary is not. A production entry deliberately returns `EXACT_READ_UNQUALIFIED`, exit 78, before glab/auth configuration or broker IPC. There is no activation flag or runnable owner LOCAL/READ command in this result.

## Exact source and build

- Complete public GitLab CLI source was fetched from `https://github.com/gitlabhq/cli.git` at `9b430a11f95ec78d87f19be071d1c381d8803630` (v1.130.0), with no owner credentials. Native candidate commit: **`abb89a86b506f0690fcebe8db30ff7e1e1d8f78d`**, branch `support/native-exact-read-70dc3e3d`. All 19 changed Go files match manifest SHA256 **`ea7917c228d1ea327dce30cc6d1db0c92caa0710901f74f3d1ea8f29570dc407`**. Upstream license, go.mod and go.sum are preserved.
- Kandev canonical `upstream/main` was fetched and verified as **`da5492db9ae2e24188a3cc4583cb721c5ce322b8`** from `https://github.com/kdlbs/kandev.git` before creating the source worktree. Backend candidate: **`b3a94e800d62bf3a4cda42873315b985010b16cf`**, branch `support/native-binding-70dc3e3d`. Its 14-file manifest SHA256 is **`0268ba64b267cdbf95eff7881f884f1fedc80ec1c894d6bcc9b30ee3dedff572`**. The personal fork was not substituted for canonical upstream.
- Deployment bridge changes are four explicit source/test paths on deployment `main`; their exact bytes and diff are in `deployment-source-manifest.json` and `deployment-bridge.patch`. Unrelated local files were preserved.
- Official Go **1.27.4 linux/amd64**, 70,680,823 bytes, SHA256 **`7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840`**, was checked against official Go download metadata and extracted only under `/tmp/kandev-70dc3e3d/sdk`. It satisfies pinned module minimum Go1.27.0; the module requirement was not lowered. No installed SDK or task PATH was changed.
- All **158** locked public module records and archive/module hashes are in `dependency-manifest.json`. Fetch used public module proxy/checksum infrastructure with direct fallback disabled and no owner authentication. `go mod verify` passed. Complete pristine and candidate CLI builds subsequently ran offline.
- Complete candidate binary: `/tmp/kandev-70dc3e3d/bin/glab-candidate`, **77,120,035 bytes**, SHA256 **`e61586bfcee0567ff30b2cd8d3eb22dcdf6a1dab1bb79b7b1b0c3c1d4dde014a`**. This is a DEV source build, not a replacement for the installed release. `build.json`, `binary-build-info.json`, source patches and the offline reproduction script bind source, SDK, dependencies and flags. A second offline build using a fresh compilation cache reproduced the same bytes; no independent second-machine reproducible-build claim is made.

Patches retain exact added/removed source bytes with zero context; use `git apply --unidiff-zero` for offline review application. Both checkouts were inspected. No installed file was replaced. Installed hash pins retained from earlier receipts are historical, not fresh installed-byte verification in this phase. `preservation.json` records that distinction.

## Implemented native components

The reserved native entry is selected at the beginning of main, before ordinary `config.Init`, factory/BaseRepo resolution, aliases, pagers, debugging, telemetry registration and finalizers. Ordinary arguments retain their prior path. Ordinary resolver behavior is unchanged apart from equivalent shared helpers and a nil-default internal transport gate.

The strict path uses actual native config/YAML, native auth resolver, keyring dependency and original HTTP transport construction in private fixtures. Local metadata selection precedes AuthSource/header/custom-header-command/refresh construction. Native environment/config/CI/OAuth precedence is retained; ambiguous account/source, unavailable metadata-only keyring proof, missing credentials or refresh requirement stops instead of choosing a public fallback. Local configured account presence is not remote account identity or provider permission.

Config reading is bounded and uses directory-by-directory no-follow opens and one regular-file FD, with permission-mode/type/size checks. Native Git selection stops on executable ambiguity and executes the pinned `/usr/bin/git` only after identity validation. Errors and reports omit credential values, usernames, source paths and dependency errors.

The conditional READ uses the same native AuthSource and transport builder. Its gate is attached before AuthSource construction. It fixes HTTPS host, GET, project1635 and branchdev with no query/body, redirects, SDK retries or pagination. The bounds are 10 seconds, 16KiB wire headers and 64KiB body. Ambiguous proxy/TLS/auth policy stops. Empty authentication cannot become anonymous fallback. Responses are projected to status and exact branch name/commit ID; duplicate or case-alias fields reject, and error bodies are not emitted. These components are exercised through real native dependencies, not only extracted function doubles.

## Implemented identity producer and its limit

The backend producer receives the original accepted Unix peer FD via SCM_RIGHTS. It checks kernel SO_PEERCRED/SO_PEERPIDFD and process birth continuity, bounded real ancestry, existing task-root HMAC, physical root/cwd, exact current execution/session/incarnation and **effective running execution profile**. The Manager uses only a current authenticated cached descriptor and a closed canonical SQL projection; binding makes no HTTP discovery call. Shared revision/uncertainty fences cover descriptor lifecycle and endpoint-client replacement, including late status responses.

The private bridge has closed bounded request/response schemas, stable execution-generation digest and nonce binding. The deployment broker authenticates before dispatch and forwards its original connected FD, rather than trusting a body PID. The backend constructor/Serve is **unregistered**: no production listener, endpoint bootstrap or key wiring was activated.

These facts authenticate the requester to a genuine backend. **They do not authenticate that backend to the native consumer.** The consumer currently has a fixed socket path, a caller-known root token, a nonce and public expected IDs. The guard maps the socket into the original namespace, while the public guard/AppArmor/seccomp sources permit nested bwrap/user/mount namespaces. A same-actor substitute endpoint can answer with those public IDs and nonce. The private conditional-reader counterexample reproduces schema acceptance of fabricated issuer facts; it is a failed provenance oracle, not a positive authorization test.

No supported client-verifiable original-server/original-namespace admission mechanism was identified. A fixed path, same UID, expected body fields or callback is insufficient. The production `currentBinding` therefore always rejects; conditional readers have no production caller. No signed grant, trust anchor, inherited auth wrapper, caller override or launch replacement was invented to bridge that gap.

The precise remaining owner is the **Kandev authenticated launch/guard maintainer**: disposition a supported original-launch issuer/admission channel compatible with the unchanged Review role, or separately scope the missing trust boundary. The backend bootstrap must then be integrated and independently reviewed. This is not another approval of the bounded metadata objective, and another owner probe cannot resolve it.

## Tests and independent review

Fresh source/private results:

- **51 native top-level tests /190 named cases pass under race detection**, including actual native config/auth/transport dependencies; complete native offline build and vet pass.
- **16 platform top-level tests /40 named cases pass under race detection**, using real private SQLite, Unix SCM_RIGHTS/pidfd and own synthetic process identities. One helper-parent is skipped; its controlled child executes. Vet, SQL guard and mandatory normal Kandev commit hooks pass.
- Existing deployment broker tests pass: 27 unittest cases plus real Unix handler/policy assertions; unchanged client regression passes. Four new original-FD/schema/HMAC protocol cases pass.
- All prior **20 top-level /99 named observations** pass again: 25 resolver-control-flow observations with dependency doubles and 74 transport/edge observations. They retain their original counterexample/gap labels. They are not 99 whole-invocation approvals.
- Negatives cover identity and generation mismatch, stale/cache mutation, wrong host/method/path, empty/public fallback, locked/ambiguous sources, unsafe config files, shadowed Git, debug/header-command canaries, redirects/retries, TLS trust/hostname, timeout/cancellation/overflow, strict JSON and secret/error reporting. See `test-observations.json` and exact raw test logs for each oracle.
- The whole **built binary** was traced in both closed LOCAL and READ phases with private synthetic HOME/XDG and no owner credentials: exit78, empty stdout, **zero network syscalls and zero glab/auth config opens**. A pinned XDG dependency opens nonsecret `user-dirs.dirs` during package initialization before main. Therefore this result does not claim that all configuration is untouched before binding, or that main's deadline controls pre-main initialization. The trace is rejection qualification, not positive whole native/authenticated acceptance.

Distinct reviewer `/root/review_e880` inspected the complete source components, startup/real resolver/transport, backend SQL/cache/FD and deployment forwarding semantics, and verified exact file hashes. No remaining component-blocking findings remain after cache fencing, Git executable race and duplicate/case-alias projection corrections. **Whole-mode approval is withheld** for issuer/bootstrap and the stated pre-main limitation. This was independent source review/hash verification; tests were run by the primary/implementing Support agents, not independently re-executed by that reviewer.

Normal native git commit used no hook bypass; optional Lefthook is not installed and there are no active native repository hooks. The native full changed-file comment checker reports the same three findings on exact upstream baseline; all new files pass. This is not a green full-native-lint claim. The first platform hook lint finding was corrected, reviewed and rerun successfully. Logs retain both facts.

## Preserving preparation and future acceptance

`future-contract.json` is a **conditional contract, not executable instructions or delegated owner authority**. No unconditional LOCAL or READ command is qualified. Before Root can separately bind installation: establish genuine original-launch issuer proof, integrate actual bootstrap without changing actor/profile/account, repeat full-stack independent review and whole-invocation tests, and account for the deployed core/controller source/build hotfix superset and exact rollback. A Python per-request operations-module swap cannot activate this compiled backend/native work.

After those prerequisites and a separately admitted preserving installation, Root may bind exactly one original-owner LOCAL presence qualification with zero HTTP and closed categories/booleans. UNKNOWN/missing/ambiguous/refresh stops. Only a later separate binding may admit one fixed GET with the original source/account and the recorded limits. The earlier unauthenticated404 establishes no account or provider permission. No retry, alternate account, curl token bridge, new actor or public fallback is implied.

No target task files/configuration/credentials, account, state, messages, queue, provider or resources were read or operated on. No recipient launch, owner acceptance, installed change, service restart, allocation or publication occurred. Existing image/capture/history/lifecycle/volume fixes and e880/1daf remain untouched. No live rollback is needed; source commits can be independently reverted.
