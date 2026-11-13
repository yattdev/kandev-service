# HUMAN-PREVIEW-RECIPIENT-ACCESS-630/r1

Support intake `ce46fcc7-e5aa-4603-ae3d-19fd2f236a0b`, Coordinator
`8ace1738-e080-47a8-85f4-f4d2e0f133db`.

**RESOLVED: the missing capability and canonical repair intake are established.**
There is no supported complete recipient-access recipe for these two existing
services in the deployed contracts inspected. No access grant, forwarding
route, secret delivery, receiving-browser acceptance, or implementation rollout
is claimed. Future owner-only acceptance remains pending, as the request
explicitly requires. The existing localhost origins and mode-0600 file links
are not receiving-browser access receipts.

## Scope and source attribution

Both authorized checkouts were inspected. Deployment remains on `main`;
unrelated tracked/untracked files were preserved. The absent `host.env` was
not replaced and no placeholder host/user/IP was used. No task data, owner
credential file, database, account token, application source or runtime was read.
No application/network/provider probe was performed.

A single read-only container/image metadata inspection pinned the deployed
Kandev container to `8409b870b5ce55ce6e1a74203c0844d15085785a4a30fe944c5088c424983b57`,
image `sha256:9a7b489e428439e090157cb96e482f8e21426ac6f75ae27402dee19fd3b3c8d4`,
start `2026-11-12T08:32:13.449867796Z`, OCI source revision
`4f736702fe0ce37a04aa87017a0c3983c744d26f`. No endpoint or private preview
state was queried. Source inspection establishes the compiled contract; it
does not attest a current recipient grant or account configuration.

Canonical `upstream/main` was fetched from `https://github.com/kdlbs/kandev.git`
and verified at `e4dc4645fdfa4ad490a6a28e2f9c64c900bbbc7f`. The personal
`origin/main` was not treated as canonical. No new branch, registered worktree,
platform task, or implementation owner was created.

## Contracts examined

| Existing contract | Actual binding and behavior | Why it does not satisfy this request |
|---|---|---|
| `GET /port-proxy/:sessionId/:port/*path` | Kandev connection authentication, `CheckSessionExecAccess`, current agentctl runtime; optional session/port subtree capability with 15-minute sliding TTL | Agentctl `createPortProxy` always forwards to **HTTP** `127.0.0.1:<port>` in the executor namespace. No per-target HTTPS trust contract, recipient-specific absolute grant, or exact app-container boot binding. A host-loopback origin is not automatically the same namespace. |
| WebSocket `port.tunnel.start` / `port.tunnel.stop` | Session runtime, dedicated HTTP server forwarding to the same agentctl port proxy | `net.Listen(":<port>")` is a new listener, not the existing Human receiving path. It has neither a recipient grant nor an HTTPS-upstream option. Do not invoke it for this intake. |
| Authenticated `POST /api/v1/attachments`, `GET /api/v1/attachments/:id/content` | Staged content requires attachment owner; claimed content uses task visibility | This is ordinary persistent attachment delivery, not a private disposable-login operation tied to a preview recipient, app-container identity and preview expiry/revocation. It does not adopt a mode-0600 task file by linking it. |
| Workspace preview publishing | Session-authorized `Repo`, `Path`, `Content` publication to agentctl's HTML preview server | Publishes workspace preview content; it does not bind an existing app HTTPS origin, pin an app container, select a recipient or provide a private login channel. Do not publish secrets as preview content. |
| `docker kandev preview stage-login <grant-id> <own-private-file>` and `revoke <grant-id>` | Broker-verified exact task root, one pre-existing operator manifest in `/run/kandev-task-preview`, no-follow bounded private file handling, immutable staging, scoped revoke | The helper does not issue a route or select a recipient. It cannot accept a different task's grant or provide a receiving-browser channel on its own. No live invocation or manifest read was made. |
| Historical exact-task preview gateway | Real authenticated browser user/session, owning task/workspace/environment/root, exact container/image/boot/model, fixed 24-hour grant, one-minute single-use handoff, expiry/revocation checks, isolated cookie host, private credentials response | Historical source, absent from the deployed backend tree. It is a **single-target HTTP-upstream** gateway, not the two-service HTTPS-aware capability needed here. Its old operator grant is not authorization for app630. |

The historical gateway is attributable to existing source commits
`f38b3ac9740c16ed9d63962ff1f68aff3ab3860a` and
`883439a99d97f8809401f6a83baa8a20279af99d`, with retained patch/provenance in
`patches/kandev-v096-task-preview*.patch` and `.local-hotfix/README.md`.
The latter commit is reachable from existing source branch
`feature/add-exact-target-ena-ojf`. This is source lineage, **not a claim of
a currently active task/person assignment**. Its later branch tip was not
used as the project base or modified.

