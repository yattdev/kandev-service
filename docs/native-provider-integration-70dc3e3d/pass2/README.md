# N385 final source escalation: issuer and pre-exec boundaries

Request `70dc3e3d-d51a-47c0-a69c-a90723494dac`, escalation pass 2: **BLOCKED for the complete route; NOT_INSTALLED; original-owner LOCAL/READ NOT_ADMITTED.** Account/source presence remains **UNKNOWN**. Source/build components remain qualified only within their recorded private fixture scope.

The supported isolated native build remains complete. This pass adds an independently reviewed actual-kernel issuer counterexample, characterizes a pre-exec loader limitation, reruns the source/auth/build preservation cases, and narrows the remaining maintainer contract. It does not enable a conditional reader as an authenticator.

## Exact sources and build

Native test commit **`838f0022131025e8900a34156b807340b361ff24`**, parent `ea77cd04299bccb59e4abf603be478ea31e511b7`, adds only `internal/nativeexact/issuer_kernel_linux_test.go`. Its source SHA256 is `dd7f38b932b3a633675c2607fcf7aa59d7ab7f4d67b0849c7783456400b1fdc3`. [Exact delta](native-source-delta.patch) contains no production change. The retained native main, auth resolver, transport, issuer gate and XDG repair are unchanged. The nine-file pass1 manifest `5050d34999b63de7932bf907cd1d822290803169a683fa6e31c35b9af46b12fd` was verified again. Public native base `9b430a11f95ec78d87f19be071d1c381d8803630` remains an ancestor.

Backend producer stays clean at `b3a94e800d62bf3a4cda42873315b985010b16cf`, based on the previously verified canonical `kdlbs/kandev` `upstream/main` revision `da5492db9ae2e24188a3cc4583cb721c5ce322b8`. Both primary checkouts and the retained source worktrees were inspected. No new worktree or remote fetch was necessary; no new remote-freshness claim is made. The source tree's unrelated work is preserved.

Fresh complete offline build `/tmp/kandev-70dc3e3d/bin/glab-reproduced-pass2` is **77,122,635 bytes**, SHA256 **`7a40ed9cdb147125a4653539188d063090bb6c05bf776d91e2d8e719d0497a41`**. It is byte-identical to both pass1 builds. The existing verified official Go1.27.4 SDK is reused; executable SHA256 was rechecked as `de0ae3e082ce7599eae4fb69fa2ef1e43b8f31ffd3fce62cdf81930aa9005050`. There were no new downloads, installed SDK/PATH changes or lowered Go requirements.

The supported recipe still uses `-modfile /tmp/kandev-70dc3e3d/pass1/native-build-input-v2/candidate.mod -mod=readonly -trimpath -buildvcs=false`. The explicit private XDG source replacement remains declared; pristine module sums do not attest that modified source. Original module verification and seven provenance tests pass. [Build record](build.json), [commands](checks.json), [preservation](preservation.json), and the [prior compiled-dependency manifest](../pass1/compiled-dependency-inputs.json) identify the exact inputs. This is same-machine reproducibility with the declared private replacement path, not installed-release or cross-machine attestation.

## Existing-authentication audit

Two independent Support source reviews found no existing supported channel that authenticates the original issuer to this native consumer before configuration/auth access:

| Inspected contract | What it establishes | Missing reverse direction |
|---|---|---|
| Root HMAC and request nonce | Caller scope and response correlation; no used-nonce replay registry | Task knows its token; an impostor can reflect nonce/public IDs |
| SO_PEERCRED, pidfd, SCM_RIGHTS | Live original client identity at backend | Consumer has no trusted expected original-server identity |
| Guard socket pathname and ownership | Mount selected by the original guard | Task-created nested namespaces do not provide an immutable original-mount baseline |
| FD3 in `launcher_pipe_unix.go` | One-way backend-to-agentctl parent liveness | Not a native response/issuer channel; survival launches may omit it |
| Provider `exec.Cmd` in process manager | Existing provider launch/environment | No issuer `ExtraFiles` handoff; controller credentials are stripped |
| `launchwrapper.Spec` v1 | Authorized source and argv prefix | No expected server birth/socket/namespace/key identity |
| Provider HTTPS | Provider hostname authentication | Does not authenticate the local launcher; a preliminary provider request violates LOCAL0HTTP |

The inspected retained platform files are hash-bound in [issuer-contract.json](issuer-contract.json). Office runtime JWT and GitHub credential reissue keys belong to other contracts; they cannot be borrowed to authenticate the original Review issuer. No key or credential was read. Source signing references alone are not an available original-launch channel.

An implementation could reuse existing authority without issuing a new privilege, but it still needs a consumer-verifiable original-launch input. Adding a socket, key, FD or namespace field does not by itself establish how the already-running original recipient obtains that input authentically. No such bootstrap is implemented or registered. A body identifier, environment identifier, plain callback, same UID or selected PID is insufficient. Retrospective FD injection, actor replacement and new trust grants are not performed or treated as authorized substitutes.

`currentBinding` therefore remains `CALLER_ISSUER_UNQUALIFIED`, and native main returns 78 without broker IPC. The source producer authenticates the requesting client; it does not solve reverse issuer authentication. This conclusion uses source and private fixtures, not a failure to exercise reviewed Support Host authority.

## New kernel counterexample

The new native test uses a real private Unix listener, real native conditional decoder/dial path, restrictive temporary directory/socket modes, and actual `SO_PEERCRED`. The counterfeit satisfies the same-UID/live-PID premise and reflects fresh public facts and nonce. Its correctly framed response passes **only the conditional source decoder**. Stale nonce and wrong task are rejected; production `currentBinding` remains closed in every case.

