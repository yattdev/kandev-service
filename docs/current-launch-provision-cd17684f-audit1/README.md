# Current-launch provision: escalation 1 source refinement

Broker cd17684f-c5d1-4f1e-af33-15125581dfd3; dedup
current-launch-export-retained-root-provision-lease-01ac-20261113.
Parent 39107831 remains historical. This addendum preserves the initial packet
and replaces its proposed live-class/retention-loop bootstrap with a versioned
registrar bridge and bounded per-live-lease expiry timers. It is source work,
not an activated capability or an Ansible admission.

The new bridge retains the SAME original registrar, lock, epoch, registrations
and kernel handles. Genuine initial issue still uses its existing bind/verify
with the broker's real socket peer and SO_PEERPIDFD; there is no numeric-PID
fallback, copied identity/environment or registration mint/renewal. Retained
verification uses the original bound verifier's actual loaded helper namespace,
not newly loaded worker trust helpers. Helper/function drift fails closed. The
normal internal registrar current-owner check stays internal; Support performs
no live metadata lookup and no client can supply query arguments.

Each live lease has a daemon Timer thread, bounded by 32 tickets and canceled
on release/consumption/close. It closes only its own duplicated handles at
expiry. The old registrar retention closure is unchanged. Tests use FakeTimer
and block real Thread.start. These source changes remove the requirement to
patch a live registrar class or replace its collector closure. They do not
solve shared transport-control activation.

The operations candidate adds one closed maintenance route to the existing
broker, wraps unchanged RegisteredLaunches with the bridge and caches its module
and manager on the original registrar under its lock. Byte/scope/worker changes
require explicit reviewed handover; live leases cannot silently migrate. No
worker/guest/client/policy/image/budget change is proposed in this addendum.
The prior worker candidate is historical and is NOT part of this alternative.

No new socket, credential, public consume/writer, SSH command or host execution
operation is added. The server-only provision hook needs a separately reviewed
bounded new-only writer with artifact/target/key pins and durable publication
journal. Unknown effect/cleanup blocks replay and reissue. A lease is not bearer
authority and descriptors never cross the wire.

Actual source execution is this Support /root under the previously recorded
processing intake. Its receipt is retained in intake-reference.json. The service
and Support thread are not an assignment of canonical operator thread01a1c739.
No accepted live activation work order or ETA is established; ETA remains
UNKNOWN. No global work-order/task metadata lookup was performed. This packet
is inert Root evidence and does not provision anything into original01ac's root.

See OPERATOR-TRANSACTION.md for the remaining exact publication predicate and
conditional original-owner acceptance vectors. None is installed today.
