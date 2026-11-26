# N389 escalation: offline ELF assertions and immutable provenance

Request `93043cae-695e-403b-b2da-cd5079392665`, automatic escalation pass 1. **Outcome C remains: immutable build/admission provenance missing; reconciliation BLOCKED. Actual retained capability remains UNKNOWN.** This phase adds concrete static evidence without invoking artifacts, querying a controller or continuing source adapter implementation.

## Additional safe route exhausted

The prior audit identified cached release source `3c2f7e98689aab4e7bc97ece277c4f5abe04e951` and its `-X main.Version/Commit/BuildTime` recipe. This pass inspected copied ELF section data and Go build-ID notes using trusted `readelf` and a [small offline data parser](offline-elf-parser.py.txt), SHA256 `529ab636f3ff3cdacfc5ee76d4a842cc5495469ba22be5caca0162b6f104dbd0`. It never imports, loads or executes a target artifact. The script only reads the three already-documented private copies, requires their exact hashes and nonexecutable modes, checks ELF bounds, and emits curated identifiers.

The backend has one occurrence of the known cached commit string. Its `.data` contains three adjacent Go string headers beginning at file offset214183552:

| Position | Value |
|---|---|
| first | `v0.101.0` |
| second | `3c2f7e98689aab4e7bc97ece277c4f5abe04e951` |
| third | `2026-11-11T22:01:37Z` |

[Exact ELF metadata](elf-metadata.json) records offsets and Go build IDs. The values/order are consistent with cached backend `main.go`'s Version/Commit/BuildTime variables and the release workflow injection. They are **artifact assertions, not an authenticated build attestation**. The copies have no static symbol table or debug information, so the static string-header interpretation does not independently identify named variables. Even unambiguous linker-variable names would not prove an unpatched tree, pluginsdk, embedded assets or the actual build execution.

The two controller artifacts have no occurrence of those exact cached commit/version strings. This is a bounded string observation, **not endpoint absence, another source identity or incompatibility proof**. The cached agentctl main source does not consume the backend's named version triplet. A release command passing linker variables to both targets does not establish that the variables survive or are used in both outputs.

The Go build IDs provide exact additional lookup keys. A finite [search of named local public records](build-id-record-search.json) found no matching IDs in the installation/build histories already under review before these new pass1 identifier files were written. Later matches in this pass1 directory are self-generated evidence, not an earlier build receipt. That is not a global absence claim. An opaque Go build ID is not an authenticated source commit, content-addressed source manifest or admission certificate.

## What was and was not refreshed

This pass rehashed the **existing copies from the prior permitted public-file archive reads**. It made zero new Engine/archive requests and no artifact invocation. Those copies still match:

| Copied public artifact | SHA256 |
|---|---|
| backend | `6d234280b9f0b757e6a2f12ab7d1708ba79cb3440faed9f0e28a1e6db855bf8b` |
| native controller | `933d38c1551698c7bd761710d91d00dd2c30f2adaf992858a771609435aa0917` |
| remote helper | `98d7dba49bbbc0ef6571fa201915c052940ff79f4959903b508445a124d15675` |

These are not freshly observed current files or freshly attested loaded binaries this pass. The [parent archive receipts](../current-public-artifacts.json) document how the copies were obtained. The pair matches the historical recorded hashes; the remote helper remains a distinct artifact, not a substitute for the native controller. No process path, descriptor, environment, PID, socket, cgroup, DB, queue, task filesystem or native endpoint was read.

`readelf` SHA256 is `64c58e15274bbbb5153f31078e455e9e77ee5f51489e709bba5bb788ce9df2b0`. Section/symbol inspection only corroborated `.go.buildinfo`, Go note, missing `.symtab`/debug info and no visible named build-variable symbols; no disassembly or target execution was required. [Bounded string observations](bounded-string-observations.json) include only known public identifiers and explicitly prohibit capability conclusions from counts.

## Build records and original-admission semantics

