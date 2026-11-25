# Support 82ea2d90: Compose registration recipe correction

Request: `82ea2d90-0239-4d77-a84f-eefc7c3048cb`. Result: RESOLVED
for diagnosis and independently qualified supported recipe. No owner operation
or reservation was performed. Captured 2026-11-25.

## Diagnosis and deployed provenance

The documented preflights used standard task Docker access. Since the reviewed
2026-11-12 standard-Docker installation, the deployed wrapper routes ordinary
Compose commands to the standard CLI, while `docker kandev` always goes through
the curated broker. A successful ordinary `config` or empty `ps` consequently
does not establish the broker-owned project claim or model. The bare reservation
then fails at `load_scoped_model`, before network inspection or allocation.
There is no evidence here of a missing registration API or broken allocator.

Both deployment and source checkouts were inspected. This mechanism is owned
by the deployment scripts, not upstream's Go Docker executor. No source-product
edit, worktree creation, binary replacement, installation or activation is
needed. Existing unrelated dirty/untracked files were preserved.

| Component | Observed identity |
| --- | --- |
| Deployment main before correction | `a62d38632b6bf76c57cbeac2ebf0697c31958947` |
| Source checkout HEAD | `cfd6bdf65ae6f631d7701c105791a099c0325cc3` |
| Source canonical remote | `upstream`, `https://github.com/kdlbs/kandev.git` (no new source worktree or fetch required) |
| Running Kandev container, before and after | `8409b870b5ce55ce6e1a74203c0844d15085785a4a30fe944c5088c424983b57` |
| Running image | `sha256:9a7b489e428439e090157cb96e482f8e21426ac6f75ae27402dee19fd3b3c8d4` |
| Container start / restart count | `2026-11-18T16:39:05.618274966Z` / `0` |
| Installed wrapper SHA256 | `d05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41` |
| Installed broker SHA256 | `9514b692d9833fcc64c1978b7553c181c37e84625e645a0ad0521d4b2f298e91` |
| Installed client SHA256 | `fc18ec0fc01645ee8908f026d3e113a729ff815ca008803a1cc4a5d8b3f85133` |
| Installed outer guard SHA256 | `73caa9ebd359e11b1047be861de0ddb2acc456fa166c450407a64af4f840b92f` |

All four installed script hashes match the current deployment checkout.
The wrapper's hash also matches `docs/standard-docker-reviewed.json` and
`docs/standard-docker-result.json`. This is a runtime overlay included by future
image builds; the image ID alone does not describe its installed behavior.
Broker PID 121 started at epoch `1795019945.96`; its script ctime is
`1794518098.562696`, predating that start. The original broker process remains
running. The acceptance below additionally executes those installed script
bytes, independently of that long-running process; it does not claim to have
replayed this owner's request against the live broker.

## Exact caller and project evidence

Read-only live metadata confirms:

- Coordinator `8ace1738-e080-47a8-85f4-f4d2e0f133db` and owner task
  `559695d6-ba34-42d0-b6d0-598a5b46ee0e` share workspace
  `25f53734-5aea-490e-b7ba-d5da6fe821dd`.
- The specified Work session `6b18155e-310e-42ea-81ff-7e82a2fe246d` is RUNNING
  on ready environment `eb21b893-43b2-4858-a2e9-efd48ecc1d30`, with workspace path
  `/data/tasks/8355-impl-menter-le_vmaz2aad`. Another session is waiting for input;
  nothing was repinned or selected on the owner's behalf.
- For `kd_8355_connector346`, both the global broker project claim and the
  task-root model record were absent. Successful ordinary preflights had not
  registered this alias. No claim/model was created by Support.
- The original historical network remains
  `d145e116774881daaf80522c76f937371e159a21cab286b03aaabb0592f3cc98`,
  `task8355-connector-net`, internal, `10.252.83.0/29`, labels `{}`, one attached
  container. It was not adopted, modified or accepted.
- `kd_8355_connector346_default` does not exist. No network was created.

