# N387 exact-ID lookup: provenance qualification

Request `649792f1-24f9-44f7-abaf-0106d9da6f3a` is **BLOCKED on protected native container identity provenance**. This is the changed bounded-lookup contract, not another e880 zero-observation verdict. A private source counterexample is implemented and independently reviewed. No general production route is qualified or installed; original-owner acceptance remains **NOT_ADMITTED**.

Root's new permission for one exact filtered lookup resolves the former observation-budget disagreement. It does not make caller-selected labels attest a container's creation or assignment. The required independent provenance is not available from the inspected general-container reader inputs. No weaker route is exposed.

## Actual source and installed base

Both deployment and platform checkouts were inspected. Deployment work is on `main`, starting at `b2a06419b86a4c472ca94342a936be67cd0be197`. Platform head is `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. Its canonical remote is `https://github.com/kdlbs/kandev.git`; inspected `upstream/main` is `9c5ca21a4059dd98d32e800029a95ebc7125af9c`. No new worktree or remote fetch was needed; this is not a new claim about remote freshness. Unrelated working files and the other Support phases remain untouched.

Fresh verification used eight bounded read-only archive requests for fixed **public code files of the Kandev service**, without container exec, inventory or resource inspection. Those code-copy diagnostics are separate from operational Engine calls, of which there were zero. Exact sizes, paths and hashes are in [installed-public-base.json](installed-public-base.json).

| Component | Fresh installed SHA256 |
|---|---|
| Wrapper | `d05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41` |
| Client | `fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133` |
| Broker | `9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91` |
| Operations | `25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf` |
| Guard | `73caa9ebd359e11b1047be861de0ddb2acc456fa166c450407a64af4f840b92f` |
| Native Docker | `4b3afc083d4b1424fa12af5220d14dde7ae3690f3f0080c45301b3f4481ce003` |
| Native Compose | `af426722a8af5de812fcee30cc1c39f0639f5f723cbadefb25e5d4db054064cf` |
| Native buildx | `c928ca76b5f4417029086635d8aa34145e6df2c4ab4b2727c6564c51bca47bd0` |

Source operations remains exactly `fbe379ae1c5174aeb619f010058ab5c855a98ea24a1ef11bbc290d066bbfc1e8`, the prior uninstalled recorded-subset candidate. Removing only its added metadata classes/template and dispatch reconstructs **every byte** of the fresh installed `25fdd24…` module. [Superset proof](superset-proof.json) retains 1daf optional WorkingDir, dc838 tag curation, 0297/806 capture, native history, lifecycle, volume and selected-worker controls. There is no N387 production-code delta, replacement or hotload.

## Scope and trust conclusion

* **Task root** authenticates the existing HMAC transport. It does not select one registered checkout.
* **Registered clone** means the exact canonical protected Compose cwd/project tuple in the saved registration and immutable project claim. A nested Git checkout or path-prefix match does not establish this identity.
* **Git checkout** describes repository layout; it is not native container creation provenance.

The immutable claim binds task root/cwd/project (`claim_project`, broker line 274). The protected saved model can be replaced by later admitted renders (`save_scoped_model`, line 304). Neither stores ordinary container creation IDs. Restricted model validation rejects reserved ownership labels (line 724), but restricted creation is not the exclusive deployment creation path.

The installed wrapper lines 161–168 route ordinary project Docker through the supported standard transport; the relay forwards API bytes without resource filtering. The guard exports that standard socket. This is intentional standing Docker policy, not a newly alleged foreign-root escape or upstream regression. A caller can serialize matching project/service/cwd/config/hash labels through that route. Therefore even a full literal ID, exact current protected authority and matching labels leave the actual creation/assignment origin unproved. Current authority and origin are separate requirements.

Compose replay uses temporary broker-rendered configuration (`compose_replay_command`, line 597). Its config-files label is not a durable source attestation. The existing Compose audit records a decision/result, not a returned container-ID/service map. Successful build receipts attest image outputs, not containers. The worker create-response record and backend runtime records attest their own specific resource classes; they cannot be transferred to arbitrary ordinary Compose DB/worker containers. The preview manifest remains a genuine, separate recorded subset; no manifest/key/record was read, issued, renewed, migrated or backfilled here.

Two possible histories can have the same current protected claims/model and identical native IDs/labels while having different creator cwd/assignment history. A read-only selector over those inputs cannot distinguish them. A newer current model does not retroactively attest which model created an existing container.

## New offline implementation and counterexample

[Test source](../../tests/test-container-provenance.py) and [isolated runner](../../tests/run-container-provenance-fixture.py) use the exact archived installed wrapper/client/broker, Docker parser/formatter, Compose and buildx bytes. The runner creates an empty user/network namespace, clears the environment, hides live `/run`, `/data` and owner trees, and supplies only a private fake Engine Unix socket and synthetic registrations. Public plugins are copied into private tmpfs as namespace uid 0 so existing native custody checks remain enforced.

The counterexample creates a fake container through the actual standard wrapper/native CLI **from a different registered sibling cwd**, while its caller-chosen labels claim the authorized current clone/project/service. The fixture records actual subprocess cwd independently of the HTTP labels. The protected synthetic model and claim bytes do not change. The fake Engine accepts the native serialized POST; this is not a claim about actual-daemon creation or live owner origin.