Both deployment and platform checkouts/history were inspected. Deployment remains `main`, parent `b0ba2bef1bef7520ad9267bf79413f5d1bbcc530`; platform primary remains `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. The existing canonical remote/source provenance remains the parent audit's retained verification. No new worktree or fetch was needed or authorized, and no remote-current assertion or upstream-only classification is made.

The [rechecked records](record-recheck.json) include the release build wrapper, release-binary test policy, Dockerfile, retired-overlay README and exact cached source objects. The local build wrapper delegates image compilation; it produces no immutable source-to-pair receipt. The release test policy would compare three binaries against an upstream image, but no execution of that test or accepted image comparison was performed here. Its source is not a record that a comparison ran. Retired overlays retain different hashes and cannot attest this pair. The workflow's checksum/archive/updater publication policy is not a local matching build-output receipt. No public fetch is authorized in this phase.

The new backend build-time string precedes the supplied original execution date, but **a linker timestamp is not a trusted build clock or evidence that registration coverage was active**. Neither date ordering nor a source association proves the loaded incarnation. The complete chain still has independent missing links:

1. Exact artifact pair to immutable accepted build/output image, full source/patches, toolchain, dependency replacements and assets.
2. Pair/protocol revision to the actual originally admitted unchanged execution/incarnation.
3. Complete, gap-aware foreground/background/detached registration coverage beginning before the first relevant admission and continuing, plus a preserving reversible lease for reconciliation.

The parent's RuntimeLease/snapshot/CloseAdmission semantic findings remain conditional source findings, not attributed binary semantics. An existing endpoint alone would not prove pre-admission coverage; a later observer cannot backfill it. No absence of a compatible endpoint or architectural incompatibility of the actual retained pair is proved. Outcome B is therefore not justified; source/build consistency alone also cannot justify outcome A.

## Independent review and preservation

Reviewer `/root/binding_producer_70dc` independently re-audited the named records and source recipe, reviewed exact parser hash and decoded the backend headers with an independent ELF section address mapping. It confirmed all three values, hashes and their limited interpretation. [Review record](independent-review.json) distinguishes this independent static validation from executable/runtime testing. No reviewer invoked artifacts, built/fetched code or contacted an actor.

[Preservation](preservation.json) revalidates all five ab0/c120 reviewed source hashes against manifest `5dd7d11cbe80a675e8026a60dba5507615508af90fc2ee8237815a2a3a8057fa`. Prior108focused/268observations and persistence12/314 with47skips remain prior qualifications, not rerun results. N387's separately committed test change is recorded as its new baseline; N385 code is unchanged. No production source, tests or adapters were modified by this static phase.

The already-completed compaction remains Root-supplied history:168595B, SHA256 `19abcfd7f55d6d631ea2beecc2120babd544eb7860abe18d1241c8f6bf5b1b2c`, version `5ef558ec-fd21-4f8f-9878-a258a7f8bee0`. It was not read or refreshed. Original-entry linkage and canonical full settlement remain UNKNOWN. No payload may be resent to compensate for missing history.

## Precise dependency and finite next step

The **Kandev release/build-artifact maintainer**, with deployment artifact-custody records, must supply an authenticated immutable output/build record keyed to the exact backend/native-controller hashes and, where relevant, the extracted Go build IDs. It must bind the accepted image/build execution to full source, all patches, toolchain/dependency/replacement inputs and embedded assets. The backend's recovered commit/version/time cannot replace that record. Public release outputs may hold useful evidence, but retrieving them is outside this request's no-fetch scope; existence of a sufficient external record remains UNKNOWN.

The **Kandev orchestrator/lifecycle maintainer** then needs the original-admission incarnation/protocol and complete registration-coverage record. Build provenance does not supply that second record. The source-only static paths inspected here cannot manufacture either link, and target probing would not retroactively prove historical coverage.

[Future qualification](future-qualification.json) contains no runnable command, activation, new permission grant or generic Human reapproval. No installation, build, source implementation, restart, actor contact, runtime/DB/queue write, reservation/delivery, observer injection, recompaction or publication occurred. Original actor, birth, FIFO and background registrations remain untouched. The remaining boundary is missing immutable evidence, not lack of reviewed Support host authority.
