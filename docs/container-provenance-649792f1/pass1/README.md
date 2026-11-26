# N387 escalation: creation evidence and historical coverage

Request `649792f1-24f9-44f7-abaf-0106d9da6f3a`, escalation pass 1, remains **BLOCKED for the requested general route and original four-resource coverage**. The source primitive tests are complete and independently reviewed. **No protected writer or general reader is SOURCE_QUALIFIED; NOT_INSTALLED; owner acceptance NOT_ADMITTED.** This preserves the initial result as history rather than relabelling its red oracle.

The escalation audited whether a feasible source producer could close the gap. It can establish facts about **future operations actually routed through it**. It cannot supply the missing historical facts for unchanged existing containers. No existing supported writer covering ordinary Compose containers was found in either checkout. Availability of independently authoritative historical evidence outside the inspected public source remains **UNKNOWN**.

## Fresh base and unchanged superset

Deployment work remains on `main`, parent `178302ab5650471adbb3f04917964139d3d6e11b`. The platform checkout remains at `cfd6bdf65ae6f631d7701c105791a099c0325cc3`; the canonical source remote and retained upstream provenance are recorded in the parent evidence. No new worktree, remote fetch or upstream-only classification was needed. Unrelated files and N384/N385 work were preserved.

Four bounded read-only archive requests refreshed only the Kandev service's fixed public core code files. No container exec, daemon inventory, task/owner data or resource inspection occurred. [Fresh pins](installed-public-core.json):

| Component | SHA256 |
|---|---|
| Installed wrapper | `d05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41` |
| Installed client | `fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133` |
| Installed broker | `9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91` |
| Installed operations | `25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf` |

Native Docker/Compose/buildx in the private fixtures use the exact retained public binary pins from the initial archive; they are not represented as fresh installed-binary observations this pass. The runner verifies those bytes before use. Current source operations remains `fbe379ae1c5174aeb619f010058ab5c855a98ea24a1ef11bbc290d066bbfc1e8`. Removing its prior added metadata code still reconstructs every byte of the fresh installed `25fdd24…` base.

Current source broker `3e82839ed1c95b4b25ebc8e9bd6744d253b5f4292124c03807117ce2a2d8c4a8` includes a separate uninstalled N385 bridge. The fixtures use the fresh **installed** `9514b692…` broker. Neither broker nor bridge was changed or installed here. [Superset proof](superset.json) preserves 1daf, 0297/806, dc838, native history, lifecycle, volume, selected-worker and legacy task-root behavior.

## What the additional source implementation proves

[Updated fixture](../../../tests/test-container-provenance.py) adds five characterization cases to the original nine-case suite. The exact [test delta](source-delta.patch) uses zero-context review format; apply it with `git apply --unidiff-zero`. The unchanged [runner](../../../tests/run-container-provenance-fixture.py) stages public code in an empty user/network namespace with synthetic registrations and a private fake Engine. No real daemon socket, owner tree or credential is exposed.

**Fourteen cases now run: 13 characterization passes and one explicit required-origin RED.** `expectedFailure` checks that the unsafe label-only demonstrator still fails the required denial oracle; harness exit 0 is not general-route qualification. [Case output](counterexamples.stderr) and [summary](counterexamples.stdout) retain this distinction.

New evidence:

1. **Two actual native create bodies are identical across different registered host cwds.** The installed wrapper/native client runs the same explicit argv and caller-selected labels from the clone and sibling. Two distinct synthetic IDs are returned, and the fixture records the subprocess cwds independently. Parsed native POST bodies are equal. This establishes that those bodies do not authenticate host cwd; it does not claim real-daemon acceptance or that every cross-cwd invocation is unauthorized.
2. **Native Docker advertises `--cidfile`; the actual Compose parser rejects it on create/up/run.** The fixture checks both help and explicit `--cidfile … --help` parser rejection, with no cidfile or added Engine calls. Docker's two help calls additionally issue two private `HEAD /_ping` requests, which are counted. No existing general Compose completion hook is qualified by these checks.
3. **The existing restricted `Operations.run` rejects caller `--cidfile` before Engine access.** There is no current exposed protected-ID writer through that option.
4. **The native cidfile captures the full ID returned by the synthetic create response, but the task can subsequently rewrite its file.** This is an existing native primitive, not protected historical provenance. No reader may accept a task-supplied cidfile path as proof.
5. **Creation success and later start failure are distinct.** The native client receives Create201/full-ID, subscribes to the exact wait endpoint, then receives Start500. The cidfile preserves the creation ID despite nonzero CLI exit. The fixed wait125 response is explicitly synthetic. The test requires the start error, one wait, preserved ID, no unknown callbacks and an exact traffic allowlist. It proves neither a started workload nor durable protected receipt creation.

The prior four-state/limit case remains projection-only. It uses synthetic state shapes and is **not** four distinct original-resource identity/provenance coverage. No nominal four-ID general-route acceptance can be claimed while the provenance gate is unqualified.

## Assignment is not a caller-cwd measurement

The broker authenticates the task root using its HMAC and validates a supplied canonical cwd within that root (`handle_request`). Immutable project claims bind root/cwd/project; protected saved models provide the admitted current service definitions. Those facts can support an **authorized broker assignment** when the broker actually executes a sanitized creation under that scope. They do not independently measure the original invoker's kernel cwd.

