# Deployment-local qualification evidence

This directory records public synthetic qualification. It contains no private
product source, dependency cache, Kandev credentials or native task acceptance.

Delivered on 2026-11-11: installed **true**, activated **true**, public runtime
qualified **true**, native caller/product qualified **false**. The existing
consumer owner must perform the next native qualification; the copyable
[Coordinator handoff](coordinator-handoff.txt) contains that exact action.

| Verification | Result |
| --- | --- |
| Independent identity/custody/authorization suite | 69 tests, 0 failures/errors/skips; no live dispatch |
| Guest protocol and containment suite | 21 tests, 0 failures/errors/skips |
| Artifact custody suite | 15 tests, 0 failures/errors/skips; no live dispatch |
| Real final-image MySQL/Ryuk Java fixture | 2 tests, 0 failures/errors/skips; command/outer exit 0 |
| Two concurrent isolated Docker workers | Both exit 0; 10.614 seconds; exact cleanup |
| Synthetic revocation | 4.696 seconds; UNKNOWN, no replay, exact cleanup |
| Actual-resource restart recovery | UNKNOWN, no replay, exact cleanup |
| Exact immutable public provisioning | Exit 0; 25.520 seconds; exact cleanup |
| Mandatory final deployment suite | 135 assertions passed; exit 0 |

The final Kandev installation image is
`sha256:690ee4d0bfb2bc1ebe7bfa146e7200997b1a48dd172d1a85fd79fa23237f4792`.
The isolated runner image is
`sha256:9fd22b5b94371c2f7ea0346bf4ce51e4c1b5d8581b98e3e963d889190e5039ba`,
runner manifest SHA256
`efa4ad9fd7c11697083f6e1c64df8a90b33db249fa1377334c0509736238e102`.
Worker implementation SHA256 is
`aec4dfdead3303b4ce88a1d0e30d7a977ce240de506e99b2c6bbfa2e5b84638b`.
[Installed control](installed-control.json) records each exact installed hash,
root ownership, immutable mode, policy and preserved AppArmor/seccomp settings.
[Source hashes](source-hashes.json) and the manifests bind the remaining source.
[Deployment checks](deployment-checks.json) record the full-suite command and exit.

The implementation is deployment `main`; the upstream application checkout was
not modified. The operator is the user-authorized host Codex session
`01a1c739-a14c-7922-a1b7-9d92ee9b579f`. Independent advisory review was performed
by `/root/docker_isolation_review`, with appliance and custody work from
`/root/test_worker_appliance` and `/root/test_worker_egress`. These are local
review roles, not invented native Kandev task assignments or native plan IDs.
Native owner/reviewer/operator assignment and plan versions remain unverified.

Reproduce the builds and offline checks from deployment `main`:

```sh
scripts/build-test-worker-appliance /tmp/kandev-appliance-reviewed
scripts/build-test-worker-runner /tmp/kandev-appliance-reviewed /tmp/kandev-runner-reviewed
python3 -B tests/test_test_worker.py
python3 -B tests/test-test-worker-guest.py
python3 -B tests/test-test-worker-artifacts.py
python3 -B tests/qualify-test-worker-runtime.py /tmp/kandev-runner-reviewed
```

The first three test suites run without a guest or engine launch. Root and
artifact audit fixtures deny live dispatch; guest fixtures deny networking. The
last command is an explicit host-operator live test using synthetic principals,
public files and exact isolated worker resources. See the retained
[public MySQL/Ryuk fixture](../../tests/fixtures/test-worker-mysql/README.md)
for dependency preparation and the unchanged Java test command.

`runner-manifest.json` and `appliance-manifest.json` bind source, package locks,
kernel, initial filesystem and runtime artifacts. `runtime.json` records actual
concurrency, absent external guest networking, inaccessible host marker,
revocation and UNKNOWN/no-replay/exact-owner recovery. The source inventory
includes an untracked binary fixture. All worker resources must be confirmed
removed; a Docker inspect error alone does not prove their absence.

Earlier qualification attempts are not passes: two Java attempts stopped on
incomplete public Maven provider caches before test execution; a public
dependency-staging run executed two tests and failed as expected without an
available Docker runtime. Initial archive compatibility validation rejected
Skopeo's legacy layer links, then a generic acquisition failed once and passed
an unchanged retry; immutable tag+digest transport also failed until corrected.
The final helper preserves tag metadata while acquiring repository@digest.
These failures retained guards and performed exact resource cleanup. Final
acceptance must use the final source and final runner image below.

Live packaging checks also caught and corrected inherited group-writable COPY
modes, a missing broker socket import and a managed Python build lacking pidfds.
The final image installs all four trust anchors root-owned mode 0555 and pins
the broker/registrar to isolated system Python. The full suite checks actual
installed modes, interpreter and pidfd operation. A real anonymous Unix socket
transport regression covers kernel peer identity and malformed-request denial.
The first full suite passed 134/135 assertions; its stale canonical Git fixture
was replaced in selection by an eligible registered worktree with an exact
reverse backlink. All isolation assertions remain, unrelated worktrees were
untouched, and the complete rerun passed 135/135.

Installation, activation, public runtime qualification and private native caller
qualification are separate. A native owner must authenticate through a fresh
provider launch and run its exact dirty candidate, including untracked files.
No private INATrace worktree was inspected or exported by this host work order.
No Kandev authentication credential was minted, no generic relay installed and
no cross-workspace task lifecycle action performed.
