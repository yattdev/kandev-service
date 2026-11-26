# Curated tag metadata compatibility repair

Request `d6e9d31f-ef0d-4276-a021-ee3b4488c89f`. This package fixes response curation only. Polygon's old historical-output restoration and its actual observed literal ID equality are preserved; neither establishes curated metadata acceptance or workload qualification.

## Exact diagnosis

Both deployment and platform source checkouts were inspected. Platform source remains `cfd6bdf65ae6f631d7701c105791a099c0325cc3`, with unrelated user edits preserved. This is deployment-local wrapper/broker policy, not an upstream product defect. No platform worktree, fetch or source edit is needed.

The installed restricted wrapper/client correctly transported `image inspect TAG`. The per-request module keeps image/container discrimination, but `Operations.handle` first calls the legacy `owned_build_image` resolver. If the tag is still in a saved model with `build`, it returns raw `image inspect TAG`. Only the fallback successful-history tag path and typed-ID path use `image_id_metadata`'s fixed projection. The prior published Polygon acceptance mistakenly described both paths as curated. This is a schema-path gap, not a new ownership failure or an engine mutation.

The exact saved 3847-byte response was read only after matching supplied SHA256 `a845131848a61e3efe094e721696bf85bfc7665e86ce7a2554d839ae98aa2978`. Only field names, hash and a boolean ID equality were exported. Its Config includes Env, Entrypoint and Cmd. Their values were never output or copied into this package. No new owner image query occurred. Protected claim/model/receipt hashes match the original migration; see `exact-protected-state-before.json`.

## Narrow preserving correction

Only three existing Operations methods change:

- Every admitted build tag (including the legacy untyped tag spelling) now selects that tag and uses the existing bounded ID projection. Tag requests do not scan or disclose other owned tags. The existing own-build resolver is retained; this does not create successful-output ownership from a model reference.
- When successful history already pins a tag's output, the current build model cannot erase that pin. A retargeted tag cannot pass by overriding the receipt with an unpinned model entry.
- The projection validates primitive field types and exact keys, rejects malformed identities, and rejects private formats before an engine read.

Default output is one JSON object inside a list, with exactly `Id`, `RepoTags`, `RepoDigests`, `Os`, `Architecture`, `Created`, `Size`, `Config`; Config contains only string `WorkingDir`. `RepoTags` is the same-clone selected admitted tag. No Env/Entrypoint/Cmd, labels, rootfs, descriptor, metadata or arbitrary template fields are returned. `{{json .}}` means this curated object. Existing bounded format strings remain supported before the operand.

`Id` is the literal engine `.Id`. It is never derived from, substituted for, or renamed as the output-index, platform, config or registry digest. For this Polygon acceptance the earlier actual engine ID equality is a limited observation; this repair does not reobserve it.

AST review proves every other module statement/function/class is identical to installed `64ec96fa6dc312dd3c4b41b2d3902303c75da7fa70fe2e5a572f451a534e594a`. This is a preserving superset of 1f075423 and the later Task3/0297 native-index config-omission and diagnostic fixes. Capture/history writers, lifecycle, volume and selected-worker controls are unchanged. Broker, wrapper, client, guard, native tools and credentials are not replaced.

## Qualification and activation boundary

`run-task-image-schema-fixture.py` uses actual installed wrapper/client/broker framing inside an empty-root, no-network namespace with synthetic authentication/models/receipts and a mocked engine. The baseline reproduces raw-tag schema failure using synthetic values and the actual captured field categories. The candidate passes 27 cases covering tags/IDs, all bounded formats, forbidden formats, malformed/private schema, changed output, scope/claim changes, sibling/foreign/model-only/unknown denial and unchanged protected fixture bytes. Three history cases and 24 capture cases also pass; capture uses actual installed Compose/Buildx parsers with mocked engine execution. These are not real owner acceptance or a real successful build.

The reviewed manifest pins the exact candidate, installed base, four unchanged transport dependencies and test sources. The existing atomic hash-gated `install-task-image-inspect.py --review docs/image-tag-schema-d6e9d31f/reviewed.json` replaces only the root-owned per-request module, without a restart. Its automatic approval review is the independent installation gate; no unrecorded human or second-agent approval is claimed. Post-install image/history/capture/lifecycle/volume regressions must pass, and protected hashes and container identity/restart count must remain unchanged.

`rollback-module.py` is a separately invoked reverse hash-gated operation. It restores only the exact backed-up 64ec96fa module if the current module still equals this candidate. It never modifies a receipt, claim, model, audit, operation ledger, task or engine resource. Do not run rollback over a different later repair.

## One separately bound remaining-phase acceptance

After verified installed qualification, Root may authorize exactly one metadata operation by the original Polygon owner: task `eb68d953-2ec5-4aa9-8b12-e3004784c31d`, session `c34cbefe-12a4-44cf-8ea9-a138b52d436c`, profile `c06ad00e-0da1-429a-8174-54f97164a289`, workspace `25f53734-5aea-490e-b7ba-d5da6fe821dd`, physical cwd/root `/data/tasks/feature-8227-importa_gim9c2mm`:

```sh
COMPOSE_PROJECT_NAME=kd_8227_pair366 KANDEV_TASK_DOCKER_ACCESS=restricted docker image inspect kd_8227_pair366_app_base:php84-366r10
```

Require terminal0, empty stderr, one bounded JSON list/object and the exact schema above; Config must contain only WorkingDir. Require Id literally `sha256:b341fecdb97d66942f1eb3501343760ffdb1e26e9c77a603eca31354fd3bd137`, RepoTags exactly the selected tag, Os linux and Architecture amd64. Do not substitute config `0029ce02…` or platform `60936885…`. Preserve the new once-only receipt separately from the consumed failed-schema attempt. If any condition fails, stop without retry, ID fallback, restoration, registration, retag or build. No runtime/test/provider/DB action follows automatically. Support does not execute this acceptance.

## Installed result

Source/deployment fix commit `46bab5f` is installed as SHA256 `dc83829698f943fc50341432867c6b939f4ba7efeea44472bf332579b49f71af`, replacing `64ec96fa6dc312dd3c4b41b2d3902303c75da7fa70fe2e5a572f451a534e594a`. The existing per-request installer passed automatic approval review and its exact dependency/base/candidate hash gates. All 100 installed private cases pass: image27, capture24, history3, lifecycle22, volume24. The engine is mocked; actual native Compose/Buildx parsers and wrapper/client framing are used where recorded. No owner acceptance was run.

Final protected claim, saved model and Polygon receipt hashes are byte-identical. Broker/wrapper/client/guard hashes, container identity, image, start time and restart count remain unchanged. The prior 64ec96fa module backup is hash-verified read-only at the exact path in `installation.json`. No rollback was performed or needed. Automatic review rejected a combined verification command containing the rollback script's preview invocation; that command did not run. All unaffected verification completed separately without invoking rollback. No blocked verification or permission request remains.