The dial seam selects a private socket rather than the production fixed path. This is a kernel-credential counterexample, not a tested mount-namespace exploit, genuine backend issuer, actual owner binding or new grant. The listener/goroutine is deadline-bounded and joined. It supplements the previous `net.Pipe` counterexample with actual kernel peer observations.

The exclusive grammar is exactly the literal first argument `kandev-exact-read`, followed by `local` or `read`. XDG deferral and native dispatch use that same first-argument predicate. Trailing unsupported flags deny before config/IPC; leading flags or the token elsewhere stay on ordinary glab's unchanged configuration/alias path. They are not qualified exact-mode invocations. Scanning all arguments would change ordinary command/payload semantics and is not introduced.

## Dynamic-loader counterexample and qualification limit

The unchanged built candidate uses CGO and the ELF interpreter `/lib64/ld-linux-x86-64.so.2`. Reviewed launch/guard source does not supply a qualified pre-exec loader-environment contract to the native consumer. Application-level XDG deferral and the Go watchdog cannot govern code that runs earlier in the dynamic loader.

[New private fixture](../../../tests/test-native-issuer-startup.py) compiles a synthetic constructor which reads a private synthetic canary. A constructed environment supplies that library via `strace -E LD_PRELOAD=…` **only to the traced private candidate**, not its supervisor. No original-owner/ambient environment, account, keyring, config or credential is read. Raw read/network tracing excludes payloads. Compiler and trace processes use separately owned process groups, bounded waits and exact-group termination/reaping on unexpected timeout.

All four cases finish with 78, empty stdout and the fixed denial, with zero network syscalls. Clean LOCAL/READ perform zero synthetic-canary opens. The two injected cases each open/read the synthetic file in the constructor before Go's issuer denial. [Results](loader-counterexample.final.json) retain those distinctions. This proves a limitation of an unconditional whole-invocation claim; it does not establish the original recipient has an injected loader environment, or invalidate clean-environment fixture results.

No post-main environment check is represented as a pre-exec fix. No static-build substitution, loader-policy override, installed wrapper or credential bridge is introduced. The maintained original-launch contract must qualify both issuer origin and the executable/pre-exec environment before whole-invocation claims can be made.

## Fresh tests and distinct review

All current checks pass:

* Native source/auth/config/transport race suite: **52 top-level /194 named cases**, including the three new kernel subcases.
* Ordinary native config: **31 top-level /49 named cases**.
* Original XDG behavior: **19 upstream tests** under race detection.
* Build input producer: **seven provenance tests**.
* All prior **99 observations**: resolver-function/double 25 and transport/edge 74, retaining their original gap labels.
* Complete offline native build, native vet, comment-overlap check and original-module verification.
* Four whole-built-binary private startup cases: two clean denials and two constructor counterexamples, not positive owner acceptance.

[Counts](test-counts.json), [fresh checks](checks.json) and [preservation checks](final-checks.json) contain exact command/output hashes. Sandbox listener/trace attempts could not exercise the private kernel facilities; reviewed Host reruns passed. [Sandbox record](sandbox-attempts.json) retains those attempts separately. No test/policy assertion was weakened.

The backend producer's prior 40 platform observations are retained by unchanged source; they are not represented as freshly executed this pass. The native commit used normal Git without bypass; optional native repository hook/Lefthook tooling remains absent. No full native lint/hook-suite claim is made.

Reviewer `/root/binding_producer_70dc` independently audited existing launch/guard, liveness FD, signing and reverse-authentication alternatives. Reviewer `/root/review_e880` separately audited literal argument selection, XDG/main graph, dynamic loading, kernel test and final startup fixture. The latter required exact owned-group timeout cleanup, which is implemented. [Review record](independent-review.json) pins final source hashes. Reviews are source/security reviews; reviewers did not independently run the primary's tests.

## Precise finite continuation

**Owner:** the Kandev launch/guard maintainer must qualify a maintained, consumer-verifiable original-server identity path and pre-exec environment contract for the unchanged original Review recipient. The GitLab CLI native-command/client maintainer then integrates that verified input before configuration and qualifies all invocation HTTP/finalizer paths. The exact missing input is a trusted expected issuer/birth/lifetime binding; current nonce/body/HMAC/UID facts cannot manufacture it.

The next source preparation must establish whether that input can reach the retained original recipient without actor replacement or a new trust grant. If it cannot, the precise architectural alternative requires separate Root disposition. That is a launch/issuer integration dependency, not renewed approval of the metadata objective, another owner probe, or permission to borrow another account.

No runnable owner command or installation recipe is qualified. [Future contract](future-contract.json) requires the complete issuer/bootstrap/pre-exec path, whole-mode review, current all-hotfix installation provenance, then a separately bound preserving installation. Only afterward can Root bind one original-owner LOCAL0HTTP operation. Missing/ambiguous/refresh-required presence stops; a later separate binding may admit the fixed HTTPS GET with original AuthSource, no redirects/retries/pagination and the declared 10s/16KiB/64KiB bounds.

No target task/account/config/credential/environment/process/descriptor/provider operation, recipient launch, state/queue mutation, installation, restart, SDK/PATH replacement or publication occurred. Installed hotfixes and the N384/N387 source work remain untouched. Historical installed CLI hashes are not refreshed claims. Account/source/provider permission remains UNKNOWN; no rollback is required.
