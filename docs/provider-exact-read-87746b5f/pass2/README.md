# Native exact-read final escalation

Request `87746b5f-99cc-495e-848d-88c6369b5c79`, escalation pass 2. **BLOCKED: no supported complete same-original-owner native operation is qualified.** This is the final bounded source/compatibility disposition, not a request for another owner probe or renewed approval of dev-pin. The original owner remains untouched.

## What this pass established

Both checkouts were inspected again. Deployment main parent is `3feef31ed52fc24c0ab98ce615db1ab3124b1f7e`; primary Kandev source remains `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. No new clean worktree or platform branch was created, so no fork was substituted for canonical upstream. Unrelated dirty/untracked work was preserved. The Kandev backend's `GLabClient` still calls `glab auth status -t` and transfers a parsed token into its PAT client. Its implementation was read, not executed; it cannot satisfy this request's original-transport contract.

The installed native glab binary remains SHA256 **70dd1dd931a8de955098c9e27cc26d346275e8b04f8ae314b746f234409becca**. A fresh read of six public installed code files confirms the guard/broker/client/wrapper and operations module remain unchanged from the pass1 public-code receipt. Operations remains **25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf**, including 1daf and the earlier image/capture/history/lifecycle/volume fixes. The newer e880 source candidate remains uninstalled and is not touched by this request. This was a hash-only public-code read, not Engine inventory, owner execution or task-state inspection.

The previous installed private parser qualification remains valid for that identical binary: no supported `api --no-redirect` or `api --no-retry` switch exists. No parser or provider retry was needed here. The existing source-only transport component is unchanged at **8d14166adbf5a4d511b47c094a7537cce3f6759d7965f0b797c5ea4fedc5ce64**. Its original source commit is `a7ff58d411c5f4df7346380e25dead0b56823440`. It is not a native executable entry or authenticated caller producer.

## New exact-source observations

`native-startup-audit.json` pins public revision `9b430a11f95ec78d87f19be071d1c381d8803630` and the exact source hashes/line order. Native `main` calls configuration initialization, then `cmdutils.NewFactory(..., true, ...)`, before command handling. `NewFactory` calls `BaseRepo`; its `resolveRepos=true` path can invoke `NewClientFromConfig`, repository resolution and the repository SDK's `BaseRepo`. Consequently, installing the gate only inside `glab api` does not cover all earlier resolver/repository paths. Telemetry finalizers and update handling remain the additional paths already identified in pass1. This is a static call-order observation, not proof that any such path ran for the real owner. No claim about configuration-init writes or the owner's remotes/settings is made.

The new private fixture extracts **three function bodies verbatim** from the hash-pinned native `internal/api/client.go`: `NewClientFromConfig`, `NewHTTPRequest`, `storedOAuth2Expiry`. They compile and execute with deliberately small configuration/SDK/OAuth/logging dependency doubles. No body transformation or replacement credential-selection algorithm is used. **This is resolver control-flow qualification, not qualification of actual file/keyring/CI/OAuth dependencies, native factory startup or an installed auth source.** The doubles never load real configuration, environment credentials, keyring data or sockets, and never send HTTP.

Twenty-five named observations across five top-level tests pass with race detection and vet. They demonstrate:

- Environment PAT precedence over stored OAuth, explicit environment OAuth, stored/keyring PAT, PAT preference over CI job-token, job-only and access-token-only OAuth selection preserve the native branching.
- Access-token, job-token, proxy and custom-header errors are surfaced; explicitly missing keyring/OAuth credentials reject, while the ordinary no-credential case selects the native **unauthenticated** source.
- That unauthenticated source can produce a native request without an auth header. It is not an authenticated presence or exact-read operation.
- The resolver does not request user/account fields. Token selection alone is not proof of local account presence or remote account identity.
- The resolver invokes custom-header resolution and reads credential values before returning a client. A refresh-capable OAuth source is constructed even though `Header` has not yet been invoked. Therefore calling this existing builder cannot certify a no-construction LOCAL presence phase.
- A refresh-read error with a retained access token follows the native fallback and passes the raw dependency error to the debug logger. A synthetic canary confirms that path. This is a redaction-gap characterization, not an assertion that real credentials were logged or that the installed owner enabled debug.
- Original stored-expiry handling and the existing environment-opt-out behavior are characterized. The latter is explicitly **not** proposed as an owner auth-source substitution.

The unchanged transport/edge suite also passes again: **15 top-level tests / 74 named observations**, race and vet. Its separate-client auxiliary-request case remains a deliberate counterexample. In total this pass records **20 top-level tests / 99 named observations**, including gap characterizations, not 99 passing whole-invocation assertions. Mock providers are in-memory RoundTrippers/net.Pipe; no provider/network operation occurs.

Reproduce the new source test with an already-fetched, exact public source file:

```sh
python3 docs/provider-exact-read-87746b5f/pass2/run-native-resolver-fixture.py /path/to/public-pinned/internal/api/client.go
```

The runner rejects any source hash other than `f26aa1eb8acb99c39c2edb4f1315b9423e80d3f91aaf09e003f327e6691d5d82`, extracts the functions into a private temporary module, and disables module/toolchain downloads. It never fetches source or accesses an owner. The upstream license is retained in the parent directory.

## Precise remaining source/build boundary

This is not blocked on Support's host authority or another approval of the metadata objective. Additional host diagnostics cannot supply a native command, original auth integration or an authenticated ordinary-Review launch adapter that the current contracts do not expose.

The **GitLab CLI native API/client/command maintainer** owns the minimal integration in the pinned CLI package:

1. A native exclusive entry must be selected before ordinary `config.Init`, factory/repository resolution, executable aliases, pager, debug rendering, telemetry registration and update handling. Normal commands keep their existing behavior and operator configuration. Synthetic environment workarounds are not an implementation of this boundary.
2. Factor the existing resolver's local selection/presence path before auth-source construction and header application. Preserve its native host and env/config/keyring/CI/OAuth precedence, but report only closed categories/booleans. Source paths, token/header values and raw dependency errors must not be rendered. Missing/ambiguous account/source or refresh need stops the operation, without public fallback or source substitution. Native config/header-command/keyring behavior must be qualified with the real dependencies, rather than inferred from these doubles.
3. The fixed read phase must use the **same native original AuthSource and transport builder**, with the gate installed before any refresh can send. It must avoid SDK pagination/retry paths and the raw API response/error renderer. Count all native invocation HTTP, not just calls to one client's gate. The fixed target remains HTTPS `gitlab.savoirfairelinux.com`, GET `/api/v4/projects/1635/repository/branches/dev`, no query/body, no redirect/retry and the retained 10-second / 16-KiB-header / 64-KiB-body bounds. Stop on proxy/TLS/auth/response ambiguity; do not silently change operator policy.

The **Kandev launch/guard maintainer** owns the concrete authenticated producer for this native entry. Existing kernel-peer/pidfd and backend launch primitives are building blocks, not an exposed ordinary-Review glab operation. The entry must receive a verified unchanged task/session/workspace/effective-profile binding before configuration or credential access, using the actual original launch context. Exported IDs, a plain callback returning the expected IDs, a Coordinator-only lifecycle route or another account are not substitutes. No new signed grant, wrapper, caller override, authority or launch was created here.

The pinned native module requires Go **1.27.0**. An explicit offline SDK preflight of its exact `go.mod` rejects the available Go **1.26.0** before package compilation. `pinned-sdk-preflight.json` records this as a **module SDK preflight**, not a full native build: the complete native source package/dependency set is not supplied by the Kandev checkouts, and these extracted tests do not compile it. No SDK/package download or installation was attempted. A qualified complete native source/build and the original resolver dependencies are required; lowering the pinned SDK requirement would not qualify it.

The smallest next action is one separately scoped native-package and launch-binding integration against this frozen contract, with the supported SDK/dependencies, followed by independent full-stack review. This source-only request has produced the transport candidate and concrete source fixtures; it cannot truthfully supply the missing native producer or claim a complete integrated build. No installed patch or compatibility command is being withheld behind a generic Human approval request.

## Independent-review and future acceptance contract

No independent full-stack integration review has passed. Before any installation, the reviewer must inspect the complete native source diff, real resolver dependencies and trusted producer, not only these callbacks. Required negatives include wrong task/session/workspace/effective profile before config access; wrong method/host/path/project/query; same/cross-origin redirects; retries hidden in SDK/auth/auxiliary clients; public fallback; missing/locked/ambiguous auth source; refresh; debug/header-command leakage; proxy/TLS changes; cancellation/deadline/header/body overflow; and original operator-policy preservation. LOCAL must have zero HTTP including initialization/finalization; READ must have at most one wire GET total. No output, log or error path may expose credential values, raw headers, source paths or provider error bodies.

`future-acceptance.json` preserves the two finite phases and original declared recipient. They are **conditional review requirements, not installed schema/commands, live observations, authenticated grants or delegated owner operations**. No executable local-presence or provider-read command is qualified now. Account/source presence remains UNKNOWN.

After qualified source integration/build/review and a separately admitted preserving installation, Root may bind one LOCAL same-original-owner source/account-presence operation with zero HTTP and curated booleans/categories. UNKNOWN stops. Only a later separately bound fixed GET may follow, retaining the original caller/profile/native account/source. On any uncertainty, no second request, auth fallback, provider probe or account substitution is permitted. Existing unauthenticated 404 evidence proves none of those future conditions.

No owner files/configuration/credentials, task state, messages, queue, provider data or actual account/source were accessed. No real request, installed change, launch/restart, allocation, activation or publication occurred. The original review restrictions and all installed Kandev fixes remain intact; no rollback is needed.
