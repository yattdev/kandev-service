# Scoped local image metadata repair

Support request `6b30baeb-458d-4382-a38b-693f0f82f2be`.

## Diagnosis and authorization

The installed wrapper routes explicitly restricted Docker through the existing
client and authenticated broker. The broker loads the operations module anew
for each ordinary request. The installed operations module stripped `image`
and `container` prefixes, tried `owned_build_image` using a tag/alias-only
resolver, and fell back to `container()` on failure. That explains the supplied
raw-ID denial's container predicate. It also allowed explicit container inspect
to take the image branch when given an owned build tag.

Both checkouts were inspected. This is deployment-owned Docker policy code;
no product source edit, new task identity or upstream-only classification is
needed. All unrelated dirty/untracked files remain untouched. The queued
task-lifecycle broker candidate is not installed by this change.
The inspected product checkout remains at
`cfd6bdf65ae6f631d7701c105791a099c0325cc3`; no new product worktree or
product-source change was required.

The repair retains the image/container discriminator. An explicit image
inspection can resolve a full engine image ID only through **existing registered
build tags in the exact caller clone**, with immutable model/claim ownership
checked before and after the read. Only those already-authorized local tags
are inspected to establish the ID; no global image list or unproven ID inspect
is performed. A saved service merely mentioning an image ID is not ownership.
Missing prior build registration still denies; this repair does not invent
provenance or retroactively admit an image based on the request's assertion.

This adds an immutable-ID spelling for the existing own-build read grant. It
does not grant registry/sibling image access, tag mutation or engine access.
There is no fallback from explicit image to container, or the converse.
New ID reads expose a fixed bounded metadata projection, not image environment,
entrypoint or command fields. Existing owned-build tag inspection is preserved.

## Caller recipe for a separately bound operation

Root owns acceptance in existing Work session
`6b18155e-310e-42ea-81ff-7e82a2fe246d`, task
`559695d6-ba34-42d0-b6d0-598a5b46ee0e`, workspace
`25f53734-5aea-490e-b7ba-d5da6fe821dd`. These are supplied request bindings,
not a live owner acceptance performed by Support.

```sh
test "$KANDEV_AGENT_DOCKER_ROOT" = /data/tasks/8355-impl-menter-le_vmaz2aad
cd "$KANDEV_AGENT_DOCKER_ROOT"
export COMPOSE_PROJECT_NAME=kd_8355_connector346
KANDEV_TASK_DOCKER_ACCESS=restricted docker image inspect \
  sha256:562fdbef5d746150e9adc7b05fa4331bae9c0e0e959de0bcf3cb49b412c0bb56
```

No caller/token/context/binary change is involved. The same form with
`--format '{{.Id}}'` **before** the ID is supported. Other permitted formats for
the ID route: `{{json .Id}}`, `{{json .RepoTags}}`, `{{json .RepoDigests}}`,
`{{.Config.WorkingDir}}`, `{{json .}}`. The last is the curated object only.

The default result is a single-element JSON list. `Id` is the exact engine
config ID. `RepoTags` contains only matching same-clone registered build tags;
`RepoDigests` remains actual registry metadata and may be empty/null. Never use
the engine ID as an invented registry digest or `name@digest` reference.
The result also contains OS, architecture, creation time, size and working dir.

Typed fixed diagnostics include `IMAGE_NOT_AUTHORIZED`,
`IMAGE_METADATA_UNAVAILABLE`, `IMAGE_METADATA_FORMAT`. A denial must stop the
operation. In particular, absent prior build registration requires a separate
reviewed provenance/admission decision; neither another alias nor a new model
reference is a substitute. Support has not inspected that private registration.

## Offline Compose build admission

Compose v5.7.1's real parser, broker model validation and selected-service
replay were qualified using private synthetic files. The actual help parser
also accepted `build --pull=false --no-cache app --help` without a build.
The compatible overlay shape is:

```yaml
services:
  SELECTED_SOURCE_SERVICE:
    build:
      context: /EXACT_TASK_ROOT/.kandev/approved-frozen-build-context
      network: none
      pull: false
      args:
        EXPECTED_ENGINE_IMAGE_ID: "EXACT_VERIFIED_LOCAL_ID"
        EXPECTED_LOCK_SHA256: "EXACT_FROZEN_LOCK_SHA256"
      dockerfile_inline: |
        FROM EXACT_VERIFIED_OWN_LOCAL_BUILD_TAG
        # Root binds the inert metadata/current-source recipe here.
```

Root must bind the service uniquely from the original model's expected image
ID, rather than assume its name is `app`. Use the existing 719-byte base model
and a private overlay; retain the exact root/project-directory and alias:

```sh
KANDEV_TASK_DOCKER_ACCESS=restricted docker compose \
  --project-directory "$KANDEV_AGENT_DOCKER_ROOT" \
  -f "$KANDEV_AGENT_DOCKER_ROOT/.kandev/docker-compose.task.yml" \
  -f "$KANDEV_AGENT_DOCKER_ROOT/.kandev/approved-offline.yml" \
  build --pull=false --no-cache SELECTED_SOURCE_SERVICE
```

