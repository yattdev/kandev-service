This directory holds the operator's local `registry.json` for isolated test
workers. The registry pins the reviewed runner image ID and manifest hash.
`Dockerfile.local` installs it read-only; without it workers remain disabled.

Do not put credentials, source snapshots or results here. They are not policy.
