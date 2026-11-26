# Final capacity-schema escalation disposition

Request `e642c159-a4c1-4bd4-96d9-0ea1bef6b91c`, escalation pass 2. **BLOCKED on the exact-clone admission requirement; resource projection remains qualified offline.** This audit examines alternative existing routes rather than issuing an owner probe or changing policy.

## New qualification

Fifteen offline characterization tests pass through the unchanged installed wrapper/client/broker/operations and native Docker Go formatter against a private fake Engine API. The twelve prior cases remain. Three additional cases establish:

1. Explicit `docker container inspect --type container --format <literal> <id>` normalizes to the same `Operations.container()` selector. It projects both the original checkout and a correctly registered descendant checkout inside the authenticated root. Other-task, true outside-root, unregistered and unknown IDs receive the identical existing denial. This alternative spelling adds no clone restriction.
2. The existing clone-scoped `docker kandev oneoff inspect` rejects a full container ID before engine access; it accepts only a specific saved-project/service one-off name shape. It cannot inspect the four supplied full-ID inputs through that schema.
3. For a valid private synthetic one-off, that route emits only project, name, container ID, service and status. Resource fields are absent. Appending a format option is rejected before an additional engine call. It therefore cannot supply the required combined projection, even for eligible one-offs.

These tests use synthetic task roots, claims, credentials, IDs and metadata. No real engine socket, owner data or production model is mounted into the private namespace. Native CLI formatting runs against a private Unix HTTP fake API. This is installed-code characterization, not current owner resource/capacity/custody acceptance. The prior strict clone-denial test remains red for the unchanged selector; its exact receipt is retained at `../pass1/strict-result.json`. No passing characterization is counted as passing that stronger requirement.

## Read-only route audit

Both checkouts were inspected: deployment `main` at `d2ee29c784f9f02c5c5a92a1c04cfed7eeaf40f8`, primary source `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. Unrelated work was preserved; no worktree was created.

Deployment source makes the alternatives explicit:

- `Operations.handle()` normalizes the `container` prefix and ultimately uses `Operations.container()`. That method selects registered services from all `owned_models(task_root)`, not only `cwd`. Existing immutable model/claim checks and root containment still apply.
- `handle_oneoff()` derives the exact clone's project and loads its saved scoped model. It accepts precisely four argv items and returns a fixed five-field identity/status projection. It is not a general exact-ID metadata reader.
- Coordinator `source inspect` returns `container_summary()`, which lacks NanoCpus, Memory, PidsLimit, mount projection and network IDs. It uses Coordinator workspace eligibility, a different caller authority. It cannot supply this unchanged ordinary-owner contract; no call to it was made.
- The Compose command allowlist contains no Compose `inspect`. Compose config describes a model, not current container HostConfig; stats cannot be substituted for the requested literal configured limits and custody metadata. No such operational command was invoked or represented as qualified.
- Backend lifecycle Docker inspection in the source checkout is internal runtime management, not an additional ordinary-owner CLI metadata contract. No internal/hidden endpoint is advertised as a workaround.

`source-boundary.json` records inspected file hashes. The installed fixture emitted these hashes again:

| Installed script | SHA256 |
| --- | --- |
| wrapper | `d05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41` |
| client | `fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133` |
| broker | `9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91` |
| operations | `dc83829698f943fc50341432867c6b939f4ba7efeea44472bf332579b49f71af` |

The dc838296 tag-curation/0297/native-capture/history/lifecycle/volume superset is unchanged. No implementation, policy, script installation, restart, deployment or rollback occurred. Only scoped evidence files were added. No publication was attempted.

## Literal recipe and projection

[`literal-command.txt`](literal-command.txt) contains the one complete shell-quoted command. [`argv-template.json`](argv-template.json) contains the literal argv as discrete arguments. The format is [`format.txt`](format.txt): 1047 bytes excluding its final file LF; SHA256 **ad55e4849f9d06a819a1d7267055f6832e94da41f1f9ec75f5f22bc6c365b320**. It is unchanged from the qualified prior recipe.

The successful projection contains only `Id`, container `Image` identity, `ComposeProject`, `ComposeService`; `State.Status/Running/ExitCode/OOMKilled`; `HostConfig.NanoCpus/Memory/PidsLimit/ReadonlyRootfs/NetworkMode`; `Config.User`; network `Name/NetworkID`; mount `Type/Name/Destination/RW`; and `NetworkSettings.Ports`. The private canary values for Env/Cmd/Entrypoint, arbitrary labels, mount Source and host paths do not appear. Optional absent mount Name/PidsLimit becomes null; zero/null limits remain literal. Ports can contain HostIp/HostPort metadata. No separate image inspect or registry digest qualification is implied.

This one fixed template is qualified, not a universal container-format curation policy. It cannot make a task-wide preflight clone-specific. Configured limits are not current utilization, available host capacity, live consumer custody, volume exclusivity or a database allocation grant.

## Exact missing capability and smallest next action

The only unmet contract here is rejection of another correctly registered clone **inside the same authenticated task root**. True sibling roots and wrong immutable claims are denied. Existing authority deliberately admits task-root registrations; this is not evidence of a foreign-root escape or a proven regression. The audit does not waive the request's explicit clone condition.

The **deployment Docker-broker policy maintainer** must separately disposition a minimal inspect-only selector deriving eligible projects/services from the exact resolved registered clone/cwd and reusing immutable root/clone/project validation. The maintained contract must fail closed on nested/ambiguous cwd selection, unknown/sibling IDs, model drift and wrong service/type, retaining canonical full-ID checks and identical denial. A narrower output validator, COMPOSE_PROJECT_NAME or caller-supplied label cannot substitute for preflight admission. No new flag/command or installable patch is claimed here.

Independent review should retain the fifteen source-bound cases and change the explicit in-root-sibling requirement from the recorded red result to a genuine denial, while testing original-clone positives, sibling/foreign/unknown identical negatives, immutable-claim drift, nested cwd ambiguity, duplicate/type rejection, optional formatter fields and unchanged image/capture/history/volume/lifecycle regressions. The current request explicitly prohibits production implementation and installation; none was undertaken. This is the precise remaining maintenance scope, not a need for extra Support host access or renewed approval of the metadata objective.

## Root-owned finite acceptance

[`future-acceptance.json`](future-acceptance.json) retains the four user-supplied IDs/projects, original owner task/session/workspace/root and maximum one call per ID, four total. It remains `NOT_ADMITTED_EXACT_CLONE_SCOPE_UNQUALIFIED`. No target's current existence, metadata, service or registration was queried. Root must first qualify the missing selector and pin expected services from its existing owner contract.

After separate binding, each fixed-format observation must terminate 0 with empty stderr, one complete closed-shape JSON object, exact Id/project/service and correct scalar types. Stop on the first denial, unavailable target, unexpected identity, forbidden field or partial/malformed response. No retry/fallback, registration or allocation follows. The four reads are separate observations, not an atomic inventory. There is no qualified full-contract owner operation to issue now. All original resources and stopped acceptance branches remain untouched.
