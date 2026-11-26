# C375 native capture qualification and receipt-only recovery

Request `0297dc65-6bf3-4211-a716-d5c86e2979eb`, consumed operation `90810c00-78d7-4ee6-ab62-c6f9451f9c68`. Original task `559695d6-ba34-42d0-b6d0-598a5b46ee0e`, session `6b18155e-310e-42ea-81ff-7e82a2fe246d`, profile `c06ad00e-0da1-429a-8174-54f97164a289`, workspace `25f53734-5aea-490e-b7ba-d5da6fe821dd`. Root/clone `/data/tasks/8355-impl-menter-le_vmaz2aad`, project `kd_8355_connector346`, selected service `php-test`, output `kd_8355_connector346_php-test:dev375-b07-access` remain fixed.

## First failed acceptance and independently established native result

Owner exit78/empty stdout and generic `BUILD_CAPTURE_UNQUALIFIED` remain a failed acceptance. The protected ledger has `completed-unqualified`, SHA256 `44538940eafaa3ee48e35b26446c9d9123845fce2e14bbbb02f4f896b4bdf021`; no success receipt existed at diagnosis. This state is reachable only after native Bake return0 in installed 1f075423. Audit retains preflight followed by completed-unqualified. No UUID/tag/build was repeated.

Exact base/overlay/Dockerfile input hashes match the supplied evidence. Protected model bytes are SHA256 `7bb09ccdbd3c22ffc08edd0dd674caa2ae7d24d8eaec5ee7a15b557c4ea10fd0`; claim bytes are `40c4f7078f736061e6965e44b13d03146ca49c0e98de0160657962f8bb14b7e6`. Model canonical digest `4c55192ef03c0deef54c35adb68552654314e07a37e9d118bb2a13e433160952` and argv digest are recorded in the operation binding. No source content, database, private environment, credentials or unrelated task records were read/exported.

A bounded client-reference discovery found one record in the operation window. Its full DockerfilePath equals the broker-translated exact authorized recipe and is samefile-equivalent to that registered-root recipe; target is php-test. A task basename was not used as ownership proof. The pointer was then independently verified through native BuildKit history, exact Ref `hxc4zzarmdhg6wosxz7umhwvo` (`default/default`). Native created `2026-11-26T03:30:14.547357891Z`, completed `03:30:18.396302054Z`, terminal event1, no error/external error, exact canonical exporter tag.

The existing audited reader verifies only result-linked index/manifest SHA and size, never config/layer/provenance content:

| Distinct role | Proven digest |
| --- | --- |
| Native output index | `sha256:82fe4dbc1c65fb8bd275d5563e5f5679cc73a19d512789c508834d0506bc09db` |
| linux/amd64 platform manifest | `sha256:1a7c5abc8e2d27e907c11a35c00aae8dc5097418f774e07e96cc6f97d80e6616` |
| Config descriptor | `sha256:a7c158fc3cc189dc10d7cb46483a5b1cfbeb3abe418f22b77444ec0103ae1d0e` |

One incident-authorized exact output-tag engine read returned literal `.Id` equal to the native output index. No Env/Entrypoint/Cmd were read or exported. The native completion and actual engine readback are real evidence; fixtures are not their substitute.

## Parser defect and honest evidence limit

The first source-characterized rejecting predicate is installed `native_proof`'s unconditional `not digest(config)`. BuildKit's image writer adds the config.digest annotation on the single-manifest path, but not the index path used for inline attestations; its exporter emits containerimage.config.digest only when that annotation exists. Buildx serializes that map without inventing the absent field. Thus a valid attested index can lack that metadata field.

