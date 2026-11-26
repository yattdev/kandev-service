# N389 static retained-artifact provenance audit

Request `93043cae-695e-403b-b2da-cd5079392665`. **Finite audit complete; outcome C: the required immutable build/admission records remain missing. Retained capability is UNKNOWN, not proved absent. Reconciliation remains BLOCKED; no live command or activation is admitted.**

This request is a static artifact/architecture audit. It does not reopen the terminal N384 source work or implement another Store, journal or custody adapter. The already-completed compaction is preserved and must never be replayed to fill missing linkage.

## Public artifacts independently identified

The three paths below were already documented by the historical installation records and release-binary policy. Host-namespace checks found the backend paths absent and `/usr/local/bin/agentctl` a directory, which was not traversed or mistaken for the service executable. Three bounded read-only Docker archive requests then copied only the named public service files. This was file access through the daemon, without container exec/inspect, application contact, socket inspection, process/proc/descriptor/environment access or task data.

Copies remain private and nonexecutable (`0400`) under `/tmp/kandev-93043cae`. **None of the six inspected artifacts was invoked.** The trusted Go metadata tool was used solely as an offline parser: `go version -m -json` calls `debug/buildinfo.ReadFile`, which opens/parses the named file rather than executing it. Its source and executable hashes are in [offline-build-info.json](offline-build-info.json). No public fetch, compilation, installation or SDK/PATH change occurred.

| Public service file | Bytes | Copied artifact SHA256 |
|---|---:|---|
| `/app/apps/backend/bin/kandev` | 215459608 | `6d234280b9f0b757e6a2f12ab7d1708ba79cb3440faed9f0e28a1e6db855bf8b` |
| `/usr/local/bin/agentctl` | 50806104 | `933d38c1551698c7bd761710d91d00dd2c30f2adaf992858a771609435aa0917` |
| `/app/apps/backend/bin/agentctl-linux-amd64` | 49287330 | `98d7dba49bbbc0ef6571fa201915c052940ff79f4959903b508445a124d15675` |

The first two hashes **exactly match** the historical pair in the profile-resume, c120 and 45c installation/observation records. This independently connects available public artifact bytes to those recorded hashes. [Current file receipts](current-public-artifacts.json) do **not** attest a retained loaded incarnation, which executable was loaded at original admission, or uninterrupted custody since then. The helper is a third distinct artifact, not a replacement for the historical native controller.

The public installation record dated `2026-11-12T18:14:18.300729+00:00` already names the same pair. That is a historical file-observation record predating the supplied original execution date. Artifact presence and record dates are not proof that a complete registration coverage mechanism was active at admission.

The older 45c birth/hash observations remain historical evidence only. No PID, descriptor, process executable, namespace, cgroup, queue, database, owner filesystem or native protocol was queried in this audit. Existing historical record hashes are listed in [history-audit.json](history-audit.json); their process/descriptor payloads are not copied into this report.

## What offline build metadata establishes

The current trio reports embedded Go `go1.26.0`, compiler `gc`, Linux/amd64 v1 and trimpath. Backend has `fts5` and CGO1; native controller CGO1; remote helper CGO0. Main module is `github.com/kandev/kandev`, version `(devel)`, with **no main-module source sum or VCS revision**. `(devel)` is not evidence that this is a non-release, dirty or tampered build.

Effective dependencies, honoring module replacements, match the cached candidate source `3c2f7e98689aab4e7bc97ece277c4f5abe04e951` (`v0.101.0` association from the retained remotely verified source record):

| Artifact | Effective hashed dependency sums matching candidate `go.sum` | Unhashed local source |
|---|---:|---|
| Backend | 133 /133 | `../../pluginsdk` replacement |
| Native controller | 72 /72 | Main module only |
| Remote helper | 72 /72 | Main module only |

[Dependency comparison](dependency-consistency.json) and [public embedded manifests](public-dependency-manifests.json) preserve exact values. The earlier raw/direct-module counts in [build-info comparison](build-info-comparison.json) exclude the replacement SDK's hash from its original-path count; the effective counts above are the complete comparison. Backend's local pluginsdk and all main-module source/patches are not attested by those dependency sums.

These facts support dependency consistency with the candidate. They do not uniquely identify its main source tree, exclude local patches preserving dependencies, certify embedded frontend assets, identify the exact release compiler toolchain, or attest the all-hotfix superset. Build metadata is an observed field in these bytes, not a newly issued build certificate.

## Release and retired-overlay record audit

The cached candidate release workflow explicitly builds backend/native controller with `-buildvcs=false`, trimpath and linker variables for Version/Commit/BuildTime; the backend uses `fts5`. It separately builds remote helpers with CGO0. The missing Go VCS stamp is therefore expected under that recipe. **A source recipe is not evidence that this exact artifact was produced by its execution.** No audited executable was invoked to obtain its application version/commit.

Selected image-build jobs in that cached workflow disable default BuildKit provenance and SBOM. Other checksum generation, annotations or external attestations may exist; this audit does not claim globally absent provenance. No public fetch was authorized. No inspected local immutable build/run/output-image receipt binds this exact trio to the full source tree, patch set, toolchain, dependency inputs, build flags and embedded assets. The `source_commit:83ee6abf…` worker-installation record identifies the Python worker installation change, not the source that compiled the preserved core/controller pair.

The local release policy (`scripts/kandev-build-release`, `tests/test-release-binaries.sh`) intends to compare three image binaries against the selected upstream image. That test was **not executed here**: it starts containers and is outside this audit. Its source does not establish that a recorded comparison ran against this pair and a particular immutable image/build identity.

