---
id: 04
title: Read exact canonical settlement proof without recovery side effects
status: done
wave: 3
depends_on: [01, 03]
plan: plan.md
requirements: [REQ-PLATFORM-DELIVERY-RETENTION-003]
acceptance_criteria: [AC-PLATFORM-DELIVERY-RETENTION-003.2, AC-PLATFORM-DELIVERY-RETENTION-003.3]
system_design: ../../specs/platform/system-design/backend-agent-delivery-retention.md
---

Escalation pass2 retains the existing Retry connection result contract. Its `settled` response describes delivery recovery and is not the stronger maintenance certificate. Do not change it or call it on the target.

Implement a backend-internal repository proof reader using the existing canonical effect/submission/workflow predicates in one read-only/deferred snapshot. Require exact task/session/execution/incarnation/current generation, fully-settled terminal association, completed terminal effect and matching completed workflow proof, closed captured turn, no open wakeup/other turn, no in-flight successor or independent recovery block. Accept retained compact terminal evidence only with the matching retirement checkpoint when the inbox envelope has been pruned. No API/tool registers it. Native custody, caller/profile/workspace/physical-root authorization, actual queue reservation and transaction CAS remain independent obligations; a snapshot is not a lease or dispatch grant.

Checks: real private SQLite fixtures through normal domain projection/settlement and workflow methods; a positive control before every mutation; wrong/missing/stale identity, block-resolved-only, missing/incomplete/foreign proof, open wakeup, successor/generation/execution replacement, archived task, read failure, retired/unretired missing envelope; unchanged row snapshots and a nonblocking reader while the writer owns an uncommitted change. No source task state or live database is used. Lifecycle ownership/stale-proof scenarios map to003.2; no writes/replay/recovery operations map to003.3. Pause/resume, installation and native delivery remain excluded because this component is read-only and unregistered.

Exact targeted command: `GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go test -trimpath -race -count=1 -v -run '^TestTerminalMaintenanceCanonicalProof' ./internal/task/repository/sqlite` from apps/backend. Run focused existing terminal state/retention tests and unchanged core/queue contract checks; preserve the known canonical-base auto-merge test failure rather than bypass it. Use normal commit hooks. No live activation is authorized.

The reader is now mandatory in the unregistered engine after Commit and after ClaimDispatch. The SQLite implementation requires the exact `not_required` disposition and original closed-wakeup row. Engine+real-SQL integration keeps authentication/custody/domain reservation/native dispatch mocked and labels that boundary explicitly. No API/tool or caller grant is added. Public Retry connection behavior is preserved.

Result: 10 real SQLite proof tests/42 named cases pass under `-trimpath -race`; the full engine suite passes34 tests/75 named cases, including actual SQLite readback with auth/custody/mutation/delivery fakes. Existing queue transaction13/31 and four selected fake-table probe-limit cases pass. `go vet` for both changed packages and SQL guard pass. The broader queue auto-merge failure remains the independently reproduced canonical-base failure in pass1; no full-suite green or PostgreSQL qualification is claimed. No native/controller/target operation or installation occurred.

Verification also exposed an in-place registry alias in the earlier source candidate: copying Evidence by value retained shared registration backing storage. The engine now pins its own registration snapshot and gives Store a separate copy, preserving nil versus verified-empty. In-place adapter changes at each lease boundary and coordinated Store/raw-lease mutation fail closed; returned partial leases are released on Acquire failure. These correct the existing task01 stable-proof/lease-lifetime contract, without changing the required native coverage or granting a substitute lease.
