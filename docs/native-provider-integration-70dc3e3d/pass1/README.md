# N385 escalation — initializer repair, issuer boundary retained

Request `70dc3e3d-d51a-47c0-a69c-a90723494dac`, escalation pass1. **BLOCKED for the complete route. SOURCE_COMPONENT_QUALIFIED for the pre-main initializer/build repair; NOT_INSTALLED; owner LOCAL/READ NOT_ADMITTED.** No target account, configuration, credential, task state or provider was accessed. Actual account/source presence remains **UNKNOWN**.

## Concrete implementation and supported build

Native source commit **`ea77cd04299bccb59e4abf603be478ea31e511b7`**, parent `abb89a86b506f0690fcebe8db30ff7e1e1d8f78d`, retains pinned public CLI base `9b430a11f95ec78d87f19be071d1c381d8803630` and all original transport/auth components. The exact nine-file reviewed manifest SHA256 is **`5050d34999b63de7932bf907cd1d822290803169a683fa6e31c35b9af46b12fd`**. `source-delta.patch` is an exact zero-context patch; offline review application requires `git apply --unidiff-zero`.

The source patch defers XDG initialization for the exact reserved first argument. Native main calls the original XDG Reload only after its issuer gate succeeds; the gate still always rejects. For that reserved invocation, Linux Reload initializes the unchanged native base-directory policy while skipping unused user-directory file loading. Ordinary arguments keep the original initialization path. Existing production XDG consumers use ConfigHome/ConfigDirs/SearchConfigFile, not UserDirs; no dependent cached global paths were found. No authentication wrapper, token transfer, new issuer grant or activation flag was introduced.

The dependency is an **explicit modified source**, not pristine module-sum-certified compiled code. Go1.27 rejected an attempted overlay inside GOMODCACHE. That failure is retained. The qualified mechanism uses standard `-modfile` with `-mod=readonly` and a fresh private source replacement; it does not bypass the cache restriction or change the shared cache, original go.mod or go.sum.

The committed `compat/exactread-xdg/prepare.py` verifies the whole original XDG tree against pinned **`h1:xRnxJXne7+oWDatRhR1JLnvuccuIeCoBu2rtuLqQB78=`** before copying. It rejects unexpected file types and filename ambiguity, captures bytes once, applies exactly two independently hash-pinned source changes, then verifies the complete compiled file map. Original native module-file hashes are checked too. The upstream MIT license is preserved. `compiled-dependency-inputs.json`, candidate.mod/candidate.sum, patch hashes and `build-info.json` identify the actual compiled dependency replacement. Original module verification separately certifies the unchanged public cache.

The previously verified official **Go1.27.4 linux/amd64** SDK remains isolated under `/tmp/kandev-70dc3e3d/sdk`; archive SHA256 was rechecked as `7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840`. No SDK, installed PATH or minimum Go requirement changed. All builds/tests ran offline against locked public inputs after the earlier authorized fetch.

Complete patched candidate: `/tmp/kandev-70dc3e3d/bin/glab-candidate-pass1`, **77,122,635 bytes**, SHA256 **`7a40ed9cdb147125a4653539188d063090bb6c05bf776d91e2d8e719d0497a41`**. A second complete offline build with a fresh compilation cache produced identical bytes. Exact flags and input paths are recorded in `checks.json`, `final-checks.json` and `build.json`. The local replacement path appears in build metadata; this is same-machine reproducibility with declared inputs, not an independent cross-machine/path claim or installed-release attestation.

Plain builds without the alternate module file retain the characterized dependency gap. The original parent build recipe and binary are historical evidence, not a recipe for this repaired artifact. No candidate binary or source replacement was installed.

## Actual private counterexamples and rejection qualification

The first pass traced a regular private `user-dirs.dirs` file. Its zero explicit glab-config opens did not establish that arbitrary XDG paths could not alias authentication data. The pinned dependency opens that pathname before main, follows symlinks and can block before main's watchdog starts. The initial README's ownership wording was also too broad: the native reader validates permission mode, type and size, without UID/GID comparison. No ownership rule was added to change native policy.

Hash-bound tests of the old isolated candidate `e61586bf…` now demonstrate:

- Both regular-file invocations read the private XDG file.
- Both authentication-alias invocations read **110 bytes of synthetic fixture data** through the XDG FD. The canary is not an actual credential; only metadata/hashes were exported.
- Both FIFO invocations remain blocked until the private external supervisor's12-second bound kills only its own newly created process group. Main's ten-second timer never controlled that pre-main operation.

For the new **`7a40ed9c…`** built candidate, all six corresponding LOCAL/READ cases return78 with empty stdout, the fixed denial, **zero fixture-config opens/reads and zero network syscalls**, without supervisor timeout. `old-binary-counterexamples.json` and `patched-binary-rejection.json` preserve scope and raw-trace hashes. Tracing records file operations and raw read/network metadata, not read payloads. No installed CLI, target process or owner operation was used.