The request's private model hash
`de52b28b4de8f6eb7c8a314fed2fb6efbd752bf7308153270ea3c953f3f0ae33`
and prior rendered hash
`300335d9e73f6c8b52b726864d7c566f3d04baf352e2bbc52dd7e586769f863e`
are caller-supplied evidence, not independently reread task content. Support
did not enter the task's private filesystem or obtain its credentials. No
matching live agent child environment was available during inspection, so
current per-command environment values were not independently observed. The
installed wrapper behavior plus missing model reproduce and explain the
reported failure; do not infer caller acceptance from the synthetic test.

## Corrected recipe for Root's next bound owner operation

Run in the **existing Work session**, retaining its current identity, alias and
model. These commands are supplied for a later owner operation, not executed
by Support:

```sh
test "$KANDEV_AGENT_DOCKER_ROOT" = /data/tasks/8355-impl-menter-le_vmaz2aad
cd "$KANDEV_AGENT_DOCKER_ROOT"
export COMPOSE_PROJECT_NAME=kd_8355_connector346
KANDEV_TASK_DOCKER_ACCESS=restricted docker compose \
  --project-directory "$KANDEV_AGENT_DOCKER_ROOT" \
  -f "$KANDEV_AGENT_DOCKER_ROOT/.kandev/docker-compose.task.yml" config --format json
KANDEV_TASK_DOCKER_ACCESS=restricted docker compose \
  --project-directory "$KANDEV_AGENT_DOCKER_ROOT" \
  -f "$KANDEV_AGENT_DOCKER_ROOT/.kandev/docker-compose.task.yml" ps -a --format json
```

The only routing correction is the documented compatibility setting
`KANDEV_TASK_DOCKER_ACCESS=restricted`. This uses the same `docker` wrapper,
client, task token and broker. The explicit project directory is already part
of the owner's correct preflight and must be kept: otherwise a first `-f` in
`.kandev` would make `.kandev` the claim owner, different from bare reserve's cwd.
The setting narrows Compose to the broker's existing checks; it grants no new
authority. Broker parsing still runs through the outer guard for a real owner.

Root can now bind a finite operation to these exact registration preflights
and, only with fresh explicit reservation authority, the unchanged
`docker kandev network reserve` from the same root and alias. Stop on any denial;
no alternate alias, historical-network adoption, or fallback is implied. Keep
the restricted setting for any later separately authorized Compose lifecycle
commands using this broker recipe. No task container start is included here.

## Verification and activation status

- `python3 tests/test-compose-model-registration.py`: PASS. Source broker,
  synthetic task/model and mocked command boundary; real validation, HMAC,
  ownership and persistence. Wrong token/task/clone and privileged input denied.
- `docker exec -i kandev python3 - --installed < tests/test-compose-model-registration.py`:
  PASS. Installed wrapper, actual client serialization and Unix transport,
  installed broker handler, real installed Compose parsing of a public synthetic
  two-image/no-port/no-bind model. Standard wrapper routing leaves no record;
  restricted config registers it; restricted ps reuses it; the exact model
  lookup used at the start of reservation succeeds.
- The synthetic server uses its own temporary socket, synthetic HMAC key and
  model store. Its renderer runs Compose config directly because there is no
  real task/guard identity in this fixture. The daemon boundary is mocked and
  permits only config replay and an empty ps response. It does not exercise
  the live task guard, host routes, network creation or allocator.
- Both receipts report **zero daemon calls, zero reservation dispatches and
  zero live task operations**. Temporary fixture state is removed automatically.
- `python3 tests/test-agent-docker-broker.py`: PASS, including its 16-test and
  11-test subordinate suites and full broker policy assertions. The first
  sandboxed run was denied Unix socket send permission; the authorized host
  rerun completed successfully. No test was weakened or skipped.
- `git diff --check`: PASS.

Runtime implementation changes: none. Build/install/activation: none required;
the qualified compatibility route is already deployed. Persistent changes:
corrected network-capacity documentation, inert acceptance test, and these
receipts. Full deployment `test.sh` was not run: no image/compose/entrypoint/
installer file changed, and this request excludes task runtime startup.

Finite next action: Root issues the separately bound owner operation above,
with explicit reservation authority if desired. Support performs no retry,
polling, application test run, provider call, or target transmission.