Historical public browser endpoints were
`GET /api/v1/task-preview/authorize` and
`GET /api/v1/task-preview/credentials`; the internal control endpoint was
`POST /api/v1/task-preview/check`. The browser control requires auth enabled,
a nonsynthetic principal with a native browser session, exact recipient user,
trusted HTTPS main origin, and current authorization/container inspection.
It is not a PAT/bootstrap route. These endpoint names describe old source;
they are **not commands to try against today's instance**.

`scripts/kandev-task-preview-issue` is an operator-only grant writer, not a
Coordinator capability-discovery or route-activation API. It requires a
reviewed exact target/model, captures container boot and fixed expiry, refuses
renewal, and reports `listener_started=false`, `capability_delivered=false`.
Neither that issuer nor the old single state mount may be repurposed here.
No old preview package, listener, grant, key or binary was restored.

Therefore the observed absence is a **platform capability gap**, not proof of
a provider/host denial, an authentication failure of the disposable login, or
an app deployment failure. The native proxy also remains HTTP-only at fetched
canonical main. Historical source files/compose mounts do not attest installed
or effective recipient capability.

## Canonical repair owner and precise intake

The canonical repair intake is this already accepted Support broker request:
**`ce46fcc7-e5aa-4603-ae3d-19fd2f236a0b`**, dedup key above. Its accountable
host-side source/contract owner is the reviewed **Kandev Support worker under
`kandev-support.service`**. This packet is the concrete handoff on that intake;
no new task or competing implementation is required.

The platform source integration belongs to **`kdlbs/kandev` native
preview/gateway/auth maintainers**, reusing the existing exact-task-preview
lineage rather than creating an app-owned tunnel. Exact source boundaries:

- `internal/taskpreview/{grant,control,gateway,inspector,store}.go` from the
  retained lineage: recipient/expiry/revocation/private-login contract and
  container-boot checks. Reconcile it with canonical main; do not restore an
  old full backend or replace unrelated fixes.
- `internal/backendapp/task_preview.go` and native auth middleware: real
  browser identity and owning task/workspace/environment authorization.
- `internal/agentctl/server/api/port_proxy.go` and
  `internal/gateway/websocket/{port_proxy,port_tunnel}.go`: existing HTTP-only
  routes are not substitutes for the required pinned TLS upstream.
- Deployment broker integration: existing `scripts/kandev-task-preview-broker.py`
  is staging/revocation only. Any new schema/activation must have separate
  source review and a preserving publication mechanism.

An individual currently assigned platform task/person is **not established**
by the allowed source-only evidence and is not invented. The retained source
owner must reconcile assignment through this SAME intake before implementation;
there is no request for the Human to relay, poll, recreate an incident, or
authorize ordinary diagnosis. app630 and sibling8096 are not platform repair
owners. The original runtime owner alone performs later app acceptance.

The smallest implementation action on this SAME intake is to reconcile that
existing source owner, then add and review the HTTPS target plus recipient
delivery contract below against canonical main. Publish its exact public
schema and source-test evidence before any distinct activation work order.
This is an explicit platform source handoff, not an instruction to repair the
apps, provision a manual tunnel, or submit another Human request.

## Smallest required correction contract

This is an implementation requirement, not an installed API or activation
authorization. No complete public argv/API schema can honestly be supplied
today: `supported_complete_recipe = null` in the source receipt.

The existing preview owner must supply these missing pieces together:

1. A server-authored multi-target recipient manifest. Pin workspace, task,
   owner session, environment/root, recipient's native user identity, exact
   container/image/boot/service and loopback publication for each frontend.
   Arbitrary URL/port/recipient selection by an agent is not permitted. One
   app's grant must not authorize the other app or any direct backend port.
2. A verified TLS upstream for INATrace at **33723**, using a dedicated
   per-target trust configuration and the public certificate pin from intake,
   `4e7570768fba56c639f5245e04c213103dbefa66e6a3bccff13f47a2ce26c105`.
   Verify SAN `127.0.0.1`/`localhost`, validity and exact target identity; never
   disable verification or import shared trust. Keep the existing app HTTPS
   and browser-to-API behavior. Backend **46615** remains indirect through
   the frontend. Co-Up's approved upstream is HTTP loopback **33561**.
3. A recipient-facing origin on an already authorized private transport, with
   trusted browser TLS, deliberate host/Origin/redirect mapping, isolated
   cookies and preserved application auth/CSRF semantics. The localhost-only
   certificate cannot authenticate an arbitrary recipient-facing hostname.
   No manual tunnel, LAN/public bind or trust exception follows from this
   packet. If no suitable receiving origin exists, that trust/transport
   boundary needs its own reviewed mechanism before activation.
4. Recipient-bound absolute expiry and revocation, with no automatic renewal;
   effective expiry must respect upstream certificate expiry. Revalidate
   exact target/ownership before traffic and private credential delivery.
   Terminate access on revocation or target boot/identity replacement without
   stopping or changing the apps. Keep existing consumers/grants untouched.