Retirement commit `349b4639260e65d2ac5f2ffb4182f99406393a55` removes overlay installation from the Dockerfile and excludes `.local-hotfix`. The README's retirement header governs the later historical descriptions of “active” old overlays. Exact documented local overlay files were copied/read statically; their hashes are different:

| Retired file | SHA256 |
|---|---|
| `.local-hotfix/kandev` | `dbec5779bcfafc858a41c6240cbebf3557b3613922150e6df4a1f85ed57cacc0` |
| `.local-hotfix/agentctl` | `4181384550bbe0d1c1f2f1f5157a4a819482417ed8789a8903155779292da8ec` |
| `.local-hotfix/agentctl-linux-amd64` | `bc7f9d9494ff117bf2bd884fa10f6f4e0e92104fa8c75cd0063edcc81cfa7869` |

[Retired receipts](retired-public-artifacts.json) and historical source/patch descriptions do not supply the chain for `6d234280…` /`933d38c1…`. No overlay was restored, replaced or proposed for deployment. Public record searches were bounded to the checkouts' provenance/build/install records and cached Git history; there was no global filesystem scan or guessed artifact path.

## Independent semantic review: admission coverage remains unqualified

The exact-source review preserves four distinct layers:

1. **Current public file bytes:** freshly hashed above.
2. **Historical loaded/birth observations:** retained record statements, not refreshed current process evidence.
3. **Matching source/build/protocol provenance:** incomplete; dependency consistency and source filenames cannot supply it.
4. **Original-admission complete custody:** independently unproved even if an endpoint were shown to exist.

The inspected source's useful mechanisms are insufficient to substitute for layer4: RuntimeLease pins a shared runtime binding/epoch/birth; background snapshots copy workload observations and return after releasing short locks; item revision is not complete collection/admission coverage; missing/closed/wrong-session can resemble empty snapshots; `CloseAdmission` is irreversible stopping/cancellation, not a preserving reversible lease. Recovery descriptors preserve prompt/event evidence but do not certify all foreground/background/detached registration admissions.

These source semantics are **not assigned to the historical pair** through an unverified association, and they do not prove the actual binary lacks some other endpoint. Source introduced later, a sampled process list, successful reconnect, a fresh empty snapshot or observer injection cannot retroactively attest unknown prior registrations while preserving the original birth premise.

Reviewers `/root/binding_producer_70dc` and `/root/review_e880` independently assessed artifact/build records, source recipes, dependency replacement sums, semantics and the admission-coverage distinction. Their conclusion is **C: insufficient immutable provenance**, not B's demonstrated absence/incompatibility of the exact retained binary. [Review record](independent-review.json) states the evidence and exclusions. No reviewer performed an artifact invocation, build, fetch or target operation.

## Precise missing records and real owners

The missing first record belongs to the **Kandev release/build-artifact maintainer**, with deployment artifact-custody evidence from the deployment maintainer. It must authoritatively bind the exact backend/native-controller pair and accepted image/build execution identity to the complete source tree and additional patches, toolchain inputs, dependency/replacement sources, tags/flags and embedded assets. Additional helpers must be accounted for where the claimed execution/build path uses them; this audit does not substitute the remote helper for the historical native controller or require its use by the retained actor. A version label, source commit in an unrelated installer, or matching module manifest is insufficient.

The **Kandev orchestrator/lifecycle maintainer** then needs the original-admission binding/coverage evidence: exact original execution/incarnation/generations and birth, the matching protocol/capability revision, and complete gap-aware foreground/background/detached registration coverage beginning before the first relevant admission and continuing thereafter. Future reconciliation also requires a preserving reversible lease holding the relevant admission/registration boundaries, with defined revalidation, revocation and release semantics. This does not mean holding admission closed throughout ordinary execution. Existing birth or endpoint availability alone does not establish the required history.

No safe static route remains in the inspected allowed records to manufacture these missing links. The release workflow may have external immutable outputs, but public fetch is excluded here; target/process/descriptor/native endpoint access is also excluded and would not be a substitute for missing historical coverage. No speculative probe is proposed. If a later authoritative record establishes incompatibility, the original-birth/historical-coverage premise requires a separate preserving architectural disposition; that has not been demonstrated in this audit.

[Chain assessment](chain-assessment.json) and [finite future contract](future-qualification.json) identify the missing fields and owners. They contain **no live command or activation recipe**. Obtaining/qualifying those immutable records is the next preparation step; it is not renewed approval of compaction or permission to restart the retained actor.

## Preservation and completed result

The qualified SQLite source stays at `ab0d1c1c49eeb628813371767d6339df7bac93ba`. All five reviewed file hashes still match manifest `5dd7d11cbe80a675e8026a60dba5507615508af90fc2ee8237815a2a3a8057fa`. Its prior108focused/268observations and persistence12/314 with47skips are retained qualifications, **not rerun results**. No test/build/database operation or partial Store/journal implementation was performed. [Preservation record](preservation.json) also pins unchanged N387/N385 source artifacts.

Root's supplied already-completed result remains historical context:168595 bytes, SHA256 `19abcfd7f55d6d631ea2beecc2120babd544eb7860abe18d1241c8f6bf5b1b2c`, version `5ef558ec-fd21-4f8f-9878-a258a7f8bee0`. It was not read or refreshed. Original-entry linkage and canonical full settlement remain UNKNOWN. No reservation, delivery or recompaction is permitted to fill that gap.

No source implementation, installation, replacement, build, activation, source/product/task mutation, runtime/process query, queue/DB operation, provider contact or external publication occurred. All task/source/data/birth/registration/FIFO constraints remain preserved by this audit's read-only actions. A current loaded-incarnation claim, complete protocol certificate, all-hotfix replacement build and live rollback recipe are **not qualified**.
