# B synthetic media: ownership diagnosis and reserved permission proposal

Incident `TASK-MEDIA-OWNERSHIP-CLEANUP-8505B-20261128`, reviewed Support request
`1f03b6d7-9980-4cf0-a255-af9458dc0a93`. **BLOCKED at the explicitly reserved
directory-permission boundary. No cleanup or permission change is admitted by
this result.** The failed UID65534 helper must not be repeated.

## Exact finding

The original session's user namespace maps only native UID1000 and GID999.
Host UID0 is not mapped and is displayed as the kernel overflow UID65534.
`nobody` in this namespace is therefore not proof of native UID65534 ownership.
The existing helper requested native UID/GID65534; that is a different identity
from the actual native UID0 that owns the generated directory entries.

| Object, relative to exact B fixture | Native UID:GID | Mode |
| --- | --- | --- |
| `media` | `1000:999` | `0700` |
| `media/signatures` | `0:0` | `0755` |
| `media/signatures/2026` | `0:0` | `0755` |
| `media/signatures/2026/11` | `0:0` | `0755` |
| Each of the three recorded PNG files | `0:999` | `0644` |

There are two independent barriers. Native UID65534 cannot search the `0700`
media root. Even a narrower bind of the leaf directory would leave a `0755`
native-root-owned parent without write permission for UID65534 or the original
task's native UID1000. Unlink requires write and search permission on the parent
directory; the files' GID999 does not grant it. Changing only the helper's group,
bind spelling or root-filesystem read-only flag cannot fix this. The exact leaf
currently has neither a POSIX access ACL nor a default ACL.

The daemon's security options contain no rootless or userns-remap option, and
Kandev's UID/GID maps are initial-namespace identity maps. The original source
provider's maps are exactly `1000 1000 1` and `999 999 1`. Both overflow IDs are
65534. No namespace was entered or changed to obtain these observations.

## Public run path and limits of historical evidence

Installed wrapper SHA256 is
`d05643a229d78f6cc724b1bc7a1a82904cd7f29ec40a0c61bd105caaff0bbd41`.
It routes ordinary project Docker to the existing native transport unless the
explicit restricted compatibility mode is selected. It rewrites bind sources
but does not rewrite `--user`, capabilities, security options or namespace flags.
The installed guard requests `--unshare-user`, binds the exact task root and
hides the task parent before the bind; it does not map native root to the task.

A print-only invocation of the installed public wrapper preserves the recorded
helper shape: foreground `run --rm`, UID/GID65534, network none, read-only root,
cap-drop ALL, no-new-privileges, exactly one media bind and `/bin/rm --` with the
three literal PNG paths. Only its bind source changes from `/data/tasks/...` to
`/home/ayattara/.local/share/kandev/tasks/...`. The live `/data` bind inspection
confirms that mapping. No raw host path is offered as an agent command.

The original helper no longer exists. Its complete historical native create
payload, process UID map and exact argv are not retained in the supplied 1091B
receipt. The print-only check qualifies the current public transformation of
the documented shape; it is not a reconstruction or replay of a retained
native create payload. The fixed stderr proves the original attempt returned
Permission denied on all three named paths. No helper was rerun to distinguish
the two independently established DAC barriers.

The named existing base image resolves locally to
`sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b`,
Linux amd64, with Config.User omitted. An initial strict `.Config.User` formatter
reported a missing key; optional map lookup then qualified its omission.
The explicit `--user 65534:65534` is preserved regardless of that image default.
No image was pulled, built or run.

## Source, deployment and caller binding

Both checkouts were inspected. Deployment main starts at
`539ae728dea0aab949236757fe16a6daf8ad11bf`; source remains
`cfd6bdf65ae6f631d7701c105791a099c0325cc3`. The product process launcher passes
its configured arguments/environment to exec; no automatic media ownership
repair exists in the inspected launcher. The deployment guard/wrapper explain
the observed mapping. No upstream-only defect is asserted, no source worktree
was created, and no product/source/index/branch was modified.

| Binding | Value |
| --- | --- |
| Original source task | `186f5591-f7fc-44e5-a41d-79d0373c08c3` |
| Original source session | `9afa34e1-911d-4638-9c84-7d2c833b18fb` |
| Observed original execution | `5ada6472-c5e2-4945-bda2-187e576f2675` |
| Original source provider PID | `2586526` |
| Coordinator task | `f2949187-8689-4b64-a674-93ddd90a03b6` |
| Coordinator session | `1269fed2-9542-4bfc-acf0-f30da5af7596` |
| Exact fixture | `/data/tasks/feature-8505-backend_3u2c5m5u/performcoop/.kandev/fixture-14f-9afa-20261128b` |
| Only candidate cleanup parent | the exact fixture's `media/signatures/2026/11` |
| Engine | `50f0847f-2749-454f-8816-8308350beacc`, `29.10.1` |

No task/session registry, live SQL, private API or provider was queried. Original
native identity was observed only through nonsecret managed process IDs and
UID/GID maps, not substituted or promoted. This is read-only provenance, not a
new broker authorization or role/inventory assertion.

