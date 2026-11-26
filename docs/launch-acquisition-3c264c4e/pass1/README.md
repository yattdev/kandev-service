# N390 escalation: inherited descriptors and immutable capsule provenance

Request `3c264c4e-4711-45ca-9a87-5eaceeee0108`, automatic escalation pass1. **The finite source acquisition audit is complete; original-recipient acquisition/pre-exec custody remain NOT_QUALIFIED. NOT_INSTALLED; LOCAL/READ NOT_ADMITTED.** The parent proposal remains reviewed but unapplied. No production channel was enabled.

This pass examines the remaining inherited-FD, sealed-memfd, kernel-peer-label and executable-pin alternatives. It adds only four meaningful private kernel characterization cases. It does not rebuild glab, rerun broad accepted suites, create a live trust grant or probe the original Review.

## Existing alternatives: what they actually establish

[Source pins](source-pins.json) and [disposition](existing-path-disposition.json) bind the inspected deployment/retained platform source. Both checkouts were inspected. The retained producer is unchanged at `b3a94e800d62bf3a4cda42873315b985010b16cf`; primary source remains distinct at `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. The previous canonical-source verification remains recorded; no new worktree, fetch, remote-current claim or upstream-only classification was needed.

* **Already-authenticated inherited/connected FD:** a valid future construction if the trusted original launcher authentically supplies and holds it. Current FD3 is a one-way controller-parent liveness pipe, absent in survival mode. The provider path supplies no native issuer ExtraFiles handoff; the ordinary Review guard directly execs Bubblewrap. A task-chosen descriptor number or newly supplied socket does not establish the missing original delivery. This audit does not claim all authenticated FD handoffs are impossible.
* **Sealed memfd and SCM_RIGHTS:** sealing freezes data and descriptor transfer preserves the kernel object. Neither says who was authorized to create that object. A counterfeit can create identical public launch/nonce bytes and seal them. A trusted expected object would still require authentic original acquisition; no original native capsule producer/handoff is qualified here.
* **SO_PEERCRED/pidfd:** valuable for backend-side original-client authentication. It does not supply a consumer's independently trusted expected original-server selector. No live peer or namespace was queried.
* **SO_PEERSEC:** the inspected Compose policy applies shared `kandev-codex`; the profile has no inspected issuer/task domain transition. A matching shared label would identify confinement class rather than the unique original issuer. Actual loaded labels and LSM state remain UNKNOWN and were not queried.
* **Executable digest:** only useful when the expected digest is trusted and the same held immutable image is executed. Code identity does not establish which launch/admission originally owned an endpoint. It also does not control ELF interpreter, transitive libraries, preload/config or code running before a verifier.

The source profile explicitly includes `ptrace (trace,read) peer=kandev-codex`. That is not proof that a task can actually trace the backend: UID, namespaces and other kernel protections were not inspected. It means the shared profile alone cannot certify a new issuer key's memory isolation. The selected proposal's issuer-isolation prerequisite must account for those protections, not infer secrecy from a hidden path or shared UID. No ptrace attempt, policy change or new security domain was made.

No inspected mechanism supplies authentic original-recipient acquisition before config or a trusted stage before ELF/loader effects. The original actor's actual retained capabilities and inputs remain UNKNOWN; no absence of every possible old endpoint is claimed.

## Four new real-kernel cases

[Source delta](source-delta.patch) adds `PrivateSealedCapsule` and three imports to [the private fixture](../../../tests/test-launch-acquisition-contract.py). Patch format is zero-context (`git apply --unidiff-zero`). Final source SHA256 is `0707d7b40300ef4778207f3b710c8544c2869154cf8cca3e3df7237b45ac4e41`.

[Fresh results](sealed-capsule-result.json) and [full stderr](sealed-capsule.stderr) show four passes, zero skips:

1. A deliberately counterfeit producer creates public synthetic launch/nonce data with write/grow/shrink/seal bits. Kernel `F_GET_SEALS` confirms them, and actual `pwrite` fails with EPERM. An intentionally inadequate public-bytes/seals recognizer accepts that data; this is **not production authentication**.
2. Real Unix `SCM_RIGHTS` transfers the object. The receiver sees matching dev/inode, bytes/seals, atomic CLOEXEC and write denial. Actual `SO_PEERCRED` reports the fixture's same-process/same-UID peer. Those observations establish object continuity, not original issuer lineage. No original Review FD, actual issuer or deployed decoder is involved.
3. Two distinct simultaneously open memfd objects have different inodes but identical sealed public bytes/hash. Value-based capsule checks cannot recover authorized producer history. An independently trusted expected-object identity could add evidence, but its acquisition is exactly the missing premise.
4. An unsealed object fails even that weak data predicate. The test does not weaken kernel data checks to obtain the counterexample.

Received kernel descriptors are adopted for teardown before body/flags/type/count validation can fail. Original and received FDs and both socket endpoints are closed. Every private socket operation has a bounded deadline. No key was generated in these selected four cases; no native code was compiled and no glab binary was executed.

These are data/transport characterization passes, not four issuer-acceptance cases. They do not model separate adversary processes, trusted original-launch delivery, signed production scope, durable replay/revocation, namespace isolation or pre-exec loader safety. No memfd contains an executable image. The parent signature and loader fixtures retain their stated limits; the Python supervisor remains unqualified due to its path race, incomplete environment rule and before-supervisor constructor exposure.

## Proposal and reserved premises remain precise

The [parent concrete interface diff](../proposed-interface.diff.txt) and [change map](../source-change-map.json) are unchanged and unapplied. For the selected alternative, the launch/guard maintainer must separately disposition:

* Independent issuer/verifier provisioning and isolation, including same-UID/task/mount/shared-engine/ptrace threats.
* Trusted fixed-native child pre-exec custody before any ELF/interpreter/constructor, exact held image/loader policy, original scope/child birth/canonical-context binding and exact original authentication environment/filesystem/account-source view. Unknown original AuthView custody stops; no controller-default environment or token copying substitutes.
* Original-launch/birth preservation if a controller/guard admission change is required. A source field, task-made capsule, new FD number or post-main wrapper cannot retroactively establish the old recipient's launch history. Actual preserving extension support is UNKNOWN.

A genuinely authenticated descriptor handoff could be another maintained architecture after its original acquisition is independently established; this audit does not rule it out or require new signing authority for every possible design. It does not provide such an existing handoff for this Review. The selected signed proposal is not permission to generate/distribute an issuer key or enable an unverified transport.

The whole invocation still requires LOCAL0HTTP or READ at most one fixed provider GET, including issuer/admission/canonical acquisition, pre-exec and finalizers. Internal HTTP or WebSocket upgrades cannot be hidden outside the budget; acquisition must be non-HTTP or stop. Exact original AuthSource/account permissions and native grammar remain unchanged. No response signature or lease grants provider permission.

[Future contract](future-contract.json) offers no executable owner command. The smallest next step is the launch/guard maintainer's architectural disposition of an authentic acquisition and pre-exec custody boundary, followed by genuine integration/issuer-isolation/durable-lifetime review. Any compiled or guard activation needs all-hotfix provenance and separately bound Root review. Only after full-path qualification and preserving installation could one original-owner LOCAL0HTTP be admitted, with a later separately bound fixed READ. Account/source presence stays UNKNOWN.

## Preservation and independent review

Removing only the new class and array/errno/fcntl imports reconstructs prior source SHA256 `bba739056aa38d4836d1a264f7dda7db1770f6be345a7b2573c1fa5e2cd2505d` byte-for-byte. Thus the prior nine focused cases and15 mismatch oracles retain their source; they were **not rerun** here. The accepted native194+49config+19XDG+7provenance+99prior observations and40platform observations remain historical qualifications, not fresh results. Native source/binary, auth/XDG/grammar/budget/finalizer and closed issuer gate are unchanged. No new CLI build or loader suite was run.

[Preservation](preservation.json) also verifies the nine native files,14 producer files and unrelated N387/N389/N390 parent evidence. No source implementation, API/tool registration, profile/model/caller/guard alteration, installation, bootstrap, live trust provision, recipient launch, target source/credential/environment/process/descriptor/socket/namespace query, provider request, restart or publication occurred. Synthetic FD rights never leave this private fixture.

Reviewer `/root/binding_producer_70dc` independently audited remaining existing acquisition alternatives, shared policy and proposal prerequisites. Reviewer `/root/review_e880` audited the exact new source/FD ownership, weak-predicate meaning and byte-preserved prior fixture; its cleanup recommendation was applied and the four cases rerun. [Review](independent-review.json) is independent source/security review, not independent execution or original-owner acceptance. **No production integration or live route is qualified.**