This qualifies the identified initializer rejection boundary. It does not prove an authenticated positive whole invocation, actual owner permissions, or a universal exec-to-exit time bound outside application-controlled startup. The API deadline/watchdog and full positive operation must still be qualified with a genuine issuer channel before exposure.

## Source tests and distinct review

Fresh results:

- **51 top-level /190 named native race cases** pass with the actual native config/auth/transport dependencies and private TLS fixtures.
- **31 top-level /49 named ordinary native configuration cases** pass, covering config search, precedence, legacy/XDG locations, overrides, aliases, permissions and duplicate-config handling.
- **19 upstream XDG tests** pass under race detection against the patched private source while exercising ordinary initialization.
- **Seven build-provenance tests** pass, including extra/changed source outside the two patches, symlinks/FIFOs, pinned-input FIFO, patch/native-module mismatches and existing-output preservation.
- Five actual XDG dependency-helper cases prove ordinary initialization, exact-prefix deferral, later base-path Reload and exact prefix matching. This helper is not an authenticated native LOCAL/READ positive.
- All prior **20 top-level /99 named observations** pass again with their counterexample labels:25 original resolver-function/double observations and74 transport/edge observations. They are not99 whole-route approvals.
- Complete build, second fresh-cache build, vet, new native comment checks and original-module verification pass. The sandbox denied one existing private localhost TLS fixture; the reviewed Host rerun passed without a real provider request. The rejected overlay attempt and sandbox failure remain labeled separately.

The backend producer remains byte-identical at `b3a94e800d62bf3a4cda42873315b985010b16cf`; its prior40 platform observations are retained, not presented as a fresh run. Normal native git commit succeeded without bypass; optional Lefthook and native repository hooks are absent. No full-native lint/hook-suite claim is made. Existing unrelated baseline comment findings remain in the parent evidence.

Distinct reviewer `/root/review_e880` independently verified source semantics, exact hashes, the complete public module checksum and the supported build-input producer. Their provenance finding that checking only two originals was insufficient was fixed before qualification. Reviewer `/root/binding_producer_70dc` independently audited launch/guard and kernel/FD alternatives. These are source/hash reviews; they did not independently execute the primary's tests. `independent-review.json` binds the exact source and exclusions.

## Exact supported-authority limitation

Both Kandev checkouts and retained native/backend components were inspected. This is not a failure to use Support's reviewed Host read authority. Source-only audit found no existing supported native consumer issuer channel:

1. Reviewed startup runs the broker through `gosu kandev`; tasks share that UID. Kernel peer UID alone is not an original-broker selector. No fresh installed UID/process claim is made.
2. The task-known root HMAC and request nonce establish caller scope/freshness toward a genuine broker. They cannot authenticate that broker's response to the caller.
3. Backend SCM_RIGHTS, SO_PEERCRED/pidfd and birth checks authenticate the original client. Reverse server authentication requires an independently trusted expected issuer identity; the launcher supplies none to this native consumer.
4. Guard source permits nested user/mount namespaces and optional private PID/proc. A relative outside/ancestor namespace is not proof of the original issuer; PID/executable/namespace inspection tricks do not become a supported contract without an authentic baseline.
5. Existing inherited FD3 is one-way backend-to-agentctl parent-liveness monitoring. Provider launch passes no issuer ExtraFiles and strips controller credentials. The worker-control route authenticates launcher ancestry server-side; its lease UUID is not native server-origin proof. Borrowing it or Coordinator credentials would change authority.

**Missing component:** a maintained original-launch/server-origin authentication contract available to this native consumer before configuration and credential access, preserving the original Review identity/profile/account. The existing **Kandev launch/guard maintainer** owns that boundary, with native-command/client integration owned by the GitLab CLI maintainer. A new pinned key, trusted FD handoff, namespace anchor or actor replacement cannot be labeled an existing approval/reference. No such substitute was introduced.

`currentBinding` therefore remains `CALLER_ISSUER_UNQUALIFIED`; native main denies without broker IPC. The backend bridge also remains unregistered. The smallest next action is disposition of that concrete missing issuer contract and bootstrap, followed by independent whole-mode qualification. No renewed approval of the metadata objective or owner probe is requested.

## Preserving continuation

`future-contract.json` is conditional and contains **no unconditional owner command**. Source and rejection fixtures cannot admit LOCAL, READ or installation. After a genuine maintained issuer path, actual bootstrap and current hotfix/build provenance are qualified, Root must separately bind a concrete preserving installation. Only then may one original-owner LOCAL0HTTP qualification occur; UNKNOWN/missing/ambiguous/refresh stops. A later separate binding may admit the fixed GET with original AuthSource, no redirects/retries/pagination and the recorded10s/16KiB/64KiB bounds.

Account/source presence and provider permission remain UNKNOWN. The earlier unauthenticated404 establishes none of them. There was no target access, task contact, runtime/account/config/credential lookup, provider read, launch, installation, restart, resource mutation, authority change or publication. The N384/e880/1daf/0297/d6e9/capture/history/lifecycle/volume source and installed fixes remain untouched. Historical installed hashes are not refreshed claims. No live rollback is required.
