# N473: pidfd prerequisite and synthetic fixture exception-path repair

Request `f869a4f7-9e22-4fde-8e4a-b86c97c05059`; exact source base
`07736525dad72064704b08ef6e4ce8447b363cf3`. This successor repairs only the
new Android compatibility candidate's pidfd/fixture setup and own replay
supervision. Existing default-refusal before reservation, the broader trusted
collector/custody gaps, legacy Android/v1/VM worker, auth/guard/policy and all
runtime/material gates remain unchanged. **Native execution is UNADMITTED.**

## Defect disposition

The independent recipient failure is accepted as a source defect. Original
`DispositionTests.setUp` allocated a waiting authored Python child, then called
`Producer`, which accessed `os.pidfd_open` without checking it. Cleanup was
registered only after Producer and archive construction. Missing API therefore
raised AttributeError and bypassed test cleanup. The source did not justify
claiming descendant settlement from the direct parent's exit.

The recipient's reported100-test result was exit1,8errors,0failures,
996,144,958ns; stdout0 and stderr6,707 bytes. Its stdout SHA-256 is
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`;
stderr SHA-256 is
`695c4fca6d391c7639b5479b5312d40217a08ce15e2ff58c792efa7a0604fb1c`.
These are **user-supplied recipient evidence**, not a new observation or replay
performed by Support. Raw recipient artifacts remain in the original task's
custody. The reported admission/copy interval is November27,2026,
00:42:01–00:42:28UTC; no placeholder time is used as an actual observation.

The original unsupported `children_reaped_by_supervisor=true` claim remains
**WITHDRAWN**. Correction hash
`954b2ea2ff29d9ea9d4258dc140d724103f24e5a6b6a13e2170252d5fe626025`
and amended review hash
`38f5c935553c542123af77454bec6191704708055f17bb374d63ae69cfcb334d`
are retained in `recipient-failure-history.json`. Original N471 owner95/100PASS
receipts are unchanged historical runs, not recipientPASS. Original077 source
and replay identity remain available in Git history and its unchanged inert
identity sidecar; the successor's manifest names changed and unchanged files.

## Source changes

- `pipeline.require_pidfd_apis` explicitly requires callable `os.pidfd_open`,
  `signal.pidfd_send_signal`, `os.set_inheritable` and `select.poll`.
  `require_pidfd_capability` opens **its own** process pidfd, tests close-on-exec
  and signal0 permission, then closes it, before any fixture Popen. Missing
  API/ENOSYS/EPERM/initialization or probe-close uncertainty is a named failed
  prerequisite. There is no ctypes/raw syscall, alternate interpreter, guard
  modification, API exposure or numeric-PID custody substitution.
- `Producer` requires an owning cleanup registrar and registers its idempotent
  close callback before pidfd acquisition or inheritable changes. Partial
  initialization closes its FD; failure preserves the original exception and
  cleanup uncertainty. A child-specific open/set-inheritable failure remains a
  failed prerequisite after allocation, handled by the already registered
  **original own Popen** cleanup owner. That cleanup is not pidfd identity proof.
- `SealedArchive` initializes partial fields/registers cleanup before directory
  or archive acquisition. Initialization exceptions attempt both FD closes.
  `close` attempts every owned FD even if one close raises; failures report
  uncertainty. No blind numeric-FD retry after an OS close error is introduced,
  because descriptor reuse could make such retries unsafe.
- `tests/compat_fixture_support.py` keeps original Popen objects, unique handle
  labels, exact PID/PGID/argv facts and observed waits. New sessions are owned
  by the fixture, with only fixed authored waiter/CLI source choices. Each
  Popen is registered immediately, before fallible pidfd/archive work. Cleanup
  closes own stdin, waits the original Popen, then uses bounded TERM/KILL only
  through that own Popen if needed; it continues over all children, pipes and
  callbacks despite one error. It never searches for a PID or cleans another
  task. Journal errors cannot interrupt the remaining cleanup; they fail the
  final evidence result.
- Test cleanup is registered before spawn. The entire suite and each spawn
  check real prerequisites. Missing support produces
  `INCOMPLETE_PREREQUISITE`, exit78 and zero tests/fixture children, not a skip,
  AttributeError-after-spawn or100/109PASS. Real pidfd behavior tests are
  retained; fault injection only tests rejection paths inside a separately
  capable owner environment.
- `tests/run-android-compat-n473.py` is a fixed stdlib-suite supervisor, not a
  runtime/controller service. It checks prerequisites before even creating the
  suite Popen, records that original handle/PGID, retains an inherited private
  journal and observed suite wait, and captures bounded stdout/stderr. Active
  execution receives TERM by50s, escalates after3s, cuts off pipe waiting by55s,
  and reserves bounded cleanup before the60s ceiling. Every fallible step after
  Popen is protected by its original-handle cleanup. It performs no SDK/engine
  action and accepts no alternate executable/suite path.

Own-Popen fallback only settles an allocated authored child when pidfd setup
fails; it never supplies the missing pidfd custody/admission prerequisite.
Normal Producer cancellation still uses the original pidfd. Actual native
child handling, Root admission and the joint-plane collector remain deferred.

## Regression and settlement evidence

All100 prior test/scenario intentions remain, including real v2 JSON identity
and nodev/noexec tests, legacy53,32MiB boundaries, clocks/cancellation and
cleanup refusal. Nine new regressions exercise missing API before Popen,
ENOSYS/EPERM before Popen, child pidfd open failure, inheritable failure,
archive-open failure, validation failure after both archive FDs, a close error
not skipping another FD/child, callback failure not skipping remaining cleanup,
and idempotent partial/closed-state refusal. No requirement is silently skipped.

Two new bounded suite invocations, both109tests/exit0:

| Attempt | Actual outer elapsed ns | stdout/stderr bytes | Owned fixture settlement |
|---|---:|---:|---|
|01 |1,479,154,123 |200/209 |19created handle identities,19observed own-Popen waits; observed suite wait0 |
|02 |1,766,872,736 |200/209 |19created handle identities,19observed own-Popen waits; observed suite wait0 |

Attempt02 was justified by tightening the outer supervisor's late-timeout
cleanup budget and independent pipe closes. Attempt01 is preserved, not
replaced. No failed owner invocation was discarded; no third invocation was
made. Each has60s and combined256KiB stdout/stderr caps. The final raw stderr
SHA-256 is `88c3fe7de3a9ec65c3d8eebc85da419aa0d0c981ad604529877227807fe22fa5`;
stdout SHA-256 is `9088fff422bde601f38acef41b027ffb6698c8ddd4d787365962cc6c43ead482`.

`attempt-*.settlement.json` retains creation handle/PID/PGID, argv identity
hashes and observed wait return codes. Raw journals were hashed and retained
privately; committed records remove source/private path values from argv but
retain its hash and fixed source-kind identity. Parent exit alone is never
used as descendant proof. An intentionally injected cleanup-callback error is
visible as a negative test event; all real created children still have recorded
waits. This is settlement of **only these new owner fixtures**, not an execution
or kernel/custody/native compatibility attestation and not settlement of the
old recipient children.

The owner test interpreter was Python3.12.3/GCC13.3 with both pidfd APIs present.
The recipient reports Python3.12.3/Clang17/linux with `os.pidfd_open` absent.
The cause remains UNKNOWN. Static inspection of the available guard source did
not establish an intentional pidfd API policy. No guard/provider/environment
was modified or replaced. The required capability boundary belongs to the
original caller's active Python distribution/provider policy owners; Support
has not enabled it or inferred authorization to do so. Root's independent
successor replay remains prerequisite-blocked in that same reported context.

## Original recipient descendants: UNSETTLED

The optional existing-record branch stopped without a runtime/process lookup.
Tool-capability discovery found no callable exact original execution/child
record reader. No original session/execution-incarnation or retained child
handle was supplied that could safely bind a lookup. No general process list,
command-line attribution, host database/registry scan, foreign filesystem,
guessed PID, TERM, pkill or original replay was used.

Custodian: the **original caller's provider exec-tool execution/child-registration
supervisor**, keyed by its exact session/execution incarnation and retained
Popen/pidfd/wait records. The Kandev agentctl process manager owns outer agent
process-group waits; the source of those outer waits is not actual evidence
that these tool-created fixture descendants were reaped. It is not substituted
for the missing exact record. To settle the old children, that custodian must
supply positively bound retained child/exit/wait records. Only independently
proven still-live original handles with exclusive ownership could use the
request's single bounded cleanup exception. That evidence was unavailable, so
no cleanup was attempted and **UNSETTLED remains explicit**. The source repair
does not wait on or fabricate resolution of that branch.

## Recipient replay and identity transport

Verify every regular file, size and full SHA-256 in the successor replay
manifest, then retain a fresh private evidence directory and use:

```sh
python3 -I -B tests/run-android-compat-n473.py REPLAY_EVIDENCE_DIRECTORY 01 --reason 'Independent successor replay'
```

The supervisor uses the current interpreter only, permits at most its three
explicit attempt labels without overwrite, and never authorizes a retry on its
own. Independent Root remains responsible for the allowed attempt count/scope.
Its test-only journal FD/environment value conveys evidence, not an admission
or policy token. The direct test command is also safe with missing APIs: it
refuses before any fixture allocation and reports INCOMPLETE. Failure is not a
request to select a different interpreter, expose a filtered API or bypass a
policy. A failed/timed-out supervisor with missing wait records must report
UNSETTLED; no direct parent exit can erase that gap.

The post-commit `docs/android-compat-n473.identity.json` is a separately hashed
inert public Git commit/parent/tree/blob artifact. It includes old and new
changed blobs/needed trees so Root can verify the parent, exact changed scope
and byte identities without host Git. It is a post-commit sidecar, excluded
from the commit it describes to avoid a hash cycle; its hash is returned
separately. No recipient filesystem/socket/Git authority is expanded.

Scope checks verify the old69522source closure,65frozen intake members,
a283source evidence and both historical owner receipts unchanged. The old
recipient copied source/raw receipts remain in their owner's custody, untouched
by Support. All four material/proof gaps, original N450 rejection and default
MissingBoundary/public CLI refusal remain. No network, source/material cohort,
SDK, container, allocator/image generator, installation or native admission
operation occurred. Root independent review/replay follows this exact successor.
