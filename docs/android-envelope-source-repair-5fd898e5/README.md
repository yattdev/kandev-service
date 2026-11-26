# F1-F4 source review repair

Request: `5fd898e5-5c85-4884-bdaa-cbe4f69c0d79`.
Base: `1a2acc27c9d98b3580334e751eed11a57c01d396`.
Native execution remains **UNADMITTED**. All changes are uninstalled deployment
source/test/docs. No material-intake directory, live state, worker implementation,
guard, profile or registry was touched. Existing VM worker source and accepted
N450 policy are unchanged. Both checkouts were inspected; this is deployment
integration work, with no upstream product change required.

## Findings and dispositions

| Finding | Disposition | Synthetic regression |
| --- | --- | --- |
| F1 HIGH | Confirmed and corrected. Inspect only the exact approved local image before reservation. Require its ID, Linux/amd64 and payload/semantic labels. Create always includes `--pull=never`, also closing the removal race after inspection. No implicit acquisition path is added. | `test_f1_absent_or_mismatched_local_image_has_no_reservation_or_create`, `test_f1_create_always_prohibits_pull_even_after_local_inspect`, `test_f1_image_disappearing_after_check_cannot_trigger_acquisition` |
| F2 HIGH | Confirmed conservative liveness gap, not an observed escape. A shared complete mount contract accounts for standard `/dev`, devpts, mqueue, proc and engine-managed `/etc` files. Data tmpfs caps total <8 GiB; `/dev` root directory is unwritable by UID 1000. Engine files are root-owned, bounded and effectively read-only. Extra rw mounts, file ACL/write access or enlarged `/dev` reject. Tightened FD limit bounds PTY handles. | Updated engine/mountinfo fixtures include normal writable `/dev` and rw file binds; `test_f2_engine_files_must_be_effectively_readonly_and_dev_explicitly_bounded` plus existing arbitrary mount/interface/socket cases. Fixtures remain synthetic, not engine observations. |
| F3 MEDIUM | Confirmed and corrected. The lock now fixes SDK revisions/build ID/API/tag/ABI and rootfs ABI semantics. Staging validates properties, package XML, system build properties, rootfs metadata and ELF class/machine/interpreter/GLIBC requirements; it never executes material. Image metadata is checked before reservation. Six absent material pins remain null. | `test_f3_semantic_metadata_and_binary_contract_accepts_only_selected_materials`, `test_f3_lock_semantics_and_package_metadata_cannot_silently_substitute`, revised deterministic archive fixture with synthetic ELF bytes and version metadata. |
| F4 MEDIUM | Confirmed and corrected. Removed `os.fork` and Python work in its child. Fixed `/usr/bin/python3 -I -B seal_exec.py` launch uses no shell or `preexec_fn`, three explicit pipe FDs, close-on-exec and a minimal environment. Root-owned helper/worker/adapter source hashes are checked. The original peer verifier stays in the parent; a fresh-process lifetime-pipe/deadline watchdog handles parent loss. Original pidfd/Popen custody, cancellation and conservative UNSETTLED recovery remain. | `test_f4_exec_passes_only_three_pipes_and_never_runs_preexec_python`, helper-hash rejection before spawn, lifetime/deadline watchdog tests, exact-pidfd cancellation, and retained source framing/caller-loss tests. No real exec/fork is used by tests. |

## Verification and replay

One changed-candidate run was performed:

```bash
timeout 30s python3 -I -B tests/test-android-envelope-n452.py
```

Result: **43 tests, exit 0**, outer elapsed 490894018 ns. Raw output and hashes
are retained in `attempt-01.stdout.txt`, `attempt-01.stderr.txt` and
`attempt-01.json`. No failed suite attempt was discarded; this was the sole
run. The old 33-test result does not approve this head, and the N450 preflight
was not rerun. AST parsing/source hash checks do not constitute another suite
execution or a runtime proof.

The revised `candidates/android-n452/replay.json` carries the complete regular-file
closure, byte sizes and full SHA-256 values, including the new three helper
modules and the unchanged worker/policy dependencies. Its own hash is returned
separately to avoid a self-reference. Recipient review must verify copied files
before running the revised command independently at the new commit.

## Explicit later prerequisites

Root's independent source review/replay is required again. No installed route,
permission grant, OCI digest or runtime attestation is supplied. Six material
pins remain absent, and an intake draft tied to 1a2 must be reconciled to the new
source and semantic lock without changing the selected SDK/API versions.

Only after separate build/activation authorization may an original-caller proof
qualify the actual local engine's pull prohibition, built-in file ownership and
mount capacities, private runc devpts instance/kernel accounting, FD-limit
compatibility, helper exec/parent-death behavior, native SDK boot, budgets and
exact teardown. Unsupported real mount layouts or missing isolation evidence
must stop before SDK/app initialization, not relax the contract. This source
result does not book, borrow, launch or inspect any runtime.
