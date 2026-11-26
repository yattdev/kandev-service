# Exact-clone selector escalation audit

Request `e880c0c8-676e-443b-95e7-4c8e30d501ed`, escalation pass1. **BLOCKED for the full literal pre-Engine-metadata requirement. The implemented bounded clone-membership candidate remains source-qualified, NOT_INSTALLED; original acceptance NOT_ADMITTED.** This is a source/fixture escalation, not an owner observation or a repetition of the earlier diagnosis-only e642 scope.

## Fresh source and installed base

Both checkouts were inspected again: deployment main parent `4c23949075b09cecc11733eac6041af450e4b414`, primary platform source `cfd6bdf65ae6f631d7701c105791a099c0325cc3`. No clean worktree was created or remote fork used as canonical. Unrelated dirty/untracked work was preserved.

The exact implemented module remains **a7257457f7056d7e5207088987b1a5c8b45b443029a73811f7abc8d4587bb887**, source commit `3feef31ed52fc24c0ab98ce615db1ab3124b1f7e`. This escalation changes only a private source test and evidence; it does not change the candidate's production semantics or silently relax the requirement.

A fresh hash-only read of five installed public code files confirms operations remains **25fdd24aa6235215d312930b4137ebc5197372532ad6229daa215ef2eb0ee9cf**, including the completed 1daf optional WorkingDir fix and earlier dc838/0297/capture/history/lifecycle/volume controls. Wrapper/client/broker/guard hashes match the prior independent source review. No owner files, container/image/network/volume metadata, registry, task/session/queue state or credentials were read. `installed-base.json` records the exact hashes.

The candidate still introduces a distinct inspect-only operation rather than changing established legacy task-wide inspect/lifecycle behavior. Its root/cwd/project claim checks, unique exact model registration, service selection, no alias/environment grants, bounded fixed projection, sample drift detection, closed schema and constant denial remain as documented in the parent README. Exact byte reconstruction there verifies all non-added code against the installed base. Existing lifecycle, image, build capture/history, volume and worker semantics remain intact.

## What the escalation tested

**32 private cases pass**, using the actual public installed wrapper/client/broker framing and native Docker formatter, with the exact candidate mounted only in an empty private filesystem/network namespace. Fifteen prior legacy cases and all16 prior strict cases remain; one new counterexample was added. The private fake Engine has synthetic IDs/models/claims only. No real resource or original owner is present.

The new case holds the full ID, authenticated synthetic root/cwd/request and every protected model/claim byte constant. It first gets the closed positive projection while the fake Engine contains that ID. It then removes only that synthetic Engine record. The identical request receives the constant denial, with unchanged protected bytes, no container inspect and a filtered `/v1.45/containers/json` lookup. Native Docker also performs its `HEAD /_ping` handshake. Those are actual private fixture observations, not production traffic.

The first run's new assertion incorrectly assumed the native listing would make no handshake. It failed and is preserved in `first-private-run.json`. The corrected test requires the exact listing request, permits only that listing plus native `HEAD /_ping`, and retains the no-inspect assertion. Neither the source candidate nor the strict clone requirement was relaxed. `private-tests.json` records the final32-case pass.

This demonstrates the present reader's information dependency, not a universal impossibility proof against other provenance designs. The same protected input cannot identify which of these two Engine states exists without another trusted ID binding or an Engine observation. The new positive/negative test does **not** qualify zero Engine metadata before denial.

The108 image/WorkingDir/capture/history/lifecycle/volume source regressions from the parent receipt remain applicable to the identical candidate/base and unchanged dependencies. They were **not rerun** in this escalation; the change is test/evidence only. New test SHA256 is **e3716e800a7d672ca2827f9096a61b9989789123ef3f5e9b823354e7d38594de**.

## Existing provenance alternatives actually checked

An independent Support reviewer rechecked the exact candidate and new test, plus relevant source record writers and platform schemas. `independent-review.json` and `source-audit.json` record their conclusions and exact source/function hashes. No live records or private execution payloads were examined.

