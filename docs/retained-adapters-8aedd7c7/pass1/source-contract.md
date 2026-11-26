# N384 queue-side no-reservation source component

Request 8aedd7c7-539e-43af-ae04-6f34afefd1df, escalation pass 1. This adds actual SQLite queue-side infrastructure; it does not activate or register a maintenance operation. The original compaction is already completed. Unknown original-entry linkage never permits another reservation, delivery or compaction.

## Contract

`messagequeue.Service.WithQueueMaintenanceTransaction` requires the exact queue writer, a current task/session/incarnation and a canonical operation UUID with request/binding hashes. Future callers must authenticate the unchanged principal, derive these hashes from real prepared evidence and hold genuine original-controller custody. Passing hashes does not supply that authority. No HTTP/MCP/tool route invokes this method.

The existing service admission gate, repository lock and single SQLite writer serialize a bounded synchronous domain callback. That trusted callback must not commit/roll back, change schema, edit the journal or perform external I/O; this seam is not an arbitrary-SQL sandbox. No FIFO entry is reserved. An immutable operation row and its session fence commit with the callback or both roll back. The before/after digest covers original queue rows, dispatch claims, Send Now claims, managed-input receipts and queue policy. For new operations the original task/session/incarnation is checked again after the callback. Update, delete and replacement-insert triggers protect the journal, and readback verifies both indexed identity and encoded selection. Repeated UUIDs return matching immutable history before current-owner revalidation, without callback or dispatch authority; altered bindings or a competing operation for the same session fail closed. An ambiguous commit is not retry permission.

The operation row is an immutable identity audit, not a canonical workflow/full-settlement receipt or a mutable phase journal. There is deliberately no release/expiry/dispatch API. A future reviewed disposition must justify release without deleting history. Do not install this component as a complete terminal Store.

## Production queue integration and limits

The shared `lockSessionTxIn` checks the fence, covering ordinary queue admission/mutation, external task-owned transaction insertion, managed inputs and queue claim mutations. Startup dispatch and Send Now enumeration omits fenced sessions without deleting their claims. Legacy attempt-ID migration also leaves those rows untouched. A stale enumerated claim cannot be mutated after a fence commits; the typed fence error is conservative and can still abort startup. Unrelated sessions present in a stable startup enumeration remain visible.

Static task lifecycle helpers intentionally work before the optional queue store initializes. A missing maintenance table means no maintenance fence for that legacy composition; other SQL errors propagate. The maintenance writer itself requires the table and fails on absence. The existing required-store descriptor includes the new table after initialization. This is not protection against a database administrator dropping schema.

SQLite schema replay retains fences and triggers. PostgreSQL gets the portable empty table through the existing schema owner, but the maintenance writer rejects non-SQLite drivers. PostgreSQL maintenance immutability and concurrency are not qualified here.

Direct prompt/turn creation, conversation receipts, canonical workflow settlement and controller admissions do not all enter this queue guard. Startup canonical recovery-block writes are also outside this component. Consequently this is a **queue-side** fence, not the requested complete normal-intake/startup admission fence. No source review or fixture result establishes complete custody for the retained execution.

## Required remaining mechanism

A genuine producer needs complete versioned registration coverage from execution admission, and an original-controller lease that coherently prevents changes in prompt, cancellation/reset/route and foreground/background registration ownership. Runtime binding leases and legacy workload snapshots cannot supply it. A producer compiled for future controllers cannot retroactively attest unknown old-execution history. No new observer, actor replacement or teardown admission method is a preserving substitute.

The production terminal Store must derive lawful causal instruction/workflow history, join canonical settlement and an append-only phase journal with the complete admission fence, and run independent canonical readback. For this incident, reconciliation must link the already-completed compaction without dispatch. Missing linkage stays unknown. This component writes no canonical terminal/workflow proof and exposes no live preparation or acceptance command.

Before any exposure, independently qualify those remaining paths, obtain matching deployed-core/controller source and build provenance, and resolve the retained-birth activation incompatibility. Retain all Python image/capture/history/volume/lifecycle repairs. A Python module swap cannot activate these Go changes. A future rollback must preserve durable fences and history; reverting code that does not understand an existing fence is unsafe. No live installation, build for replacement, rollback or restart is authorized by this source work.
