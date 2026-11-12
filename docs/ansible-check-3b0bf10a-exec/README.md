# Executable check admission — escalation 1

The first pass unnecessarily made complete deployment data a prerequisite for
the exact read-only Ansible command. This pass removes that gate in a separate
execution entry. The earlier inactive capability and its evidence stay intact.

The execution entry accepts only the eight pinned current vectors. It supplies
no extra-vars, private profile data or legacy group/host variables. Missing data
is an actual Ansible input failure, not EXIT64 or successful host validation.
It never invents values or credentials. The informational ingress requirements
also include `coup_domain_name`, omitted by the first requirements extractor.

Implicit fact gathering is disabled with `gathering=explicit` and a synthesized
`ANSIBLE_GATHERING=explicit`; plays explicitly requesting facts are rejected.
This prevents remote local-fact scripts from running implicitly in check mode.
All external plugin paths point to a verified empty private directory, while
core builtins remain available. The exported pinned public config and iterator
sources establish these semantics. No Ansible engine or hosts ran in Support.

Each invocation freshly verifies the prior guard/policy, original closed runtime,
selected source/index/HEADs, isolated view, inventory, configuration and empty
plugin directories. It enforces check-mode safety independently of any expected
early missing-input assertion. The exact underlying engine command has only
the fixed inventory, target, pinned absolute playbook and `--check`; there is
no profile read, caller flag enabling extra data or argv replacement.

The existing fixed host keys and existing SSH identity reference are preserved.
Key contents are not copied or disclosed. Actual native key readability, server
authentication, become and private remote-reference availability remain owner
outcomes. Missing native identity readability is an explicit precondition error.
No namespace equivalence or historical attestation is inferred.

After Root's handoff, SAME original MAIN uses this new public entry from its
registered `inno-staging` directory:

```sh
../.support-ansible-check-exec-af32a1d0-3b0bf10a/bin/ansible-playbook --contract
../.support-ansible-check-exec-af32a1d0-3b0bf10a/bin/ansible-playbook -i inventory -l staging10 coup-docker-staging.yml --check
```

The other staging names are `inatrace-backend-staging.yml`,
`inatrace-frontend-staging.yml` and `inatrace-ingress-staging.yml`. From registered
`inno-prod`, use the matching `-prod.yml` names and exact limit `prod17`, subject
to Root's existing bounded grants. No repeated Human consent is requested.

Only confirmed `installation.json` plus independent byte readback establishes
actual new-entry provision. A foreign-caller rejection proves a loaded entry,
not original-MAIN acceptance. Actual checks are original MAIN's responsibility.
No source/test result establishes host success or deployment readiness.

Every native check creates a new private run journal. A finite1800s timeout,
uncertain dispatch or custody drift preserves requested/unknown evidence and
does not authorize replay. Exact stdout/stderr and Ansible exit remain caller
observations. No global cleanup, session/queue changes or service lifecycle
actions are introduced. Local fixture cleanup is tested separately.
