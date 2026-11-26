# Inspect-only exact registered clone candidate

Request `e880c0c8-676e-443b-95e7-4c8e30d501ed`. **Source implementation and independent qualification are complete for the bounded membership contract below. NOT_INSTALLED; acceptance NOT_ADMITTED. The full literal pre-Engine-metadata requirement remains BLOCKED.** No original observation or installation was executed.

## Fresh base and preserving source change

Deployment main parent: `3b8193738935cc40011fb71ec2f0e10b87ba3de6`. Primary source checkout inspected read-only at `cfd6bdf65ae6f631d7701c105791a099c0325cc3`; its backend Docker preparer is not this deployment CLI authorization path. No platform worktree was created or unrelated source edited.

Fresh public installed-file reads verified operations SHA256 **25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf**, already including the completed Polygon 1daf WorkingDir repair. This supersedes the historical dc838296 base in the request. The source file matched that installed base before implementation. No polling of other Support incidents or owner state occurred.

Candidate SHA256: **a7257457f7056d7e5207088987b1a5c8b45b443029a73811f7abc8d4587bb887**. It adds one constant, one `CloneContainerMetadata` class and a distinct dispatch branch:

```text
docker kandev container-metadata <registered-project> <exact-full-container-ID>
```

Existing task-wide inspect and all mutating commands retain their previous semantics. Independent byte reconstruction and AST comparison verify preservation of the full base after removing only those additions. Image/typed-ID/tag curation, 1daf optional WorkingDir, 0297/806 capture, history, lifecycle, volume and selected-worker logic are unchanged. Broker/wrapper/client/guard are not modified. `source.patch`, `superset-proof.json` and `installed-base.json` record exact source/dependency hashes.

`source.patch` is a zero-context review diff (applying it to an appropriate source base requires `git apply --unidiff-zero`); it is not an activation script.

## Definition and admission contract

- **Task root:** the canonical root authenticated by the existing task-scoped broker transport. No new identity, token or guard-root semantics are introduced.
- **Registered clone for this operation:** the exact canonical saved Compose model `cwd`, backed by its immutable `(task_root,cwd,project)` claim. This is not a Git-root discovery procedure. One task root can contain several Git checkouts; no product/Git files are inspected or used as provenance.
- **Request cwd:** the physical cwd transported by the existing client and resolved/contained by the broker. It must equal that registered cwd exactly. No nearest ancestor, arbitrary prefix, environment-selected project or container working-directory label grants scope.
- A mere unregistered nested cwd is denied. A child registration with another registered ancestor is conservatively denied as ambiguous. A unique exact nested registration with no ancestor registration is permitted. A descendant registration does not expand its parent's eligible projects.
- The explicit project argument is only a selector. The canonical model slot, exact record schema/version/root/cwd/project and exclusive global claim must all agree. Eligible service names come from that protected model, not from labels or caller input.
- Only canonical full64 lowercase hex container IDs are accepted. Aliases, prefixes, image-style `sha256:` operands, flags, multiple/duplicate operands and malformed project names are denied.

The reader uses stable non-symlink, single-link, broker-owned regular records, with mode checks and content/inode/stat pins. Root/cwd directory identities and control-directory identity/ownership/mode are pinned during the operation. Up to128 model records, 2MiB aggregate private record bytes and16 services are supported. There is no record, directory, claim, receipt or resource creation/backfill. Snapshot checks detect observed drift; they are not a new atomic registry lease or a historical inode attestation.

## Exact Engine boundary and remaining gap

After scope admission, the candidate asks native Docker for **IDs only**, constrained by the exact full ID and each already-admitted project/service pair. It uses `ps --all --no-trunc --format {{.ID}}` with all three filters, a five-second timeout and256-byte broker output bound. Exactly one service must return exactly the supplied canonical ID. Unknown/foreign/wrong-service IDs return the same denial without any container `inspect`. A wrong project/clone, malformed operand or preexisting claim/model failure is denied before even that lookup.

Only then is one fixed native `inspect --type container --format <1047-byte-template> ID` issued, bounded to15seconds/65536 output bytes. Id/project/service and the entire closed scalar schema are verified, with record/identity rechecks before and after. All resource failures produce exit78, empty stdout and `kandev-agent-docker: CONTAINER_METADATA_DENIED`; native stderr/values are never reflected. A successful operation appends only its normal read-only audit entry; it cannot edit original audit records or ownership data. No global listing, alias lookup or arbitrary formatter is supported by this new route.

**This is not zero Engine interaction before denial.** The native ID-list authorization request uses `/containers/json`, whose response contains ordinary listing metadata inside the native CLI even though only IDs reach the broker. Immutable saved models/claims contain project/service/path scope, **not an authoritative per-container-ID catalogue**. The same protected records can describe a world where a supplied full ID is an eligible container and another where it is unknown; some additional provenance or Engine observation is necessary to distinguish them.

This candidate also preserves the existing namespace-membership trust model: an immutable admitted project/service plus actual Engine labels and exact ID establishes membership. It does not prove which process created a container, or distinguish a deliberately identically labelled external container. No stronger origin proof is fabricated. The new operation narrows existing authority; it does not claim to solve shared-daemon administrator/label forgery.

