# Capacity-schema escalation audit

Request `e642c159-a4c1-4bd4-96d9-0ea1bef6b91c`, escalation pass 1. **BLOCKED only on the requested exact-clone denial requirement.** The resource projection is qualified offline. No owner observation or allocation is admitted by this result.

## What this audit adds

The previous phrase “sibling clone” needs a precise boundary. A true sibling task root outside the authenticated task root is denied. A separately registered checkout **inside** that root is admitted by the existing task-wide selector. Admission of that descendant is current behavior, not evidence that foreign task roots are accessible or that existing immutable clone claims are ignored.

Twelve characterization tests now pass through unchanged installed wrapper/client/broker/operations bytes and the native Docker formatter against a private fake Engine API. The three added cases independently establish:

1. A path outside the root that merely shares its spelling prefix is excluded, even with a private forged model record and matching tuple. Supplying that outside path as cwd is rejected before engine access.
2. Changing a private model's clone path while retaining its original immutable project claim denies the container without forwarding the requested format.
3. `COMPOSE_PROJECT_NAME` cannot grant an other-task container or repin the returned own project.

The separate strict-denial test remains **red**: a registered descendant checkout's exact container returns exit 0, nonempty metadata, instead of exit 78, empty stdout and the identical denial. It ran against the same installed hashes as the twelve passing characterization cases. This failure is preserved in `strict-result.json`; it is not counted as a passing security requirement. No production implementation was changed to make tests pass.

The fixture's own root equals its cwd, matching the supplied owner framing. The admitted second checkout is a child inside that root; it is not a different task root. No fixture uses an actual owner ID, credential, model, claim or daemon socket. Test models, claim-drift injection and fake-engine environment are private synthetic inputs only. The copied scripts use the actual installed wrapper/client framing, HMAC validation, model/claim reader and inspect parser. Only the engine command transport is replaced with a private fake API; the actual native CLI evaluates the literal Go template. No native filesystem guard reauthorization, live task/session validation or real engine acceptance is claimed.

## Source-bound reason and unchanged installed status

`scripts/kandev-agent-docker-operations.py`:

- `Operations.models()` delegates to `owned_models(self.root)`.
- `Operations.container()` uses every returned project's registered services, without filtering model directory to `self.cwd`.
- Typed `inspect --type container --format ... <id>` authorizes the container first, then forwards the exact format and canonical ID to the engine.

`scripts/kandev-agent-docker-broker:owned_models()` resolves each recorded cwd, requires it to be inside the authenticated root, and validates its immutable task/clone/project claim. These checks explain both the denied outside-root/mismatched-claim fixtures and admitted correctly registered descendant. Container formatting cannot narrow that eligibility. `COMPOSE_PROJECT_NAME` is not a non-Compose container authorization selector. Image receipt and curated-image metadata rules are separate; this result changes none of them.

Both checkouts were re-inspected read-only: deployment `main` at `1277e8200b79da5381ed15ee774005332bcb80f3`, primary source at `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. Source `apps/backend/internal/agent/runtime/lifecycle/env_preparer_docker.go` is a different execution-environment preparer, not this CLI admission path. No clean worktree or canonical-base change was needed. Unrelated dirty/untracked files remain untouched. `source-boundary.json` records exact inspected file hashes.

Installed public script hashes, independently emitted by each offline fixture run:

| Script | SHA256 |
| --- | --- |
| wrapper | `d05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41` |
| client | `fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133` |
| broker | `9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91` |
| operations | `dc83829698f943fc50341432867c6b939f4ba7efeea44472bf332579b49f71af` |

No installed script, source implementation, policy, model, claim, receipt, resource or service was changed. The d6e9/0297/native capture/history/lifecycle/volume superset remains installed unchanged. No deployment, restart or rollback occurred or was needed. The new files are local synthetic evidence only; no publication was attempted.

## Qualified literal projection

The single complete shell command is in [`literal-command.txt`](literal-command.txt). Its format is [`format.txt`](format.txt), **1047 bytes excluding the file's final LF**, SHA256 `ad55e4849f9d06a819a1d7267055f6832e94da41f1f9ec75f5f22bc6c365b320`. This is the same corrected format as the previous pass, not another formatter proposal. The ID placeholder must be replaced only under Root's separately bound owner contract.

It emits one JSON object with `Id`, `Image`, `ComposeProject`, `ComposeService`, the four specified state fields, five specified HostConfig fields, `Config.User`, network name/ID pairs, mount type/name/destination/RW, and `NetworkSettings.Ports`. No Env/Cmd/Entrypoint, arbitrary label values, mount host source, logs or image-inspect result is emitted. Synthetic canaries verify those omissions. Optional missing `PidsLimit` or mount `Name` is null; zero/null limits and empty collections stay literal. `Image` is the container's image identity, not registry provenance. Ports can contain HostIp/HostPort metadata. There is no added curation whitelist for all arbitrary container formats: qualification applies only to this literal.

The output shape and capacity limits do not prove current utilization, spare host capacity, consumer custody, volume exclusivity or permission to allocate another database. There were no actual owner reads; historical values were not reused as current observations.

## Precise remaining capability and maintainer action

The explicit request requires wrong/sibling/unknown denial **and** exact clone scope. The audit will not silently treat all task-root descendants as a passed clone-local requirement. If “sibling” means only other task roots, the installed route already enforces that narrower boundary; the stricter per-checkout property remains absent. This is a scope compatibility limitation, not a demonstrated regression in the installed task-wide design.

The existing **deployment Docker-broker policy maintainer** owns the smallest next action: separately disposition a read-only typed-container inspect selector restricted to the exact resolved registered clone/cwd. The selector must still require the immutable root/clone/project claim, known service and canonical full ID. It must fail closed on ambiguous/nested cwd mappings and return the same current denial for sibling, unknown and foreign resources. This should be inspect-specific, preserving current lifecycle, image, build receipt, history, capture and volume behavior. No new proposed flag is advertised as installed. A project environment value, output validator or model reference is not an admission fix.

Independent review must cover original-clone positive, registered in-root sibling negative, true outside-root negative, wrong immutable claim, unknown service/type, duplicate target, nested cwd ambiguity, model drift, read byte preservation, native format optional fields and all existing superset regressions. The request forbids production policy/implementation changes, so this audit delivers that bounded proposal without implementing or activating it. No extra Support host permission, credential or renewed approval of metadata reading is missing.

## Finite Root acceptance after scope qualification

[`future-acceptance.json`](future-acceptance.json) preserves exactly the four supplied historical IDs/projects and original task/session/root. Their current existence, service names, image identities or ownership were not queried. Root must first qualify the scope disposition and pin each expected service from an existing admitted owner contract. There is **no full-contract owner command authorized by this audit today**.

After qualification and a separate Root binding, use this single fixed command once for each exact ID, at most four calls total, from the unchanged owner context. Require terminal 0, empty stderr, one complete closed-shape JSON object, literal full-ID equality, expected project/service, and correct field types. Any denial, missing container, unexpected scope/identity, stderr, malformed or partial output stops the group without retries or fallback. Keep the four observations separate; they are not an atomic inventory. No allocation or test follows automatically. No owner acceptance, message, census or runtime operation was performed by Support.