Container remains `8409b870b5ce55ce6e1a74203c0844d15085785a4a30fe944c5088c424983b57`,
image `sha256:9a7b489e428439e090157cb96e482f8e21426ac6f75ae27402dee19fd3b3c8d4`,
started `2026-11-25T20:31:11.237656793Z`, restart count0. Operations remains
`a5de96d68a8359df397261eb2c4a969a894606e1c3238627f1b32ad679e9b824`, including
the separately accepted lifecycle repair. Broker remains `9514b692...`, guard
`73caa9eb...`; full pins are in [observed evidence](observed.json). No installed
code, hotfix binary, guard, wrapper, service or engine resource was changed.

## Preservation qualification

The [fixed-path collector](diagnostic.py.txt) records only named provenance,
file/directory metadata, the original process's maps and public code hashes.
[Its output](observed.json) verifies the immutable manifest and failed receipt
against the supplied full SHA256s, verifies the fixed failed stderr, and checks
the three entries' original device/inode/size/mtime/ctime and exact leaf names.
Those observations are unchanged from the first ownership inspection. No PNG
content was opened or hashed by Support. PNG SHA256s are the original recorded
values, not claimed as a new independent media read. B manifest, logs,
screenshots, failed attempt, all three PNGs and permissions were preserved.

No runtime suite, kernel unlink probe or throwaway Docker helper was run: this
result changes documentation only, and the explicit request reserves all live
cleanup and rights changes. The failed original attempt remains failed.

## Minimal reserved proposal

The missing authority is the filesystem maintainer authorized to change write
rights on the **one pinned native-UID0-owned leaf directory**, not a different
caller, group selection, image or broader Coordinator grant. This request
explicitly forbids Support from changing permissions/ownership or using a root
helper, so Support cannot apply that correction under this envelope.

If Root chooses a separate narrowly reviewed maintenance action, the smallest
proposed rights change is a temporary named POSIX access ACL granting the
original task's native UID1000 its existing read/search plus write on only
`media/signatures/2026/11` (observed device64512, inode192417233). Keep native
UID0:GID0 ownership, every file and ancestor permission, and all unrelated ACLs
unchanged. There are currently no ACLs; if that fact or any identity changed,
stop for review. No default ACL or recursive grant is proposed. The maintainer
must hold and recheck the exact directory identity, preserve the original ACL
state, and revoke precisely the temporary entry after the bounded operation.
The ACL mask must not unmask any other principal's permissions.

This is a permission-boundary change requiring its own independent scope and
approval gate. It is **not installed, approved, issued or executable authority**
in this result. No root command is supplied. Root must first decide whether
that exact temporary directory right is acceptable and route it to the existing
reviewed filesystem maintenance owner; Root's guarded Coordinator identity
alone cannot confer native-root filesystem rights.

For future fixtures, keeping generated media owned by the original task's
native UID1000/GID999 from creation can avoid this boundary. That requires
separate application image/entrypoint qualification and any applicable Human
source/push approval; no product change or new fixture is authorized here.

## One conditional original9afa acceptance/cleanup procedure

**NOT_ADMITTED until the exact rights proposal is independently approved and
applied. No command may be run now.** After that gate, Root may bind one
foreground invocation in the unchanged original9afa task/session, native
UID1000/GID999, with a hard 15-second budget. Use the existing guarded filesystem
path directly: no Docker/helper, UID change, namespace entry, environment
override, host command, capability or provider action.

1. Require the exact actor and fixed task/fixture binding above. Open and hold
   the fixture and leaf through directory descriptors with no symlink traversal.
   Require an independently established exclusive no-writer window from the
   owner and Root. Descriptor anchoring alone does not make stat+unlink an
   atomic inode compare-and-delete; absent that custody, stop before effects.
2. Verify the manifest's 12071B/f86cc186... and failed receipt's
   1091B/da3d95d6... full hashes from [observed.json](observed.json). Require the
   pinned leaf, exactly the three names in that receipt, regular nonsymlink
   single-link files, the original inode/size and **all three complete recorded
   file SHA256s** before deleting anything. A task-visible65534 owner must not
   be reinterpreted as a native credential. Require effective parent write and
   search permission from the separately approved ACL, not an attempted unlink
   as a probe. Any preflight mismatch means zero unlinks.
3. Unlink each of the three literal basenames once, relative to that held leaf
   descriptor. No glob, recursion, directory removal, chmod/chown/setfacl,
   rename, alternate target, permission fallback or retry is permitted. On a
   failure or deadline, stop and report the exact completed subset and failure;
   never replay the whole operation or claim rollback of a successful unlink.
4. Require exactly three successful unlinks and absence of those same three
   names. Recheck the untouched manifest and failed receipt hashes. Emit only a
   bounded stdout receipt; do not update B manifest/logs/screenshots or the old
   failed receipt. Leave all directories and everything else untouched. The
   separately authorized maintainer then revokes only the temporary directory
   ACL and verifies the original rights/ownership are restored.

The exact allowlist is in [the conditional contract](proposal.json); it contains
no admitted executable command. A denial or unavailable maintenance authority
leaves all three files preserved and this cleanup branch stopped. Product14f,
Human-only source/push and Android5554 queue holds remain unchanged. The normal
reviewed Support final reply carries this result to current Root1269.
