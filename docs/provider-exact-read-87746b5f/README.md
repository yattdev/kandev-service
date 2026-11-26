# Native GitLab exact-read compatibility candidate

Request `87746b5f-99cc-495e-848d-88c6369b5c79`. **BLOCKED for an installed, authenticated same-owner operation.** A source-only native transport/response candidate and isolated tests are provided. It is unregistered, has no CLI, and is not an auth wrapper, provider proxy or executable owner recipe.

## Verified existing paths

Both checkouts were inspected without target access: deployment main `6a08d65bdc37e07b61de869480432c52a1cd284d`; primary Kandev source `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. No Kandev source worktree was created, no canonical base was changed, and unrelated work was preserved.

Read-only public installed-file hashing returned:

| Component | SHA256 |
| --- | --- |
| `/usr/bin/glab` | `70dd1dd931a8de955098c9e27cc26d346275e8b04f8ae314b746f234409becca` |
| installed guard | `73caa9ebd359e11b1047be861de0ddb2acc456fa166c450407a64af4f840b92f` |
| Docker wrapper | `d05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41` |
| operations | `dc83829698f943fc50341432867c6b939f4ba7efeea44472bf332579b49f71af` |

The glab hash matches the intake. Public GitHub revision resolution expands the reported commit to `9b430a11f95ec78d87f19be071d1c381d8803630`; tag and commit source bytes agree for the inspected files. This is source provenance matched to the reported revision and binary hash, not a reproducible-build attestation. Full source URLs/hashes are in `upstream-provenance.json`.

The relevant native source is:

- [`internal/api/redirect.go`](https://github.com/gitlabhq/cli/blob/9b430a11f95ec78d87f19be071d1c381d8803630/internal/api/redirect.go): same-method GET redirects are permitted, including cross-origin destinations. An isolated in-memory `http.Client` test uses the exact extracted function and confirms two requests for one redirect. No credential-forwarding claim is inferred from that test.
- [`internal/commands/api/http.go`](https://github.com/gitlabhq/cli/blob/9b430a11f95ec78d87f19be071d1c381d8803630/internal/commands/api/http.go): `glab api` constructs its request through `api.NewHTTPRequest` and calls `client.HTTPClient().Do` directly. **This path does not use the GitLab SDK retry loop.** The SDK's idempotent retry option elsewhere is not evidence that this command retries HTTP status responses.
- [`internal/api/client.go`](https://github.com/gitlabhq/cli/blob/9b430a11f95ec78d87f19be071d1c381d8803630/internal/api/client.go): the shared HTTP client is created before auth-source construction, then reused by the original AuthSource. Auth selection retains environment/config/keyring/CI/OAuth precedence. OAuth can require refresh; absent credentials can select an unauthenticated client. Debug transport and custom headers are optional layers. These details matter to a one-response authenticated operation.
- `internal/commands/api/api.go`: the inspected flags offer headers, output, pagination and host selection but no no-follow control. Existing raw output/pagination processing is not a bounded curated exact-read result contract.

Kandev source `apps/backend/internal/gitlab/glab_client.go` is not an eligible substitute: it extracts a glab token and constructs a separate PAT client. This violates this request's transport-preservation condition. Its diagnostic and token-reading functions were **not executed**. A linked-change-request metadata tool is not the exact branch endpoint. No existing same-original-owner exact-read contract was found in the inspected public paths.

No target configuration, account, credential source, token, task filesystem, provider endpoint, proxy or auth status was probed. The earlier unauthenticated 404 remains only the intake's observation; it is not upgraded into an authenticated conclusion.

## Source-only implementation delivered

`candidate/exact_read.go` is a small, unregistered **native glab API transport/response component**, written for integration inside the existing client builder. It neither resolves nor exports credentials, creates a task auth script, reads environment/config, nor supplies an independent provider client. There is no main function, command registration, auth-source adapter or caller-authority producer.

The component:

- Requires nonempty exact task/session/workspace/profile agreement through an in-process caller callback, at construction and immediately before wire access. These are conditional checks on a **mocked** producer in tests; they do not authenticate real Kandev identity by themselves. CLI strings, environment variables and a boolean cannot be substituted for the missing authenticated producer.
- Accepts only a concrete native `*http.Transport`, preserving its TLS/CA/cert/dial settings through a clone, rather than accepting an opaque retry/debug transport. It refuses insecure TLS configuration. An operator proxy produces an explicit unqualified result; it is never silently bypassed or used to send CONNECT/auth traffic.
- Requires an operation deadline already established before entry, at most ten seconds, and refuses an extended/unbounded request context. The integration must apply that same context before local source/account qualification; the candidate cannot bound a hypothetical adapter that ignores context.
- Restricts the request to **GET** `https://gitlab.savoirfairelinux.com/api/v4/projects/1635/repository/branches/dev`, no query, userinfo, alternate port, encoded alias, fragment, Host override or body. It permits exactly one native auth header, plus Accept/User-Agent, and never reports their values.
- Latches one transport attempt, uses `http.ErrUseLastResponse` for every redirect, disables pooled keepalive reuse and HTTP/2 on this operation's clone, and bounds response headers to 16 KiB. It does not add a retry loop. Private wire tests count both HTTP requests and connection attempts on success, redirects, retry-like status responses, EOF and repeated submission.
- Rejects debug/custom-header/header-output/pagination settings and missing local account/source presence. Those settings are test inputs, **not an implemented native resolver**. The real integration must obtain them through existing resolution and reject unsafe settings before they can log or perform auth work.
- Reads at most 64 KiB plus one overflow byte before publishing a response projection. It emits only status, exact branch `dev` and a syntactically valid 40/64-character lowercase commit ID. Non-200, redirect, malformed/overflow/partial data or sensitive response-header names stop without raw body/header output. Unexpected author/token/body fields are not returned.
- Provides constant failure categories. Raw `url.Error`, transport, keyring or AuthSource errors must never be printed: even a rejected caller URL can contain sensitive text. The future native command must use `exactFailure` instead of upstream raw-response/error rendering.