**Consequently the full literal requirement to reject unknown/wrong IDs before any Engine metadata cannot be certified.** Two safe, precise dispositions exist: Root can explicitly disposition this bounded identity-membership preflight contract, or separately scope trusted successful-creation-backed full-ID provenance tied to root/cwd/project/service. The latter requires maintained creation/admission provenance outside an inspect-only reader; it cannot be initialized from a model reference, a supplied ID, labels, a namespace or a guessed historical receipt. No such backfill or creation-path change is included here. This is a contract/provenance dependency, not renewed Human approval of metadata reading or a Support host-permission problem.

## Offline tests and independent review

`tests/run-clone-container-metadata-fixture.py` stages the exact source candidate only inside a private empty-root/network namespace. It uses actual installed wrapper/client/broker framing and native Docker formatting against a private fake Engine API, with synthetic HMAC/root/models/claims and IDs. No production socket, task data, actual registration, real image/container/network/volume or provider is present. Synthetic cleanup/fault injection affects only disposable fixtures.

**31 selector tests pass: all15 prior characterization cases unchanged, plus16 new strict cases.** The legacy registered sibling admission case stays as a legacy characterization; the distinct operation genuinely denies that sibling. New cases cover original/unique nested positive, ambiguous/unregistered nested denial, immutable claim and duplicate registry errors, symlink/hardlink/mode/UID/nonregular/control-directory custody, sampled model/claim/directory drift, wrong project/service/type, malformed/duplicate/multiple IDs, bounded exact membership, complete nested-schema/private-field mutations, overflow, optional null/zero/terminal state and private canaries. Denied foreign/unknown/wrong-service cases assert no inspect; they deliberately do not pretend their authorization lookup is absent. The first run exposed the native API1.45 bool-map filter encoding in the fake API; correcting the fixture to accept that real encoding did not relax the selector requirement. The earlier failure is retained.

**108 additional candidate regressions pass:** image28, optional WorkingDir7, capture24, history-reader3, lifecycle22, volume24. These are source/private observations, not installed or original-owner acceptance. Capture uses native parsers with mocked execution. The output format remains exactly1047 bytes excluding the file LF, SHA256 **ad55e4849f9d06a819a1d7267055f6832e94da41f1f9ec75f5f22bc6c365b320**.

An independently delegated Support reviewer examined the exact final candidate and test changes, performed source/byte preservation and format verification, and reported no blocking implementation issue **for the bounded membership contract**. They explicitly declined to qualify the stronger pre-Engine-metadata and creation-origin properties. `independent-review.json` preserves scope, exact candidate hash and conclusions; no independent live acceptance or secret/target access occurred.

## Complete future projection and inputs

`format.txt` contains the unchanged literal template. `projection-schema.json` states every field/scalar/null rule. Default output is one JSON object, at most65536 bytes including LF, with only:

```text
Id Image ComposeProject ComposeService
State: Status Running ExitCode OOMKilled
HostConfig: NanoCpus Memory PidsLimit ReadonlyRootfs NetworkMode
Config: User
Networks[]: Name NetworkID
Mounts[]: Type Name Destination RW
Ports: port -> null or [{HostIp,HostPort}]
```

Env/Cmd/Entrypoint, arbitrary labels, mount Source/host paths and logs are absent. Limits retain zero/null values; PidsLimit may be a signed integer or null. Mount Name may be null. Image is literal container image identity, not registry or successful-build proof. Network/mount/ports collection types and exact keys are checked. Values do not establish spare capacity, utilization, consumer custody, volume exclusivity or permission for another database allocation.

`future-owner-acceptance.json` contains only the four user-supplied future inputs and original task/session/profile/workspace/root, not live discoveries or authority to query them. It remains **NOT_ADMITTED**. It includes discrete complete argv per target; the generic literal command is `literal-command.txt`. No service name is guessed: a future admitted read derives it from unique protected-model/Engine membership and validates it again in the result.

After a complete contract disposition, separate source review/installation binding and fresh installed-base verification, Root may separately bind at most one observation per exact ID by that unchanged original owner. Require terminal0/stderr0, complete bounded closed-schema JSON, literal full ID and expected project, one eligible matched service, correct scalar types and no forbidden fields. Stop the group on any denial, absence, mismatch, partial output or uncertainty, without retries, fallback, model changes, new allocation or follow-on DB work. Four observations would not be an atomic inventory or consumer-custody proof. No command runs under this source-maintenance request.

## Installation and rollback proposal only

The existing broker already loads this operations module per request; no wrapper/client/broker/binary/restart change is needed to expose the new dispatch. **No installation or activation is authorized or performed here.** `installation-proposal.json` pins current base25fdd24, candidate, unchanged dependencies and test sources. It is intentionally not an activation-admitted `reviewed.json`.

Only after the unresolved contract is dispositioned and Root separately admits a concrete installation may a reviewed manifest be supplied to the existing hash-gated `scripts/install-task-image-inspect.py` loader. It must revalidate the fresh installed base, candidate and all dependencies; stale base or newer overlapping repairs stop before replacement. Its private exact-byte backup supports reverse hash-gated module restoration only while the installed candidate still matches. No blind copy, downgrade, live record mutation, binary replacement or service recreate is proposed. Root must keep acceptance stopped until that later verified phase.

Live operations remain base25fdd24; source candidatea7257457 is not installed. No actual Engine/owner query, task-state read, message, launch, credential/env/product read, registry/package request, receipt/model/claim/audit modification, resource allocation/cleanup or external publication occurred. The original four resources and frozen test evidence were not accessed.