5. An owner-private staging operation and authenticated recipient-only,
   no-store browser delivery for each existing disposable login. Report only
   delivery readiness/acknowledgement and opaque IDs. No secret values,
   hashes of secrets, cookies, tickets, file contents or credential URLs enter
   conversation, audit receipts or agent tool outputs. Ordinary task-visible
   attachments are not an alternative.

Native source integration and any new trust/listener/publication lifecycle are
**separate from this diagnosis-only authority**. No installer, handler hash
publication, guard change or platform restart is authorized. In particular,
the unresolved preserving-publication mechanisms of 3910/cd176 are neither
restarted nor declared solved by this packet.

## Disposable synthetic verification

The historical preview package at exact `883439a99d…` was exported to a
disposable `/tmp` directory with its original Go module/dependency pins.
No branch/worktree registration or production source modification occurred.
Its existing tests plus the accompanying diagnostic test passed with
`go test -trimpath -race -count=1 -json ./...`: **36 test/subtest passes,
zero failures/skips**. The new diagnostic confirms the existing HTTP-only
gateway cannot reach a disposable TLS-only app, and rejects anonymous,
synthetic, different-recipient and cleartext credential requests. Existing
tests cover expiry/revocation, ticket replay, target/container boot changes,
ownership loss before dial, private credential response and WebSocket teardown.

The first runtime test attempt could not bind the sandbox's loopback socket;
the exact suite was rerun through reviewed host escalation solely for
temporary synthetic `httptest` listeners. It then passed. No live app or
production API was contacted, and no TLS verification bypass was used.

`PYTHONDONTWRITEBYTECODE=1 python3 tests/test-task-preview-issue.py` and
`tests/test-task-preview-broker.py` also passed. Both use temporary state and
synthetic credentials; issuer Docker inspection is mocked. They create no
live grant, listener, route or service. This verifies the historical guard
behavior and the diagnosed limitations, not a new capability implementation.

Evidence: [source pins/receipt](human-preview-recipient-access-ce46/source-receipt.json),
[diagnostic source](human-preview-recipient-access-ce46/diagnostic-test.go.txt),
[race-test results](human-preview-recipient-access-ce46/synthetic-tests.jsonl).

## SAME runtime owner's future native acceptance

Only after the source owner publishes an installed/effective contract and its
separate preserving trust/lifecycle review, Root issues a **NEW contract** to
task `63034467-16d2-40bf-8bf4-404e06a60297`, SAME owner session
`ea88eb52-47b7-4737-8dbc-cbffbbe538a4`. This does not grant Support permission
to activate or deliver credentials. No owner-only acceptance is attempted here.

1. The owner uses the published native read-only contract to obtain nonsecret
   binding metadata. Require exact task/session/workspace/environment/root,
   actual recipient account ID, full app-container and image IDs/boot epochs,
   current ports, frontend-only targets and expiry/revoke semantics. Missing
   fields fail closed; do not substitute an actor, stale receipt or source ID.
2. Require the existing frontend container
   `9724769bdbe325d3d9c75f7ecb21772c653937ab05e7811761d50f2ef433b591`
   and backend container
   `137accd33b84e7d6ec34faccce68b14f3e1779f4b5862af1d17838ae76b5ac5d`
   from intake to remain unchanged. Supplied image prefixes `98522025` and
   `69b4dcf5` are insufficient grant pins: the actual owner receipt must give
   full identities. Co-Up container/image/root/environment and recipient ID
   were not supplied and must not be guessed. Ports 33721/46613 are obsolete.
3. Under that separately qualified contract, SAME owner uses only the
   published native recipient-access operation for the exact existing
   Co-Up33561 and INATrace33723 targets. It stages the existing disposable
   logins through the dedicated private channel, never in a message or file
   link. No app/container/DB restart, credential reset or source edit is needed.
4. The authorized recipient's native authenticated browser completes trusted
   TLS navigation and private login retrieval. Require Co-Up `/login` and
   INATrace `/en/login` with application login/session/API behavior intact,
   no certificate warning/bypass, no cross-app/backend access and no access
   from a different recipient. Owner/local synthetic login proof alone is
   insufficient receiving acceptance.
5. Verify expiry/revocation and stream closure using the published guarded
   lifecycle contract without altering app runtime/data. Publish only a
   nonsecret receipt: caller/task/session/root/environment, recipient account,
   opaque grant/route IDs, exact target identities, safe origins/cert pin,
   expiry/revocation events, private-delivery acknowledgement and receiving
   browser/auth results. No credentials/tickets/cookies are included.

Until that receipt exists, configured capability and receiving acceptance
remain distinct and unverified. This source-grounded diagnosis and exact
repair intake are the completed Support deliverable requested here.