The one-attempt latch is in-process and per operation object. It is not a new durable authorization ledger or cross-process replay guarantee. Root's separately bound single invocation remains necessary. No new credential, signed capability, sender attribution, account selection or broad network permission is created.

## Isolated verification and limits

Go 1.26.0, stdlib-only, `GOTOOLCHAIN=local`, `GOWORK=off`, `GOPROXY=off`, `GOSUMDB=off`:

```text
go test -race -count=1 -json ./...
go vet ./...
```

**11 top-level tests / 67 named cases passed under the race detector; vet passed.** The exact source-extracted current GET policy is tested separately from candidate behavior. Candidate cases cover correct projection, same/cross-origin and downgrade redirects, task/session/workspace/profile mismatch and revocation, missing binding/source/account, wrong host/project/path/method/port/query/body, request/header injection, debug/output flags, proxy refusal, status/connection retry attempts, known/unknown-length overflow, malformed/schema errors, response header limits/secrets, cancellation and stalled headers/body. Synthetic credential canaries do not reach reported categories or curated JSON.

All HTTP providers are in-memory RoundTrippers or `net.Pipe` peers; no DNS, network listener, registry, real TLS endpoint or provider is used. The mock `DialTLSContext` is a fixture, **not** a production TLS or installed guard test. The original auth resolver and installed CLI parser are not linked into this isolated package; no real account/source recognition or hidden native AuthSource behavior is certified. The candidate has not passed independent integration review.

An additional existing-binary parser fixture (`installed-parser-fixture.py`) mounted only public runtime/tool files in a private filesystem/network namespace with no owner HOME/config/data/sockets. Its first `glab api --help` command timed out at ten seconds; a bounded diagnostic rerun preserved the same failure. The later unknown-flag checks were not reached. `installed-parser-failure.json` retains the failure as **unqualified**, not a parser denial, owner failure or provider observation. No actual API request was assigned to that fixture. The passing 67 cases above are distinct source/candidate results; installed parser qualification did not pass.