Primary contracts inspected: [BuildKit writer](https://github.com/moby/buildkit/blob/v0.34.0/exporter/containerimage/writer.go), [image exporter](https://github.com/moby/buildkit/blob/v0.34.0/exporter/containerimage/export.go), [Buildx metadata writer/decoder](https://github.com/docker/buildx/blob/v0.38.1/commands/build.go), [Bake completion writer](https://github.com/docker/buildx/blob/v0.38.1/commands/bake.go).

The old adapter deletes its temporary metadata and drops exception details on failure. **Original C375 metadata bytes and exact exception text were not retained and are not claimed recovered.** `native-schema-characterization.json` explicitly labels its input as a source-contract reconstruction using the proven native index, not a captured metadata file. The actual installed parser reproduces the typed-descriptor rejection; the candidate accepts that exact output shape without inventing a config digest. This diagnoses a real compatibility defect and a lost-diagnostic defect, rather than fabricating the destroyed file's contents or checksum.

## Narrow repair and preserving qualification

Only three methods inside `ComposeBuildCapture` change:

- An omitted config field is accepted only for a valid native index descriptor. Present-but-malformed fields and missing manifest config remain denied.
- Without a native config digest, only literal engine-ID equality to the native output is accepted. Null, failed, non-digest and foreign IDs fail closed; config/index/platform identities are never substituted.
- Future failures retain closed stage/predicate codes and native return0 where established. No native stdout, provenance, environment or private exception text is persisted. No replay behavior changes.

AST comparison proves every other top-level statement, function and class remains unchanged from deployed 1f075423. This preserves image/history, lifecycle, volume, selected-worker, caller and claim controls. Broker/wrapper/client/guard are not replaced. Native Compose and Buildx hashes stay pinned to the same reviewed versions. Both checkouts were inspected; this is deployment-local, with no platform/product code edit.

Private capture cases use real installed Compose/Buildx parsers and wrapper/client, with a mocked engine in an empty-root/no-network namespace. New negatives cover absent/malformed config, foreign/config/null IDs, no replay and diagnostic privacy. Migration tests use fake custody/scope/native records; installed checks remain distinct from real owner qualification. No actual build or runtime test was executed by Support.

`reviewed.json` pins the candidate, prior module, dependencies, tests, exact native proof, exact engine readback and fixed migration source. Installation uses the existing hash-gated per-request module route with no restart. The protected backup and reverse hash-gated `rollback-module.py` restore only prior 1f075423 if installed validation fails; rollback never edits a receipt, model, ledger or resource.

## Separate exact C375 recovery

Only after reviewed installation and green qualification, `restore-known-output.py` may atomically create one absent v1 receipt using proven native completion/output and exact engine readback. It pins original claim/model/failure-ledger hashes, native Ref/times, exporter, output chain, service/tag and operation. The receipt distinguishes config digest derived from the platform manifest from unavailable original metadata; it contains no invented native-metadata hash. Recovery timestamp and proof/engine/failure-ledger hashes provide separate chronology.

The original completed-unqualified operation ledger and audit remain unchanged. Reusing UUID90810c00 remains prohibited by no-replay policy even after recovery; restoration does not relabel the failed acceptance as success. Publication is fsynced, 0600, broker-owned, atomic create-if-absent; existing receipts are never overwritten. No old365 receipt, other task record, source/model bytes or engine resource is changed.

## One separately bindable original-owner acceptance

After installed/readback evidence confirms this recovery, Root may bind exactly one bounded typed-image metadata operation in the same original session/cwd/restricted environment:

```sh
KANDEV_TASK_DOCKER_ACCESS=restricted docker image inspect sha256:82fe4dbc1c65fb8bd275d5563e5f5679cc73a19d512789c508834d0506bc09db
```

This is curated typed-image metadata for the independently proven fresh output, not another build, raw global image admission or an ID fallback. Require exit0, curated Id equal to the literal above and own registered output tag. Preserve stdout/stderr/exit; on denial stop with no retry. This single acceptance does not authorize runtime config, app/test/DB execution, new source/vendor qualification or another UUID/tag. Future automatic capture is source/installed-fixture qualified here; no second real owner build has been run.