- Saved Compose models and exclusive project claims bind canonical task root/cwd/project and service configuration. They contain no per-container-ID mapping. The model can be updated normally; the reader pins its current bytes during a request.
- `audit_compose` persists ownership decisions and command/result categories, but no container-ID/service tuple. Queue/audit presence cannot manufacture the missing mapping.
- Ordinary `Operations.run` saves configuration before execution and returns native output. It does not persist a protected successful-creation container-ID binding. `oneoff` obtains an ID through Engine inspect and returns it; that is not an independent creation proof.
- Successful-build receipts bind image identities. An image ID, tag, descriptor or model reference cannot be used as container ownership proof.
- **A genuine creation-backed ID store does exist** in the optional isolated worker's `Runner.create`: it saves successful create stdout as `job['containers'][role]['id']`. It covers supervisor-created outer worker/helper resources, with worker roles/ownership, not a clone's ordinary Compose project/service containers. Guest resources use a different engine. Reusing those records to authorize unrelated Compose resources would transfer authority, so it is not a compatible route here.
- Platform environment/executor container IDs describe agent runtime containers, using mutable execution bindings. They are not a Compose project/service catalogue. Fixed retained-volume container references cover different pre-reviewed preservation scopes only and cannot admit these resources.

No overlooked compatible **general** source route was found that supplies the missing ordinary-Compose ID binding without Engine observation or creation-path changes. This does not claim that historical native proof for any real resource is absent: no target evidence was queried, and all four real IDs' current existence/service/custody remain UNKNOWN.

## Precise remaining dependency

The block is not Support host access, a missing check of the writable source checkout, a filesystem denial or renewed Human approval of bounded metadata reading. The current source/record contract lacks a reusable protected **ordinary Compose full-ID -> root/cwd/project/service** binding that can be checked before all Engine metadata.

The **deployment Docker-broker policy maintainer** needs one of two concrete scope dispositions from Root:

1. Explicitly accept the implemented bounded exact-ID/project/service membership preflight. That preserves the documented namespace/label trust model and still permits filtered native Engine listing before denial. It is not an implementation of the current stronger literal requirement.
2. Separately scope native successful container-creation completion capture and a protected typed ID catalogue tied to the original root/cwd/project/service, with crash/unknown completion, duplicate/replacement, stale model/claim and lifecycle handling. Only genuinely proven native completion may create such a binding. An inspect-only reader cannot supply that writer, fabricate a historical record, or initialize it from a supplied ID/model/tag/labels. No catalogue/backfill/creation-path implementation or activation is authorized by this inspect-only request.

That is the smallest missing provenance boundary. It does not require another approval of the metadata objective, a different caller/profile, extra host diagnostic authority, a blanket policy change or a service restart. No new actor, token, signed capability or owner retry is proposed.

## Future interface and installation proposal remain unadmitted

Copied `literal-command.txt`, `format.txt`, `projection-schema.json` and `future-owner-acceptance.json` make the existing candidate's future contract available without consulting private records. The fixed template remains **1047 bytes excluding LF**, SHA256 **ad55e4849f9d06a819a1d7267055f6832e94da41f1f9ec75f5f22bc6c365b320**. Output remains one bounded closed JSON object: ID/image identity, exact project/service, typed State/resource limits, User, network names/IDs, mount type/name/destination/RW, and ports. Zero/null/signed PidsLimit handling is preserved. No Env/Cmd/Entrypoint, arbitrary labels, mount Source/host paths or logs cross the projection.

The future literal argv is:

```sh
KANDEV_TASK_DOCKER_ACCESS=restricted docker kandev container-metadata '<ROOT_BOUND_EXPECTED_PROJECT>' '<ROOT_BOUND_EXACT_FULL_ID>'
```

This is a **source-candidate interface, not an executable owner acceptance authorization**. The copied future artifact supplies all four complete user-declared argv/bindings; it remains NOT_ADMITTED. It contains no current observations or guessed service identity. Even eventual successful observations would not prove spare capacity or consumer custody and would authorize no database allocation.

`installation-proposal.json` updates the new test pin while retaining exact candidate/base/dependency pins. The existing per-request operations loader can expose the source branch without a binary/service replacement, but no installation is admitted now. Only after the unresolved contract is dispositioned and Root separately binds a reviewed recipe may the existing hash-gated module installer be considered. Fresh base/overlap verification must reject newer fixes rather than overwrite them; future rollback must use its private exact-byte backup and reverse candidate-hash gate. This is not an activation manifest. No install, rollback, restart or owner command occurred.