The first shell test attempt could not find `go` in that subdirectory's PATH; the test then used the existing `/usr/local/go/bin/go`, with no toolchain installation. The pinned full glab module requires Go **1.27.0**, while this isolated package uses the available 1.26.0. No full glab build or dependency/toolchain download was attempted or claimed. This is an explicit full-client build prerequisite, not a reason to infer an installed fix.

## Precise remaining maintainer contract

The missing supported capability is **native exact-response execution preserving glab's existing auth resolution, supplied with a verifiable unchanged-recipient binding and safe local presence qualification**. The component above proves conditional transport behavior, not that integrated capability.

The smallest maintainable owner split is:

1. **GitLab CLI native API/client maintainer**: integrate the component at `internal/api/client.go` before debug/custom-header wrapping and before AuthSource construction; retain original host/source/account precedence. Reject missing/unauthenticated source instead of public fallback. Gate refresh traffic rather than silently renewing, switching auth types or making an extra request. Integrate one nonpaginated command path at `internal/commands/api/api.go`/`http.go`, avoiding upstream raw output and error rendering. No token extraction or curl/PAT-client substitution is permitted.
2. **Kandev launch/guard maintainer**: qualify an existing authenticated same-caller context producer for that native path, with exact recipient task/session/workspace/profile and fixed target. The supplied code deliberately does not manufacture that evidence from exported IDs, plain peer text or a new arbitrary signature. No already-supported native glab producer was found. If that binding cannot be supplied without a new reviewed boundary, return that exact integration as unqualified rather than claiming actor authorization.

This is a bounded integration contract, not a proposal for a general provider proxy or a new auth system. No installed flag or hidden endpoint is advertised. Kandev's backend PAT route cannot be used to bypass the native-client ownership requirement.

Independent review must verify the real CLI parser and original resolver with synthetic environment/config/keyring/OAuth fixtures, prove zero HTTP during local presence, fail closed on source/account ambiguity or refresh requirement, and count every request through the real native stack. Retain all candidate negatives; add auth-precedence preservation, original source errors, debug/header rejection before resolver logging, and original guard identity negatives. Build the complete pinned client with its supported SDK/dependencies. Review build reproducibility, binary provenance and a source-only diff before any separately authorized installation.

No installed guard/broker/wrapper/client/module/binary was replaced. Therefore dc838296/0297/capture/history/lifecycle and all other current hotfixes remain untouched. Future deployment-local glab installation and any caller-binding integration require a new concrete reviewed Root binding; they are not activated here. Any Kandev service replacement, restart or policy expansion requires separate scope. Rollback for this request is unnecessary because only local candidate/evidence files were added.

## Finite separately bindable future phases

`future-acceptance.json` records the original supplied recipient and two conditional phases. **Neither is an installed command or authorized owner operation today.**

First, after native integration/build/independent review and separately admitted preserving installation, Root may bind one **LOCAL** same-owner account/source-presence qualification: zero provider requests; retain original host/source precedence; report only host-match, account-presence and source-presence/category, native binary/policy identity and a constant category. No `auth status`, `whoami`, token/header/value output, source path, refresh, unauthenticated probe or fallback. Unknown is a stop condition, not absence or permission denial.

Only if that local phase qualifies can Root bind one later exact native authenticated GET, one response, no redirect/retry/pagination, the fixed ten-second/16-KiB-header/64-KiB-body bounds, original caller/profile/account/source unchanged. Require a closed schema with terminal status and literal dev/commit ID. On redirect, non-200, refresh need, ambiguity, timeout, overflow or parser failure, stop without a second request or account/source substitution. Preserve original failed evidence. A branch response does not independently identify the remote account or prove other repository/review authority.

No runnable owner recipe is supplied until those concrete prerequisites are qualified. This is not a renewed Human approval request for dev-pin; it identifies the missing native transport/identity integration and its maintainers. Support performed no owner operation, target read, credential lookup, message, installation, activation, service restart or publication.
