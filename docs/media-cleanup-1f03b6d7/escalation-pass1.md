# Escalation pass 1: authority and supported-route audit

Incident `TASK-MEDIA-OWNERSHIP-CLEANUP-8505B-20261128`, broker request
`1f03b6d7-9980-4cf0-a255-af9458dc0a93`. **BLOCKED: Root disposition of the exact
directory-rights proposal is still required.** No target diagnostic, helper,
provider or cleanup operation was repeated in this pass.

## Host authority was available and used

The prior pass used reviewed host Docker diagnostics successfully. It inspected
the actual installed public wrapper/guard, the exact `/data` bind, native
ownership, original9afa UID/GID maps, fixed incident provenance and named local
image metadata. The sandbox escalation mechanism was available and approved
those reads. No automatic approval rejection is the blocker, and no agent-facing
Docker/socket restriction was incorrectly applied to those Support diagnostics.

The separate explicit constraint is:

> Support must not delete/change files, ownership/permissions

The request also directs:

> If a permission boundary change is actually required, return the minimal
> reviewed proposal and stop before unqualified activation. Root will decide
> within existing scope; do not ask for blanket new privileges.

The reviewed host execution mechanism can lift an execution sandbox restriction;
it cannot itself override those limits on the requested operation. Submitting a
root helper, permission change or privileged remount for automatic execution
review would therefore not be an authorized repair attempt under this envelope.
The original diagnostic evidence remains in [observed.json](observed.json);
this pass makes no new live freshness or owner-acceptance claim.

## Both checkouts and supported maintenance mechanisms

Deployment remains on main at `da6a033129e2d73a22bce91ed7c28b3ecaba17df` at
the start of this pass. Product source remains
`cfd6bdf65ae6f631d7701c105791a099c0325cc3`. Both still contain the same unrelated
tracked user modifications. No clean source worktree, source edit, index change
or branch operation was required. No upstream-only classification is made.

The deployment operations/broker/guard/support code was inspected for cleanup,
unlink, ACL, user-namespace and permission maintenance. Supported artifact/temp
unlink operations have their own exact artifact scopes; they are not a generic
task-media writer. Existing retained-volume preservation has its separate
privileged, read-only helper contract and cannot be repurposed to mutate this
fixture. The support worker's automatic blocked escalation is the active review
mechanism, not an ACL-grant API. No separate filesystem permission-grant tool
was found among available tools. The inspected product backend and scripts have
no generated-media ACL/idmapped-mount repair implementation.

These are findings about the inspected supported paths, not a claim that no
possible external maintainer implementation exists. This audit did not search
other tasks, credentials, private registries or retained customer resources.

## Alternatives checked against the established permission facts

| Route | Why it does not meet this request without another boundary decision |
| --- | --- |
| Repeat UID65534 helper with the original media bind | Media root0700/native UID1000 blocks traversal; native UID0 leaf0755 also lacks helper write permission. |
| Narrow the bind to the exact leaf | Removes the ancestor traversal barrier, but still gives UID65534 no write permission on the UID0-owned leaf. |
| Use original native UID1000 directly | Preserves the source actor, but leaf0755 has no owner/group/other write permission for that actor and no access ACL. |
| Select GID999 or another nonroot group | File group ownership is not parent-directory unlink authority; the parent has no applicable group write permission. |
| Change bind spelling, image default user or rootfs read-only flag | The wrapper already preserves explicit UID65534 and maps the correct bind; none changes native ownership or parent write rights. |
| Bind individual PNGs instead of their parent | A mounted file is not authority to unlink its backing directory entry; deleting the mount point is not the requested operation. |
| Add capabilities, native root or a privileged/idmapped mount service | Changes credential/capability/mount authority; not an existing least-privilege invocation authorized here. |
| Relocate/quarantine the root-owned subtree from its UID1000-owned ancestor | Does not remove the three backing file entries and changes target directory state outside the requested three-file cleanup. |
| Temporary ACL on the exact pinned leaf | Addresses the actual missing parent right, but explicitly changes permissions and therefore needs Root's separately reviewed decision before activation. |

The blocker is not a missing command-line spelling or a broker rejection that
can be safely relaxed. Skipping a broker check also would not supply the kernel
directory right. Task-visible overflow65534 is not an alternate native owner
credential and must not be converted into one by caller/environment substitution.

## Exact disposition needed; one conditional procedure retained

The smallest next action is **Root's decision on the existing [proposal](proposal.json)**:
a separately reviewed temporary named ACL for native UID1000 on only the
UID0:GID0 directory at the exact B fixture's `media/signatures/2026/11`, observed
device64512/inode192417233, with no default/recursive ACL, ownership change or
other path grant. The separately authorized filesystem maintenance owner must
pin the object, preserve/revoke the precise ACL state and avoid unmasking other
principals. Neither Root nor this result is silently promoted to native root.

This is not a request for blanket privileges or for the human to relay a message.
Root may accept/reject that exact proposal through the normal reviewed Support
channel. A separate request that explicitly dispositions this one permission
change would define the new maintenance scope; the current repeated envelope
does not authorize it. If Root rejects the rights change, the three-file cleanup
remains stopped and the original failed attempt remains the result.

The single conditional original9afa procedure in [README.md](README.md) is
unchanged: after that gate and an exclusive no-writer window, one foreground
native UID1000/GID999 invocation, 15-second deadline, all three full hashes and
fixed provenance verified before any unlink, only three literal basenames via
held directory descriptors, no recursive/directory/permission operation and no
retry. A partial failure must report its exact completed subset. There is no
executable or admitted cleanup command in this result.

No file, ACL, ownership, installed code, runtime, source, session, queue or Docker
resource was changed by this pass. No PNG content was read. Only this escalation
audit and its local consistency receipt are added to the deployment repository.
Prior device/inode/time and provenance-hash observations remain historical
read-only evidence, not newly polled measurements. Normal Support final delivery
returns the pushed audit to current Root1269.
