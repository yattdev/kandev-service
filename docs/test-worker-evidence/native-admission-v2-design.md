> Historical proposal, superseded by native-admission-v3.md. The implemented
> version handles the official service-owned backend through exact content and
> read-only custody, and uses explicit generation-3 protocol/receipt/cache fences.

# Local native Testcontainers admission v2

Status: proposed local trust mechanism, not installed or activated. Core patching
is excluded. Existing upstream backend and agentctl binaries stay unchanged.

## Existing evidence and source of the regression

The local v1 registrar conflated Git worktree metadata with execution CWD and
used a session inventory ID as the execution ID. Upstream already stores
original_workspace_path and the session/environment workspace paths, and exports
KANDEV_INSTANCE_ID, KANDEV_TASK_ID and KANDEV_SESSION_ID on its native process.
The source correction uses those existing records and the actual
agent_execution_id, with exact canonical path/inode checks.

A root-owned outer bwrap process is a direct child of the installed standalone
agentctl controller. It remains outside the task's mount/user namespaces. Its
nonsecret launch IDs, executable inode, PID/start, namespace identities and CWD
can be compared without reading private source or changing a provider. A
caller-controlled environment or shared UID alone does not establish identity.

## Separate first-binding acceptance

An existing unregistered process does not prove its original session incarnation
or environment generation from those exported IDs alone. Do not automatically
bind it to current database values. An independently reviewed, explicit operator
acceptance must pin the exact current task/workspace/session/incarnation,
environment/generation, actual execution ID, controller and outer-process
PID/start, namespaces, canonical root/workspace device/inode, current policy and
control revision, and bounded expiry. The record is root-owned, bounded and
read-only inside the worker ledger hidden from guarded agents. Native requests
cannot create, update or refresh it. A mismatch or unknown state denies access.
Initially only the existing INATrace MAIN is eligible for operator acceptance;
no other workspace receives an implicit grant. No public credential is issued.

## Delivery without provider or broker restart

The existing broker verifies the task HMAC before loading its root-owned
ordinary-operations plugin on every request. The local client preserves the
public docker kandev testcontainers CLI and uses a reserved versioned transport
operation to that plugin. The plugin derives real SO_PEERCRED from the actual
Unix stream socket, never from request fields.

A cached narrow adapter uses the existing worker service's runner, supervisor
lock, quota ledger, recovery flag, policy and retention. It starts no second
service and changes no existing object's class or executable function globals.
All operations share the original resource admission lock and exact cleanup.
The new adapter independently verifies the accepted kernel/process identity and
current backend metadata for every operation and during a run. Existing v1
requests remain unchanged and fail closed. Fresh launches after a normal future
deployment use the corrected standard pre-sandbox registrar.

Only the tracked root-owned worker/client/operations scripts are installed. The
existing listening socket, MAIN process, conversation, pending FIFO, session
incarnation and assignments are preserved. No SQL writes, lifecycle request,
raw signal, credential extraction/minting, private-source export or cleanup is
part of installation. Core binaries and runner image/policy remain unchanged.

## Acceptance requirements

Offline fixtures deny network/live dispatch and exercise valid root-only launch,
wrong/duplicate/missing IDs, stale execution/incarnation/generation/acceptance,
foreign namespaces/resources, executable/PID reuse, symlink/root replacement,
policy/control changes, concurrent first use, shared quotas, revocation and
unknown completion. The existing public MySQL/Ryuk worker qualification is
retained because runner/policy are unchanged. Structural operator checks prove
only installation/binding, never impersonate the native caller. The existing
owner must perform its own one-shot native probe, then the exact dirty candidate
and unchanged real-MySQL Maven tests. Report those states separately.
