# Exact UTF-8 description transport

Request `39f7b2cd-6b93-4830-900e-e924c7f649c8`, incident
`CHARTER-DESCRIPTION-TERMINAL-LF-20261112`.

Status: **source fix prepared; not installed, activated or caller accepted**.
The Coordinator's real description and PROMPT.md were not read or updated.
The reported 77800/77799-byte mismatch remains owner evidence.

## Source correction

The existing caller-bound broker read the source using
`read_text(encoding="utf-8").strip()`. This strips leading/trailing whitespace,
including terminal LFs. Text-mode reading can also normalize CRLF/CR.
It now uses `read_bytes().decode("utf-8")`, preserving the original valid UTF-8
sequence through the existing JSON encoder and decoded description string.
There is no trimming, newline normalization or Unicode normalization.

All other broker code is unchanged. In particular the caller/workspace/task
selection, own-root path resolution, regular/non-symlink checks, existing byte
limit, private token lifetime, fixed task API target, audit and exact API-response
comparison remain in place. Source bytes are not included in audit or receipt.
No alternate endpoint, credential, direct SQL write or metadata proxy was added.

The new synthetic regression suite covers no final LF, one final LF, multiple
final LFs, leading/trailing whitespace, UTF-8 BOM/Unicode, CRLF/CR and exactly
77800 bytes. Each successful case passes through the real broker JSON transport
with a mocked backend, checks content/length/hash and unchanged source bytes,
and verifies an already-exact value causes no PATCH. Invalid UTF-8, an oversized
file, a directory and an outside-root file reject before token acquisition.
A deliberately normalizing mock backend must fail exact-persistence verification
and must not produce an audit success. Tokens and platform effects are mocked.

Run the regressions without a live description operation:

```sh
python3 -B tests/test-description-update.py
python3 -B tests/test-agent-docker-broker.py
```

The existing broker suite invokes the new suite after its existing project
artifact tests, so the established broker test entry point retains these cases.
Its anonymous AF_UNIX transport fixture needs ordinary host socket permission;
the restricted Support sandbox denied sendall, and the same unmodified suite
passed through reviewed host execution. No check was weakened or skipped.
These are synthetic transport checks, not live backend or Root acceptance.

## Remaining end-to-end issue and installation gate

Both inspected backend source revisions (`cfd6bdf65ae6f631d7701c105791a099c0325cc3`
and retained canonical-remote reference
`ffb2197a2f19ce559249a6f1dc11ef40b7c7a1d9`) contain a second normalization:
`httpUpdateTask` applies `strings.TrimSpace(*body.Description)` before calling
the task service. That is outside this broker-only source correction. It is a
source-based end-to-end blocker/risk, not a claim that a live write was attempted
or that the installed backend was matched to either source revision.

If the installed backend retains that behavior, the corrected broker will send
the original bytes and return an exact-persistence error instead of reporting
success for a shortened description. The API may already have persisted its
normalized value before returning it. Do not treat this guard as an atomic
rollback, silently retry, switch to a hidden API or perform a direct DB update.

The existing deployment maintenance owner is the operator of deployment `main`
and `/usr/local/bin/kandev-agent-docker-broker`, launched/supervised by
`docker-entrypoint-local.sh` in the Kandev container. No separate named operator
assignment or new maintenance thread is invented. The canonical task HTTP API
maintainer must additionally resolve/qualify the description-trimming behavior;
its assigned person/task is UNKNOWN in this request. A global API normalization
change is not silently included in this transport-only patch.

The installed broker observation was root-owned mode0555,139481 bytes,SHA256
`27b2cf41d0843a97cc50d7bbb34b234b7f4b1b603c6c9cd5a7c5f5983a5a8a20`;
static inspection confirmed the old stripping reader. Image observed:
`sha256:9a7b489e428439e090157cb96e482f8e21426ac6f75ae27402dee19fd3b3c8d4`.
No new image was built, installed or activated. Replacing a script file does not
establish that the already-running Python broker loaded it. No broker/service
restart, container recreate or metadata mutation was authorized or performed.

The operator must review the exact source patch and regression evidence, qualify
the backend path, and obtain ordinary authorization for installation/loading.
Any live Kandev image build/recreate must use `scripts/kandev-safe-deploy`, with
`--build` for a rebuilt image, preserve all concurrent fixes, and pass the required
health/security/test gates. Source tests alone cannot establish installation or
caller acceptance. There is no newly granted authentication capability.

## Reserved caller acceptance

Only after the existing operator confirms an installed byte-preserving broker
and backend path, Root uses the unchanged command from its own authenticated
Coordinator task root:

```sh
docker kandev workspace description-update PROMPT.md
```

Root independently reads the full live description through its supported task
read, encodes it as UTF-8 without strip/rstrip/newline normalization, and compares
complete bytes, length, SHA256 and terminal-newline count against its unchanged
file. Require exit0 and the receipt's exact source length/hash. The request's
expected source is77800 bytes/SHA256
`ad9372b4dc96852443027ddcddda1b351321c6ecab4c8f22624c6876bb81ce6e`;
Support did not read that real file or execute this acceptance command.
Failure or mismatch remains unaccepted; no automatic retry or metadata proxy.