A future producer must describe its evidence accurately: authenticated scope/assignment, immutable claim/model revision, and the actual native create response. It must not label a client body, task-known token, current labels or requested path as an observed native creator identity. The new body-equivalence case does not replace the required authorization mechanism; it shows why the native body alone cannot supply the missing history.

The fixed Engine lookup remains a consistency observation. A full-ID match plus labels cannot manufacture either a past protected assignment event or a past creation record. A newer model cannot retroactively establish which revision created an existing container.

## Concrete producer feasibility and remaining dependency

The existing worker `Runner.create` is a genuine pattern: it executes native container create, validates the returned full ID, and persists it in the owned job before subsequent use. Its worker records are a different resource class and cannot be transferred to ordinary DB/service containers.

A broker-private forced native cidfile or direct create-response recorder is **source-feasible for new routed operations**. `Operations.run` would cover its generated run-project alias. General Compose create/up/run instead require native creation-completion instrumentation for multiple services, dependency creation, recreation, parallel responses and adopted existing containers. The current main broker Compose replay sits outside the per-request operations loader and retains stdout/stderr only; its build receipt hook concerns images. A distinctly bound per-request creation-capture operation could be developed, but would be new maintained producer functionality rather than an existing reader hook.

Source contract requirements are in [producer-contract.json](producer-contract.json). Important negative oracles include:

* A post-hoc `ps`, native label match, ordinary cidfile, supplied ID or adopted existing container must never mint creation provenance.
* A successful create can precede failed start/workload/CLI completion; origin facts and operation outcomes need distinct states.
* Engine create and receipt persistence are not one atomic transaction. Unknown persistence/crash completion must stay unknown, with no automatic create replay, lookup backfill or UUID reuse.
* Model/claim/current-scope pins, actual native response, service mapping and immutable audit/CAS journal must be bound before a reader can use the record.

Those are **requirements for an unimplemented producer**, not tests of an existing qualified writer. No generic receipt callback or manually authored successful fixture record is offered as a production producer.

The precise missing input for this objective is independently authoritative creation/assignment lineage for the **four existing IDs**. A new writer cannot obtain that lineage by observing the unchanged objects now. No source patch can reconstruct unrecorded history from identical current inputs. This request prohibits creation replay, reassignment/backfill, owner/files/state queries and live probes; none was attempted. The limitation is evidence and integration, not Support's Host permission or missing renewed metadata-objective approval.

The smallest preserving continuation is to identify an existing protected contemporaneous native operation record for each ID, if one exists, and qualify its binding to the admitted original scope. The creation/identity maintainer then qualifies a reader against those genuine facts. If no such evidence exists, a prospective producer alone does not solve this all-four historical objective; a changed preserving contract requires separate disposition. This phase supplies no assignment grant or receipt backfill.

## Verification, traffic and review

All **135 preserved cases pass freshly, zero skips**: legacy15, recorded-subset12, image28, optional WorkingDir7, capture24, history3, lifecycle22, volume24. [Receipts](tests.json) distinguish these from 13 new/retained characterization passes and the required RED. The initial help-ping assumption and unhandled-wait fixture discovery are retained in [fixture-discoveries.json](fixture-discoveries.json); neither was silently counted as a pass.

[Engine accounting](engine-accounting.json) separates metadata attempts, native parser probes and creation primitive fixtures. The private label-only demonstrator uses at most one exact filtered list GET and one typed inspect GET; unmatched IDs have zero typed inspect/output. Native command handshakes are additional HEAD requests. CLI ID-only stdout does not make the list API response a wire-level ID-only projection. Separate fake create/wait/start requests exercise native serialization only. Live operational Engine/resource calls remain **zero**; four fixed public-code archive reads are separately recorded diagnostics.

Two distinct Support reviewers audited creation paths and provenance semantics. `/root/binding_producer_70dc` confirmed future producer feasibility and the historical gap. `/root/review_e880` reviewed the exact final test hash `7101a613ac768ac4a99ff841fde361afe8c97b9c94d002e4e5fdf88acbc093a2`, actual parser/cidfile/body/wait semantics and authorized-assignment wording. [Review](independent-review.json) is source/security review; reviewers did not independently execute the primary's tests or make target queries.

Historical e880 32 bounded greens and three pre-Engine reds remain archived, not promoted by the changed budget. The recorded-subset route remains uninstalled and is not proposed for the four resources.

## Installation and acceptance remain closed

[Future contract](future-contract.json) retains **no executable owner argv and no installation candidate**. Source/primitive characterization is not historical proof, complete source qualification or live owner coverage. No module/broker/wrapper/client/guard replacement, publication, restart, runtime/resource operation or model/claim/receipt/audit mutation occurred. No rollback is required.

The public projection remains [1047 bytes excluding LF](../format.txt), SHA256 `ad55e4849f9d06a819a1d7267055f6832e94da41f1f9ec75f5f22bc6c365b320`, with the [closed schema](../projection-schema.json). It is not an admitted general command. Post-authentication demonstrator denials remain exit78, empty stdout, `CONTAINER_METADATA_DENIED`; normal authentication denials are unchanged. Env/Cmd/Entrypoint/arbitrary labels/Mount.Source remain excluded from public output. The four-resource branch stays STOPPED; configured limits grant no capacity, custody or allocation conclusion.
