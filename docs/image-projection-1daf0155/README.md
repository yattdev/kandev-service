# Omitted image WorkingDir projection repair

Request `1daf0155-8595-436e-993e-41b00681e6b0`. This is a deployment-local per-request metadata repair. Owner acceptance and all build/runtime actions remain separately Root-bound. No owner command was executed by Support.

## Exact diagnosis

Both checkouts were inspected. Deployment main before the fix is `a7ff58d411c5f4df7346380e25dead0b56823440`; primary platform source is `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. This failure is in the deployment operations module, not a newly established upstream backend defect. No platform worktree or product source was opened or modified. Unrelated local changes are preserved.

The reviewed host diagnostic read exactly the supplied operation's protected claim/model/receipt/ledger, then three bounded native metadata projections. It did not invoke the owner wrapper, replay the UUID, run a build, inspect other images or read product files. Only identities, field names/types, hashes and failure classifications were exported; no environment, command or entrypoint values were exported.

The ledger remains `succeeded`; the receipt bytes hash to the supplied `486c089ca84cb695cdae307022ab7b48ba8409731d646f03546a77f1fb69f114`. The exact tag still resolves to engine ID `sha256:7ae1790030cb6be56dd0fd283ade2cd46654726c4d0fa14d29054388b8ee91b0`. The receipt's native ref is `default/default/ag5tslzf9b32etxixwqxfgidk`; its engine-ID role is `output-descriptor`, and its output is an OCI index. `config_digest` and `platform_manifest_digest` remain null in this receipt; no platform or config digest is inferred from the index or engine ID.

The installed fixed projection fails in native Docker with a missing-map-key error for `Config.WorkingDir`. A separate field-name/type projection confirms Config exists but has no WorkingDir key. The image is present at this diagnostic observation; this is not an imageabsence finding or a failed build. The broker discards the native formatter error and emits `IMAGE_METADATA_UNAVAILABLE: admitted local image is unavailable`, explaining the apparently conflicting results.

`diagnosis-before.json` records exact hashes and classifications. The diagnostic did not restore or rewrite a receipt. Original failed acceptance evidence and the native operation chronology remain intact.

## Minimal correction and provenance

Only `Operations.image_id_metadata` changes. The Go template uses `index .Config "WorkingDir"` for the optional field. A nil value is normalized to the empty **configured** WorkingDir string, preserving the existing public schema. This does not invent runtime cwd `/` or any application path. False, zero, arrays and objects are not coerced. All other projection fields, exact output identity checks, history pins, tag selection, type distinction, bounded formats and secret-field exclusions stay in place.

AST comparison proves every other module statement/function/class is identical to installed SHA256 `dc83829698f943fc50341432867c6b939f4ba7efeea44472bf332579b49f71af`. Candidate SHA256 is `25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf`. This retains d6e9 tag curation, 0297 native index/config-omission handling, 806 completion capture, history writers, immutable claims, volume preservation, lifecycle and selected-worker controls. No broker, guard, wrapper, client or binary replacement is part of this change.

`source.patch`, `superset-review.json` and `reviewed.json` pin the exact diff, base/candidate/dependencies and test sources. The existing installer's automatic approval review is the independent installation gate; no human or second-agent signoff is claimed.

## Qualification

The new fixture uses actual installed wrapper/client/broker parsing and the real native Docker formatter against a private fake Unix Engine API. It has no real engine socket, task data, credentials or network. The fake image's Config field categories match the observed omission; all values and identities are synthetic. A real formatter is necessary: previous canned projection tests could not expose a missing Go-template key.

The installed baseline reproduces the exact exit78 error. The candidate passes seven new native-formatter tests, including omitted/null/empty/string WorkingDir for tags and IDs, successful-history retention after runtime model replacement, changed tag/output and missing image denial, model-only/unknown/foreign/sibling denial, bad caller and forbidden formats, and protected fixture-byte preservation. Docker rejects malformed Config types during even the identity preflight; those cases correctly stop before projection. Direct malformed-projection validation is independently tested in the existing suite.

Existing candidate regressions pass: image28, capture24, history-reader3, lifecycle22, volume24 and task-access self-test. Capture uses actual native Compose/Buildx parsers with mocked engine execution. A broader source history characterization runs 26 tests with two installed-namespace cases skipped; those are not counted as installed acceptance. The direct host lifecycle invocation could not create a user namespace inside its sandbox; the same candidate lifecycle suite then passed all22 cases using the established private platform namespace harness. No test was weakened or skipped to pass the repair. An initial new malformed-type test expected the projection-phase error; its final assertion instead proves native identity-preflight denial before any projection, reflecting the observed native parser stage. Both intermediate receipts are retained.

These are private synthetic results, not a new real build or original-owner metadata acceptance. Installation and post-install readback are recorded separately below when completed.

## Reversible module installation contract

Only the reviewed root-owned `/usr/local/bin/kandev-agent-docker-operations.py` may be atomically replaced through:

```text
python3 scripts/install-task-image-inspect.py --review docs/image-projection-1daf0155/reviewed.json
```

The existing installer checks deployment main, exact source/test/dependency/base hashes, module syntax and custody, saves a private exact-byte rollback copy, atomically replaces only this module, and reads back the candidate hash. The broker's per-request loader requires no restart. A mismatched installed base/dependency stops before replacement. No claim, model, receipt, ledger or engine resource is modified by installation.

The scoped `rollback-module.py` restores only the exact saved dc838296 module if the current module still equals this candidate and unchanged dependency gates pass. It must never overwrite a later repair. It affects no resource or protected record. The backup path and installed/readback hashes belong in `installation.json`; no rollback is needed unless qualification fails.

## One future original-owner acceptance

Only after verified installed qualification may Root separately bind the unchanged original Polygon owner: task `eb68d953-2ec5-4aa9-8b12-e3004784c31d`, session `c34cbefe-12a4-44cf-8ea9-a138b52d436c`, profile `c06ad00e-0da1-429a-8174-54f97164a289`, workspace `25f53734-5aea-490e-b7ba-d5da6fe821dd`, physical cwd/root `/data/tasks/feature-8227-importa_gim9c2mm`.

```sh
COMPOSE_PROJECT_NAME=kd_8227_pair366 KANDEV_TASK_DOCKER_ACCESS=restricted docker image inspect kd_8227_pair366_db_base:mariadb1011-c381-pin
```

Exactly one call, no UUID/build replay or ID fallback. Require terminal0, empty stderr, bounded complete JSON list of one object with exactly `Id`, `RepoTags`, `RepoDigests`, `Os`, `Architecture`, `Created`, `Size`, `Config`. Require Config exactly `{"WorkingDir":""}`, Id literally `sha256:7ae1790030cb6be56dd0fd283ade2cd46654726c4d0fa14d29054388b8ee91b0`, RepoTags exactly the selected tag, Os linux and Architecture amd64; validate remaining primitive types. Reject Env/Entrypoint/Cmd and all extra keys. The engine ID is not relabeled as a platform/config digest. Any denial, mismatch, stderr, overflow or partial/malformed output stops without retry or new resource action. This does not authorize DB or runtime work.

## Installed status

**RESOLVED for the platform repair; original-owner acceptance remains unexecuted.** Source fix commit `737759e` is installed as SHA256 `25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf`, replacing `dc83829698f943fc50341432867c6b939f4ba7efeea44472bf332579b49f71af`. The existing installer's automatic approval gate and all exact source/test/dependency/base checks passed. No broader installed file was replaced.

All **108 installed private cases** passed: native formatter7, image28, capture24, history-reader3, lifecycle22, volume24. These are synthetic engine/parser/transport observations, not actual owner qualification. The original claim/model/ledger/receipt hashes are byte-identical. The receipt remains `486c089ca84cb695cdae307022ab7b48ba8409731d646f03546a77f1fb69f114`; its operation state and chronology were not rewritten. Post-install verification performed no real image query. The audit writer and all ownership/capture/history/lifecycle/volume/worker code outside this method are unchanged; Support did not update original audit records.

Broker/wrapper/client/guard hashes match their pre-install values. Kandev container identity, image, start time and restart count0 are unchanged. The exact private rollback backup is root-owned, mode-private, single-linked and hash-verified as the prior dc838296 module; see `rollback-backup-readback.json`. No rollback was performed or needed.

`result.json`, `source-commit.json`, `installation.json`, `protected-installed-after.json` and `future-owner-acceptance.json` record source/installed hashes and the one separately bindable remaining metadata phase. No owner build/inspect/config/run/test/message, registry/package contact, receipt restoration, resource cleanup or service restart occurred. Evidence is committed locally; no external publication was attempted.