This is a **qualified admission shape**, not a ready-to-run owner build or a
proof of offline engine resolution. Support executed no build or dependency
command. `network: none` confines RUN networking; `pull: false`/`--pull=false`
mean do not force pulling, not a universal resolver firewall. A missing local
base or an external Dockerfile frontend can still trigger resolution; do not
claim those flags alone prove zero registry traffic. Do not build until Root
has bound an available exact matching local base and its offline resolver
conditions. No registry digest, `FROM sha256:<config-ID>` resolver behavior,
alternate builder/context or legacy-builder switch is guessed here.

`dockerfile_inline`, literal build args, `network: none`, `pull: false` and a
task-local context survive rendering/sanitization. `additional_contexts`,
registry caches, SSH/secrets, entitlements and builder overrides stay denied.
The command selects only the source service, not its DB or dependencies; there
is no up/run/reserve/pull/push operation. This cannot change existing networks,
volumes or containers by itself. Do not reuse the production Dockerfile that
requires apt/Composer/Node downloads.

## Current-source/dependency acceptance stays separate

The historical collector image is an immutable dependency/toolchain candidate,
not current source. Image metadata does not prove vendor contents. Root's
future bound recipe must, before any application/test/provider call:

1. Verify the original model SHA256
   `de52b28b4de8f6eb7c8a314fed2fb6efbd752bf7308153270ea3c953f3f0ae33`,
   original frozen manifest SHA256
   `0314c9f3be642e78345d095472a9e8840fd5da6f3929f4d689a388dc9055381a`,
   1110 regular files, zero symlinks, and the per-file snapshot bindings. Do
   not COPY the whole task root or private environment files into a build.
2. Match the admitted `.Id` exactly and select its matching own local build tag;
   check that mapping immediately before and after the build. An ARG/label
   repeating the expected ID is not proof of what the builder resolved.
3. Require current `composer.lock` SHA256
   `c054e56486278858ade664db438315d6bdbe7f050640807bdddf33fcd85908fd`.
   Qualify inherited vendor metadata against that lock, including locked dev
   packages and actual required vendor files, with inert data-only checks.
   Missing/mismatched dev vendor stops; never install/update/download it.
4. Place the approved current snapshot in a clean image-local source directory,
   copy only qualified vendor assets, and regenerate/verify autoload against
   current composer.json/source using an already-qualified offline toolchain,
   with plugins/scripts disabled. Do not require application autoloaders just
   to inspect metadata: autoload.files can execute application code.

Support does not know the private snapshot manifest format, historical vendor
path or toolchain contents and has not fabricated a complete Dockerfile or
claimed those workload gates passed. The separate Root contract must bind
them; source/mock work remains with its existing owner. No owner operation is
authorized merely by this document.

## Verification and installation

`tests/test-task-image-inspect.py`: 18 synthetic cases, private immutable claims
and same/sibling/other task fixtures, exact ID vs registry digest, type-confusion
negatives, projection/privacy checks, malformed metadata and claim-change
denials, preservation, HMAC/root/cwd boundary. Its `--installed` mode also uses
the actual installed wrapper/client Unix framing against a private synthetic
broker; every engine command is intercepted. It never contacts the live broker
or reads a task image/model/key.

`tests/test-offline-compose-admission.py --installed`: real installed Compose
parser plus real broker authorization/validation/replay with a private key and
model store. Only synthetic parsing omits the real outer guard, because there
is no live task identity; the engine/build boundary is mocked. Its receipt
explicitly reports zero builds/pulls/engine/live-task operations.

Existing automatic task access, full broker policy (including subordinate
16-test and 11-test suites), and 24 volume-preservation tests pass. No Dockerfile,
compose deployment, entrypoint or shell installer changed, so no deployment
build/recreate/full live suite is required or performed.

The operations module loads per request. The hash-gated installer replaces
only that root-owned file atomically, preserving every pre-existing handler
and a private exact backup; there is no server restart, binary replacement or
image deployment. See `reviewed.json`, `installation.json` and installed test
receipts for actual status. Candidate and installed hashes are recorded rather
than inferred from successful Codex execution. Root still owns task acceptance.

The repair was installed from deployment commit
`46867816144ee689b310b710cdfddb4ee36e88e9`. The installed operations SHA256 is
`b0e635bd1b3eb8091845d814cfae159f77764ba5b68d68c8401057e1d41a76bc`,
replacing exactly
`e5c86b82f43135d9f661018d221ab16a5430e9bedf5b34de094f3b6322860a33`.
All 18 installed synthetic cases pass, including actual wrapper/client
framing. The unchanged live broker remains
`9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91`;
its per-request module dispatch will read the installed repair. No affected
owner request was sent to the production broker. Container/image/start identity
is unchanged and restart count remains zero. No image build or binary overlay
replacement was performed.