A private-only injected demonstrator then authenticates the original root using the actual client/broker framing and applies one full-ID query with fixed exact project, service, cwd and an additional hypothetical model-digest label. That extra label is explicitly not claimed to be an existing protected native Compose field. Even this stronger-looking label predicate accepts the forged tuple, after which the actual fixed native formatter returns the projection. No production dispatch or endpoint is added.

**Eight characterization cases pass; one required security oracle remains explicitly RED.** The red case is recorded as `expectedFailure` so the counterexample harness can verify its continued existence. Its harness exit 0 is not general-route qualification. [Exact output](counterexample.stdout) and [case results](counterexample.stderr) retain that distinction.

The passing characterizations cover native caller-label serialization, unknown/sibling/foreign ID rejection, malformed/multiple IDs, wrong authentication, wrong project, duplicate/prefix/deleted lookup results, protected claim/model drift, and four ordinary container state/limit shapes. The four shapes include stopped/terminal/no-port/zero/null-limit fixtures; they are **projection shapes only**, not proof for the four historical resources. Projection canaries stay excluded.

Engine accounting in this demonstrator is **one filtered list GET and at most one typed inspect GET per metadata attempt**. Unmatched IDs cause one filtered GET and zero inspect/output. Invalid request/auth/scope fails before either. Native Docker additionally sends `HEAD /_ping`; the list API returns richer daemon records than the ID-only CLI stdout. This is not described as a wire-level ID-only endpoint. The separate synthetic POST/create supplies the counterexample; no real create/run/build/pull occurs.

The historical 32 bounded-prototype greens and three stronger pre-Engine reds remain archived under e880. They were not relabelled as N387 passes. The old prototype's per-service lookup loop is not reused as evidence of the new one-lookup budget.

## Verification and independent review

The complete **135 preserved cases** are rerun with this private runner: legacy 15, recorded subset 12, image 28, optional WorkingDir 7, capture 24, history 3, lifecycle 22, volume 24. [Test receipts](tests.json) contain exact outputs and dependency hashes. All Engines, receipts, databases and registrations in those tests are synthetic. Actual Compose config/print parsing and native formatter execution do not perform builds or owner operations.

The first Host-run adaptation exposed namespace file-custody and synthetic backend-argv setup differences in two suites. The runner was corrected to reproduce the original fixtures' root-owned native plugins and `__backend` argv. The volume suite runs as namespace uid 1000 so its unreadable-directory oracle executes rather than being skipped as root. Final results contain zero skips. No custody check, policy or assertion was relaxed. Initial failures remain recorded separately in [harness-adaptation.json](harness-adaptation.json).

Two separate Support reviewers audited source trust and fixture semantics. Review required adding the exact service predicate and creating from the actual sibling cwd; both refinements were applied before final testing. [Independent review](independent-review.json) records exact reviewed hashes, scope and limitations. Reviewers did not perform owner/Engine queries or independently execute tests.

## Precise dependency and finite continuation

The deployment Docker-broker creation/identity maintainer needs an existing authoritative contemporaneous linkage, or a genuine protected **native creation/assignment completion producer**. Its record must bind authenticated creator/assignment, canonical root and clone, project/service claim, model revision, operation identity, actual successful native completion and the returned full container ID. The record needs immutable audit, atomic create/CAS and repeat/crash safety. A request body, labels, post-hoc filtered match, source model or caller-supplied ID cannot create that provenance.

A prospective producer can establish future records; it cannot legitimately backfill the four historical IDs from current labels/model intent or supplied context. Authoritative historical lineage availability remains **UNKNOWN**. Adding a reader-only per-request module does not instrument ordinary shared-engine creation responses. Such producer/assignment integration is the precise missing component; this is not a request for renewed approval of metadata reads or compaction.

No general route is SOURCE_QUALIFIED, so there is no qualified installation/rollback candidate or runnable owner argv to issue. [Future acceptance contract](future-acceptance.json) explicitly keeps them null and records the prerequisite sequence: genuine provenance; complete source/private review; separately bound fresh-base installation; then separately bound original-owner observation. No caller substitution, rebuild, backfill, preview grant or historical acceptance replay is proposed.

The unchanged public projection is retained as [format.txt](format.txt), **1047 bytes excluding LF**, SHA256 `ad55e4849f9d06a819a1d7267055f6832e94da41f1f9ec75f5f22bc6c365b320`, with [closed schema](projection-schema.json). It is not an admitted general owner command. After authentication, errors in the private demonstrator remain `CONTAINER_METADATA_DENIED`, exit 78, empty stdout. Invalid authentication retains the existing broker denial before any Engine call. No Env, Cmd, Entrypoint, arbitrary labels or mount source paths are returned.

Nothing was installed or rolled back. No live target, four-ID resource, credential, model/claim/receipt/audit, runtime or data query/mutation occurred. The four-resource branch remains STOPPED; configured limits remain neither current capacity nor custody, exclusivity or allocation permission.
