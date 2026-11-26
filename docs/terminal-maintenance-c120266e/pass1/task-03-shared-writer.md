---
id: 03
title: Exact ordinary FIFO reservation and shared-writer domain transaction
status: done
wave: 2
depends_on: [01]
plan: plan.md
spec: ../../specs/terminal-wakeup-maintenance/spec.md
parallelism: sequential
---
Escalation c120 pass1 implements a backend-internal transaction seam rather than leaving all reservation guarantees behind a mocked Store. It uses the exact existing queue writer, session admission, immutable incarnation, active-task, transfer, auto-run, edit and send-now guards. It accepts only the exact ordinary head and full dispatch-input hash. It creates the normal durable dispatch claim, deletes just that head and invokes bounded domain SQL in the same transaction. It commits or rolls back together; no stale-row cleanup, dispatch, acknowledgement, forced drain or retry occurs.

The callback receives only reservation metadata and the shared SQL transaction. Fingerprints reject callback changes to the remaining FIFO, claim collection or queue policy. This does not implement native custody, canonical orphan/terminal policy, the durable maintenance-admission fence or a public route. Production use still needs the task02 integration contract.

Verification: 13 real private SQLite tests (31 with named subcases) under `go test -race -run '^TestExactHeadTransaction' ./internal/orchestrator/messagequeue`. Tests prove original-claim/domain commit, domain-error, deferred-commit-error and panic rollback, policy/claim/FIFO preservation, wrong identity/head/hash/position denial, no duplicate consumption, same-writer enforcement, no schema installation, and archive/auto-run/reservation/local-and-durable-editor denial. The domain SQL is a synthetic marker/audit table; this is not actual canonical settlement or owner acceptance.

The seam is intentionally qualified only for the shared sqlite3 writer. Other drivers fail before mutation; PostgreSQL semantics are not claimed.

The added durable-editor case first failed: the legacy SQL text comparison can treat a future non-UTC expiry as expired. The new seam reads that exact lease as a parsed instant and compares absolute times, failing closed on an unreadable or zero parsed row. Explicit-offset future, expired and malformed timestamps are covered without deleting the registration. Only the new seam uses this correction; the existing canonical auto-merge test fails with the same timezone-shaped fixture on the verified upstream base. Its failing full-package result is retained rather than skipped or represented as green.
