# C380 container capacity projection qualification

Request `e642c159-a4c1-4bd4-96d9-0ea1bef6b91c`. **Format qualification passes; the full requested exact-clone admission contract is BLOCKED.** No owner operation, live engine query, policy/implementation change, installation or activation occurred. This is a deployment-local compatibility finding, not an upstream platform defect claim.

## Supported literal format

The exact existing argument order is:

```text
docker inspect --type container --format <ONE_LITERAL_FORMAT_ARGUMENT> <ROOT_BOUND_EXACT_FULL_ID>
```

Keep the original owner context/root and existing environment, with `KANDEV_TASK_DOCKER_ACCESS=restricted`. `argv-template.json` contains the complete literal format as one argument; `literal-command.txt` is its shell-quoted representation. `format.txt` contains the exact1047-byte format followed by one LF. The format payload, excluding that file LF, is SHA256 **ad55e4849f9d06a819a1d7267055f6832e94da41f1f9ec75f5f22bc6c365b320**. The ID placeholder is intentionally not executable or an authorization grant.

One successful command emits one JSON object with only:

- `Id`, container `Image` identity, `ComposeProject`, `ComposeService`;
- `State.Status`, `Running`, `ExitCode`, `OOMKilled`;
- `HostConfig.NanoCpus`, `Memory`, `PidsLimit`, `ReadonlyRootfs`, `NetworkMode`;
- `Config.User`;
- `Networks[]` containing only `Name` and `NetworkID`;
- `Mounts[]` containing only `Type`, `Name`, `Destination`, `RW`;
- `Ports`, from `NetworkSettings.Ports` (including null entries and any HostIp/HostPort metadata).

No Env/Cmd/Entrypoint, arbitrary labels, bind source, volume source path, logs or image-inspect result is returned. `Image` is the container's image identity, not an independently established registry digest or successful-build ownership receipt. Mount `Name` can be null when absent, particularly for binds. `PidsLimit` is null if absent/null. The format uses `index` for these optional map keys: the first real native formatter test correctly failed for direct `$mount.Name` on a bind without that field. That initial failure is retained; the published format is the corrected one. Zero and null remain literal observations, never invented resource headroom.

## Actual installed, offline qualification

The fixture reads only four public installed scripts. It copies their unchanged bytes into a private Bubblewrap namespace, clears inherited environment, unshares networking, and exposes neither production `/run` nor a real Docker socket nor task data. The actual installed wrapper/client frames requests to a private broker using a synthetic HMAC key and synthetic task paths. The actual installed operations/parser and model/claim helpers select resources from private synthetic models. The real installed `/usr/bin/docker` CLI evaluates this literal Go template against a private Unix HTTP fake Engine API. Its only API endpoints are synthetic container inspection and ping; no real engine or registry is contacted.

Fresh installed script SHA256 values:

| Script | SHA256 |
| --- | --- |
| wrapper `docker` | `d05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41` |
| client | `fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133` |
| broker | `9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91` |
| operations | `dc83829698f943fc50341432867c6b939f4ba7efeea44472bf332579b49f71af` |

The dc838296 d6e9/0297/native-capture/history/lifecycle/volume superset is unchanged. Source checkout `cfd6bdf65ae6f631d7701c105791a099c0325cc3` and deployment main `a08539631dbceed889c813bc27dbb25a0b839604` were inspected; unrelated dirty/untracked files were preserved. No new source worktree was created. This CLI policy/formatter path is implemented by the deployment scripts, distinct from the source backend's Docker execution preparer. `checkout-source-hashes.json` records checked-out script bytes independently of installed bytes; no unstaged wrapper change is assumed installed.

Nine installed offline characterization tests pass. They verify exact argv transport, native template execution/JSON escaping, running and terminal state, null/missing/zero limits, empty collections, named-volume/bind projection, omission of synthetic private canaries, protected model/claim byte preservation, type distinction, multiple-target rejection, and bad-auth/outside-root rejection before engine access. Foreign/unregistered/other-task and unknown IDs all return exit78, empty stdout and the identical existing container denial. No container/image listing, image lookup or lifecycle API is used. These are synthetic observations, not any of the four owner's containers or current capacity/custody proof.

## Exact limitation: task-wide versus clone-local models

Installed `Operations.container()` builds its owners from **all** `owned_models(task_root)` and does not filter by `directory == self.cwd`. Those models still require their immutable task/clone project claims to agree, but another registered clone under the same authenticated task root is included. The supplied COMPOSE_PROJECT_NAME does not restrict this non-Compose inspect selection.

The fixture matches the owner's root-equals-cwd framing, registers another project at a sibling/child clone under that same synthetic task root, and requests that exact container ID from the original cwd. It is admitted. The strict requested-denial run fails with `(0, false, false)` versus expected `(78, true, true)` for exit/empty stdout/equal denial. `requested-clone-contract-red.json` preserves that explicit failing requirement; the characterization test's passing assertion of current behavior is not presented as passing the stronger requirement.

Thus **resource limits are already exposed by a supported fixed format**, but exact-clone sibling denial cannot be certified for the existing task-wide route. A different task root or unregistered project is denied. No stronger session/workspace binding than the existing task-root HMAC is invented; keeping the exact original owner is part of Root's separately bound contract, not a new property established by this fixture.

## Smallest source-only compatibility disposition

The existing owner is the **deployment Docker-broker policy maintainer**. If current-clone denial is mandatory, review a read-only typed-container inspect selector that derives eligible models only from the exact resolved registered clone, still validating existing immutable task/project claims and service labels. This can be localized to read-only container inspect, leaving image/build/capture/history/volume/lifecycle and mutating container paths unchanged. The review must decide the precise registered-clone/cwd relationship; a raw path prefix, caller label, COMPOSE_PROJECT_NAME, or model reference alone must not create ownership. This document does not invent a new flag or command and does not implement that policy change.

Required independent review/tests: exact own clone positive; same-task registered sibling clone negative; other task/unregistered/unknown identical denial; nested cwd ambiguity fails closed; wrong service/type/duplicate target negative; model/claim drift; exact final ID/project/service projection validation; optional-field/native-template cases retained; all existing superset regressions unchanged. No independent semantic approval or preserving installation is claimed. This request authorizes proposal and fixtures only, so no policy candidate is installed or activated.

This limitation is not a need for more host permission or renewed approval of metadata reading. Additional host diagnostics cannot turn a task-wide selector into a clone-local one. The finite next action is the broker maintainer's disposition of this exact scope requirement before any newly scoped implementation/activation. There is no full-contract owner acceptance issued now.

## Separately bindable future owner acceptance

After that scope disposition/qualification, Root can bind one finite metadata-only acceptance for the unchanged QA task/session/root, using this one fixed template once per exact ID in `future-acceptance.json`. That artifact contains only the four user-supplied future inputs, not live discoveries or authority for Support to query them. Root must pin expected project and service from its independently admitted owner contract; unknown service names are not guessed here.

Before recording success, require terminal0/stderr0, one complete closed-shape JSON object, exact full Id, expected project/service and image-identity shape, correct scalar types, and no forbidden fields. A denial, malformed/partial JSON, unexpected identity or unknown scope stops with no retry, alias/ID fallback, re-registration or new allocation. These four reads are separate observations, not an atomic fleet snapshot. Configured limits are not utilization, host capacity, consumer custody, volume exclusivity or permission for another database. Existing populated databases, workers, mounts, logs and queue/session state remain untouched; no allocation automatically follows.

No real engine/owner operation was performed. Format-only success is retained separately from the failed stronger scope contract. All evidence is local; no external publication was attempted.
