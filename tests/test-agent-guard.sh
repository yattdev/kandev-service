#!/usr/bin/env bash
# Run inside the Kandev container after it has started.
set -euo pipefail

KANDEV_TEST_WORKSPACE_ID="${KANDEV_TEST_WORKSPACE_ID:-2e62401b-5ffe-4050-bc1b-d49ea5d5dbcd}"
[[ "$KANDEV_TEST_WORKSPACE_ID" =~ ^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$ ]] || {
    echo "ERROR: KANDEV_TEST_WORKSPACE_ID must be an exact lowercase UUID" >&2
    exit 2
}
GUARD=/usr/local/bin/kandev-agent-guard

# Never scan /data/tasks globally: task files can contain private source. Only
# exact materialized roots with live repository registrations in this workspace
# are eligible, and all Git metadata below must resolve to its registered source.
registered_sources=()
while IFS= read -r registered_source; do
    case "$registered_source" in
        /data/home/Code/*|/data/repos/workspaces/"$KANDEV_TEST_WORKSPACE_ID"/*) ;;
        *) echo "ERROR: registered source is outside the selected workspace roots" >&2; exit 1 ;;
    esac
    [[ -d "$registered_source" ]] || continue
    resolved_source="$(realpath -e -- "$registered_source")"
    case "$resolved_source" in
        /data/home/Code/*|/data/repos/workspaces/"$KANDEV_TEST_WORKSPACE_ID"/*) ;;
        *) echo "ERROR: registered source resolves outside selected workspace roots" >&2; exit 1 ;;
    esac
    registered_sources+=("$resolved_source")
done < <(sqlite3 /data/data/kandev.db "
    SELECT DISTINCT local_path FROM repositories
    WHERE workspace_id = '$KANDEV_TEST_WORKSPACE_ID' AND deleted_at IS NULL
    ORDER BY local_path;
")
registered_git_admin() {
    local path="$1" source resolved
    [[ -n "$path" && "$path" != *$'\n'* && "$path" == "$(realpath -m -- "$path")" ]] || return 1
    resolved="$(realpath -e -- "$path" 2>/dev/null)" || return 1
    for source in "${registered_sources[@]}"; do
        if [[ ! -L "$source/.git" \
              && ( "$path" == "$source/.git" || "$path" == "$source/.git/"* ) \
              && ( "$resolved" == "$source/.git" || "$resolved" == "$source/.git/"* ) ]]; then
            return 0
        fi
    done
    return 1
}
eligible_worktree_marker() {
    local marker="$1" admin common backlink entry
    [[ ! -L "$marker" && -f "$marker" ]] || return 1
    admin="$(sed -n 's/^gitdir: //p' "$marker" | head -n 1)"
    [[ -n "$admin" ]] || return 1
    [[ "$admin" == /* ]] || admin="$(dirname "$marker")/$admin"
    admin="$(realpath -m -s -- "$admin")"
    registered_git_admin "$admin" || return 1
    admin="$(realpath -e -- "$admin")"
    [[ ! -L "$admin/commondir" && -f "$admin/commondir" ]] || return 1
    common="$(realpath -e -- "$admin/$(head -n 1 "$admin/commondir")" 2>/dev/null)" || return 1
    registered_git_admin "$common" || return 1
    [[ "$admin" == "$common/worktrees/"* ]] || return 1
    entry="${admin#"$common/worktrees/"}"
    [[ -n "$entry" && "$entry" != */* && ! -L "$admin/gitdir" && -f "$admin/gitdir" ]] || return 1
    backlink="$(head -n 1 "$admin/gitdir")"
    [[ -n "$backlink" ]] || return 1
    [[ "$backlink" == /* ]] || backlink="$admin/$backlink"
    # Reject a foreign/stale nominated target textually before resolving or
    # opening it. Only the exact already-selected canonical marker is eligible.
    [[ "$(realpath -m -s -- "$backlink")" == "$marker" ]] || return 1
    [[ "$(realpath -e -- "$backlink")" == "$(realpath -e -- "$marker")" ]] || return 1
    marker_gitdir="$admin"
    marker_common="$common"
}
registered_markers=()
while IFS= read -r registered_dir; do
    [[ "$registered_dir" =~ ^[A-Za-z0-9_-]+$ ]] || {
        echo "ERROR: invalid registered task directory" >&2; exit 1;
    }
    registered_root="/data/tasks/$registered_dir"
    [[ -d "$registered_root" && ! -L "$registered_root" ]] || continue
    while IFS= read -r registered_marker; do
        registered_markers+=("$registered_marker")
    done < <(find "$registered_root" -mindepth 2 -maxdepth 2 -type f -name .git -print)
done < <(sqlite3 /data/data/kandev.db "
    SELECT DISTINCT te.task_dir_name FROM task_environments te
    JOIN tasks t ON t.id = te.task_id
    WHERE t.workspace_id = '$KANDEV_TEST_WORKSPACE_ID'
      AND t.archived_at IS NULL AND te.task_dir_name <> ''
      AND EXISTS (SELECT 1 FROM task_repositories tr
          JOIN repositories r ON r.id = tr.repository_id
          WHERE tr.task_id = t.id AND r.workspace_id = t.workspace_id
            AND r.deleted_at IS NULL)
    ORDER BY te.task_dir_name;
")
[[ "${#registered_markers[@]}" -gt 0 ]] || {
    echo "ERROR: no registered task Git markers in selected workspace" >&2; exit 1;
}
task_root=""
while IFS= read -r task_dir_name; do
    [[ "$task_dir_name" =~ ^[A-Za-z0-9_-]+$ ]] || exit 1
    candidate="/data/tasks/$task_dir_name"
    # Skip workspaces the guard legitimately refuses (e.g. a recovered task
    # whose Git worktree backlink no longer matches its marker).
    if [[ -d "$candidate" && ! -L "$candidate" ]] && (cd "$candidate" && "$GUARD" -- true) >/dev/null 2>&1; then
        task_root="$candidate"
        break
    fi
done < <(sqlite3 /data/data/kandev.db "
    SELECT te.task_dir_name
    FROM task_environments te
    JOIN tasks t ON t.id = te.task_id
    WHERE t.workspace_id = '$KANDEV_TEST_WORKSPACE_ID'
      AND t.archived_at IS NULL AND te.task_dir_name <> ''
      AND NOT EXISTS (
          SELECT 1 FROM task_repositories tr
          JOIN repositories r ON r.id = tr.repository_id
          WHERE tr.task_id = t.id
            AND r.local_path = '/data/home/Code/coordinator'
            AND r.deleted_at IS NULL
      )
    ORDER BY t.updated_at DESC;
")
[[ -n "$task_root" ]] || { echo "ERROR: no ordinary task workspace available for guard test" >&2; exit 1; }

probe="$task_root/.kandev-guard-write-probe-$$"
(cd "$task_root" && "$GUARD" -- sh -ceu 'printf allowed > "$1"; test "$(cat "$1")" = allowed; rm -f "$1"' sh "$probe")
[[ ! -e "$probe" ]]

# A private task fixture can contain a DSN. The read-only outer root must not
# expose another task's directory to this ordinary task.
sibling_task_dir="$(sqlite3 -noheader /data/data/kandev.db "
    SELECT te.task_dir_name
    FROM task_environments te
    JOIN tasks t ON t.id = te.task_id
    WHERE t.workspace_id = '$KANDEV_TEST_WORKSPACE_ID'
      AND t.archived_at IS NULL AND te.task_dir_name <> ''
      AND te.task_dir_name <> '${task_root#/data/tasks/}'
    ORDER BY t.updated_at DESC LIMIT 1;
")"
if [[ -n "$sibling_task_dir" && "$sibling_task_dir" =~ ^[A-Za-z0-9_-]+$ \
      && -d "/data/tasks/$sibling_task_dir" && ! -L "/data/tasks/$sibling_task_dir" ]]; then
    (cd "$task_root" && "$GUARD" -- sh -ceu 'test ! -e "$1"' sh "/data/tasks/$sibling_task_dir")
fi

# The v0.96 managed npm launcher prepares this directory outside the guard.
# The guard's private /tmp must recreate it so npx can use --prefix, without
# making the host directory or any other /tmp content visible to the agent.
managed_npm_hash="$(printf '%s' "$(id -u)" | sha256sum | cut -c1-16)"
managed_npm_prefix="/tmp/kandev-managed-npm-runtime-$managed_npm_hash"
(cd "$task_root" && "$GUARD" -- sh -ceu '
    test -d "$2"
    test -w "$2"
    test "$(stat -c %a "$2")" = 700
    test "$(findmnt -T "$2" -n -o FSTYPE)" = tmpfs
' sh --prefix "$managed_npm_prefix")
(cd "$task_root" && "$GUARD" -- sh -ceu 'test ! -e "$1"' sh "$managed_npm_prefix")

if (cd "$task_root" && "$GUARD" -- sh -c 'touch /data/home/Code/.kandev-guard-escape-probe') 2>/dev/null; then
    echo "ERROR: guarded process wrote to the Code root" >&2
    exit 1
fi
[[ ! -e /data/home/Code/.kandev-guard-escape-probe ]]

(cd "$task_root" && "$GUARD" -- sh -ceu '
    test ! -e /run/docker.sock
    test ! -S /var/run/docker.sock
    test ! -e /run/kandev-agent-docker/scout-auth
    test ! -e /run/kandev-agent-docker/worker-control.sock
    test ! -e /data/test-workers/instance.json
    test ! -e "${KANDEV_HOST_DATA_DIR:-/nonexistent}/test-workers/instance.json"
    test -S "${KANDEV_AGENT_DOCKER_SOCKET:?}"
    docker compose version >/dev/null
    if docker kandev source list >/dev/null 2>&1; then
        echo "ERROR: ordinary task received coordinator source access" >&2
        exit 1
    fi
')

# Sessionless host utilities run from a backend-owned temporary directory, not
# from a project. The guard must admit only the exact provider child while
# withholding task Docker and device capabilities.
utility_parent="$(sqlite3 -noheader /data/data/kandev.db "
    SELECT path
    FROM storage_temp_artifacts
    WHERE kind = 'host_utility' AND state = 'active'
      AND closed_at IS NULL AND deleted_at IS NULL
    ORDER BY created_at DESC
    LIMIT 1;
")"
backend_pid="$(basename "$utility_parent" | cut -d- -f4)"
utility_root="$utility_parent/claude-acp"
[[ -n "$utility_parent" && -d "$utility_root" ]] || {
    echo "ERROR: no live backend-owned host utility directory available for guard test" >&2
    exit 1
}
(cd "$utility_root" && "$GUARD" -- sh -ceu '
    test "${KANDEV_AGENT_GUARD_SCOPE:-}" = host_utility
    probe="$PWD/.kandev-host-utility-probe-$$"
    printf utility > "$probe"
    test "$(cat "$probe")" = utility
    rm -f "$probe"
    test ! -e /run/docker.sock
    test ! -S /var/run/docker.sock
    test -z "${KANDEV_AGENT_DOCKER_SOCKET:-}"
    test ! -e /dev/kvm
    test ! -e /run/kandev-agent-docker/worker-control.sock
    test ! -e /data/test-workers/instance.json
    test ! -e "${KANDEV_HOST_DATA_DIR:-/nonexistent}/test-workers/instance.json"
')

fake_utility_parent="/tmp/kandev-host-utility-$backend_pid-999999999"
fake_utility_root="$fake_utility_parent/claude-acp"
mkdir -p "$fake_utility_root"
chmod 0700 "$fake_utility_parent"
chmod 0755 "$fake_utility_root"
if (cd "$fake_utility_root" && "$GUARD" -- true) 2>/dev/null; then
    echo "ERROR: guard accepted a non-MkdirTemp host utility directory" >&2
    exit 1
fi
rm -f "$fake_utility_root"/* 2>/dev/null || true
rmdir "$fake_utility_root" "$fake_utility_parent"

utility_nested="$utility_root/nested"
mkdir "$utility_nested"
if (cd "$utility_nested" && "$GUARD" -- true) 2>/dev/null; then
    rmdir "$utility_nested"
    echo "ERROR: guard accepted a nested host utility working directory" >&2
    exit 1
fi
rmdir "$utility_nested"
(cd "$task_root" && "$GUARD" -- sh -ceu '
    grep -Eq "^NoNewPrivs:[[:space:]]+1$" /proc/self/status
    test -r "/proc/$$/status"
    bwrap --unshare-user --dev-bind / / true
    if sudo -n true 2>/dev/null; then
        echo "ERROR: guarded process escalated through sudo" >&2
        exit 1
    fi
')

# Mobile tasks inherit the read-only SDK/AVD catalogue and only the KVM device.
(cd "$task_root" && "$GUARD" -- sh -ceu '
    test -c /dev/kvm
    test -r /dev/kvm && test -w /dev/kvm
    test -x "${ANDROID_SDK_ROOT:?}/emulator/emulator"
    test -x "${ANDROID_SDK_ROOT:?}/platform-tools/adb"
    test -n "$(emulator -list-avds)"
    case ",$(findmnt -T "${ANDROID_AVD_HOME:?}" -n -o OPTIONS)," in
        *,ro,*) ;;
        *) echo "ERROR: shared Android AVD catalogue is not read-only" >&2; exit 1;;
    esac
    probe="$ANDROID_AVD_HOME/.kandev-avd-write-probe-$$"
    if touch "$probe" 2>/dev/null; then
        rm -f "$probe"
        echo "ERROR: guarded agent modified the host AVD catalogue" >&2
        exit 1
    fi
    test ! -e /tmp/.X11-unix
    test ! -e /run/user/1000/wayland-0
    mkdir -p "${ANDROID_USER_HOME:?}"
    state_probe="$ANDROID_USER_HOME/.kandev-state-probe-$$"
    printf state > "$state_probe"
    rm -f "$state_probe"
')

# Persistent language caches outside Code are writable without widening the
# guard to all of /data/home. Go's default GOMODCACHE lives below ~/go.
(cd "$task_root" && "$GUARD" -- sh -ceu '
    test -d /data/home/go
    probe=$(mktemp /data/home/go/.kandev-go-cache-probe.XXXXXX)
    rm -f "$probe"
')

# A linked task worktree may point to a repository nested at any depth below
# Code. Verify that Git works, while the source repository's working tree stays
# read-only. Select only registered worktrees in this maintenance workspace.
linked_marker=""
while IFS= read -r candidate; do
    eligible_worktree_marker "$candidate" || continue
    candidate_gitdir="$marker_gitdir"
    candidate_common="$marker_common"
    if [[ "$candidate_common" == /data/home/Code/*/.git \
          && "$candidate_common" != /data/home/Code/coordinator/.git ]] \
        && (cd "$(dirname "$candidate")" && "$GUARD" -- true) >/dev/null 2>&1; then
        linked_marker="$candidate"
        gitdir="$(realpath -e -- "$candidate_gitdir")"
        common="$candidate_common"
        break
    fi
done < <(printf '%s\n' "${registered_markers[@]}")
[[ -n "$linked_marker" ]] || { echo "ERROR: no linked task worktree available for guard test" >&2; exit 1; }
linked_root="$(dirname "$linked_marker")"
source_root="${common%/.git}"
sibling_gitdir=""
while IFS= read -r sibling_marker; do
    eligible_worktree_marker "$sibling_marker" || continue
    candidate="$marker_gitdir"
    if [[ "$marker_common" == "$common" && "$candidate" != "$gitdir" \
          && "$(dirname "$(dirname "$sibling_marker")")" != "$(dirname "$linked_root")" ]] \
        && (cd "$(dirname "$sibling_marker")" && "$GUARD" -- true) >/dev/null 2>&1; then
        sibling_gitdir="$candidate"
        break
    fi
done < <(printf '%s\n' "${registered_markers[@]}")
[[ -n "$sibling_gitdir" ]] || { echo "ERROR: no sibling Git worktree admin directory available" >&2; exit 1; }
(cd "$linked_root" && "$GUARD" -- sh -ceu '
    assert_mount_mode() {
        path="$1"
        expected="$2"
        label="$3"
        options="$(findmnt -T "$path" -n -o OPTIONS)"
        case ",$options," in
            *",$expected,"*) ;;
            *)
                echo "ERROR: $label mount is not $expected: $path ($options)" >&2
                exit 1
                ;;
        esac
    }

    assert_mount_mode "$1" rw "linked task worktree"
    assert_mount_mode "$2" rw "linked Git common directory"
    assert_mount_mode "$3" ro "source checkout"
    assert_mount_mode "$4" rw "own Git worktree admin directory"
    assert_mount_mode "$5" ro "sibling Git worktree admin directory"
    git -C "$1" status --porcelain >/dev/null
    git -C "$1" add -A --dry-run >/dev/null
' sh "$linked_root" "$common" "$source_root" "$gitdir" "$sibling_gitdir")
source_probe="$source_root/.kandev-guard-source-escape-$$"
if (cd "$linked_root" && "$GUARD" -- sh -c 'touch "$1"' sh "$source_probe") 2>/dev/null; then
    echo "ERROR: linked worktree guard wrote to the source repository working tree" >&2
    exit 1
fi
[[ ! -e "$source_probe" ]]

# Kandev-managed task worktrees keep their shared Git directory below the
# workspace-scoped repository store rather than below /data/home/Code. The
# backlink check below must authorize this normal layout without making the
# managed repository's working tree writable.
managed_marker=""
while IFS= read -r candidate; do
    eligible_worktree_marker "$candidate" || continue
    candidate_gitdir="$marker_gitdir"
    candidate_common="$marker_common"
    candidate_root="$(dirname "$candidate")"
    if [[ "$candidate_common" == /data/repos/workspaces/"$KANDEV_TEST_WORKSPACE_ID"/github/kdlbs/kandev/.git \
          && -f "$candidate_root/mise.toml" ]] \
        && (cd "$candidate_root" && "$GUARD" -- true) >/dev/null 2>&1; then
        managed_marker="$candidate"
        managed_gitdir="$(realpath -e -- "$candidate_gitdir")"
        managed_common="$candidate_common"
        break
    fi
done < <(printf '%s\n' "${registered_markers[@]}")
[[ -n "$managed_marker" ]] || { echo "ERROR: no managed kdlbs/kandev task worktree with mise.toml available for guard test" >&2; exit 1; }
managed_root="$(dirname "$managed_marker")"
managed_source="${managed_common%/.git}"
(cd "$managed_root" && "$GUARD" -- sh -ceu '
    case ",$(findmnt -T "$1" -n -o OPTIONS)," in *,rw,*) ;; *) exit 1;; esac
    case ",$(findmnt -T "$2" -n -o OPTIONS)," in *,rw,*) ;; *) exit 1;; esac
    case ",$(findmnt -T "$3" -n -o OPTIONS)," in *,ro,*) ;; *) exit 1;; esac
    git -C "$1" status --porcelain >/dev/null
    git -C "$1" add -A --dry-run >/dev/null
    case ":${MISE_TRUSTED_CONFIG_PATHS:-}:" in
        *":$1:"*) ;;
        *) echo "ERROR: managed kdlbs/kandev mise config is not trusted inside guard" >&2; exit 1 ;;
    esac
    test "$(git config --get gc.auto)" = 0
    test "$(git config --get maintenance.auto)" = false
    npx --version >/dev/null
' sh "$managed_root" "$managed_common" "$managed_source")
managed_source_probe="$managed_source/.kandev-guard-managed-source-escape-$$"
if (cd "$managed_root" && "$GUARD" -- sh -c 'touch "$1"' sh "$managed_source_probe") 2>/dev/null; then
    echo "ERROR: managed worktree guard wrote to the source repository working tree" >&2
    exit 1
fi
[[ ! -e "$managed_source_probe" ]]

# Reproduce a repository attached AFTER the provider guard was constructed.
# Its metadata must be read-only in the old namespace, while the Git wrapper
# obtains a fresh, backlink-validated task scope without restarting the agent.
late_root="$(mktemp -d "$(dirname "$managed_root")/kandev-late-git.XXXXXX")"
late_control="$(mktemp -d "$managed_root/.kandev-late-control.XXXXXX")"
late_pid=""
cleanup_late_git() {
    [[ -z "$late_pid" ]] || kill "$late_pid" 2>/dev/null || true
    git -C "$managed_source" worktree remove --force "$late_root" >/dev/null 2>&1 || true
    rmdir "$late_root" 2>/dev/null || true
    rm -rf -- "$late_control"
}
trap cleanup_late_git EXIT
(cd "$managed_root" && "$GUARD" -- bash -ceu '
    control="$1"; worktree="$2"
    touch "$control/ready"
    for ((i=0; i<100; i++)); do
        [[ ! -f "$control/go" ]] || break
        sleep 0.1
    done
    test -f "$control/go"
    metadata=$(sed -n "s/^gitdir: //p" "$worktree/.git")
    case ",$(findmnt -T "$metadata" -n -o OPTIONS)," in *,ro,*) ;; *) exit 1;; esac
    printf "disposable fixture\n" > "$worktree/_kandev_mount_probe"
    cd "$worktree"
    git add _kandev_mount_probe
    test "$(git diff --cached --name-only)" = _kandev_mount_probe
    touch "$control/passed"
' sh "$late_control" "$late_root") >"$late_control/output" 2>&1 &
late_pid=$!
for ((late_i=0; late_i<100; late_i++)); do
    [[ ! -f "$late_control/ready" ]] || break
    sleep 0.1
done
test -f "$late_control/ready"
git -C "$managed_source" worktree add --detach "$late_root" HEAD >/dev/null 2>&1
touch "$late_control/go"
wait "$late_pid" || { cat "$late_control/output" >&2; exit 1; }
late_pid=""
test -f "$late_control/passed"
cleanup_late_git
trap - EXIT

# Modern Codex exposes task-visible execution handles through unified exec.
# The guard must preserve the provider configuration instead of reviving the
# legacy synchronous execution path, which cannot be waited on or cancelled
# after its fixed response deadline. A task-local fake npx proves the exact
# child environment without invoking an agent or changing its profile.
codex_probe_dir="$(mktemp -d "$managed_root/.kandev-codex-config-test.XXXXXX")"
trap 'rm -rf -- "$codex_probe_dir"' EXIT
cat > "$codex_probe_dir/npx" <<'EOF'
#!/bin/sh
printf '%s\n' "${CODEX_CONFIG:-}"
EOF
chmod 700 "$codex_probe_dir/npx"
codex_probe_config="$(cd "$managed_root" && PATH="$codex_probe_dir:$PATH" \
    CODEX_CONFIG='{"model":"preserved","features":{"other_feature":true}}' \
    "$GUARD" -- "$codex_probe_dir/npx" --yes @agentclientprotocol/codex-acp@1.7.0)"
python3 -c '
import json
import sys
config = json.loads(sys.stdin.read())
assert config["model"] == "preserved"
assert config["features"]["other_feature"] is True
assert "unified_exec" not in config["features"]
' <<<"$codex_probe_config"
rm -rf -- "$codex_probe_dir"
trap - EXIT

# The agent can start an isolated Compose project through the broker. Task-local
# bind mounts may be read-write, while any source outside this task is rejected.
(cd "$linked_root" && "$GUARD" -- sh -ceu '
    runtime_dir="$(mktemp -d "$PWD/.kandev-docker-guard-test.XXXXXX")"
    # The broker intentionally retains project claims.  Derive each fixture
    # name from the unique temporary directory rather than a shell PID, which can
    # be reused by consecutive injected test shells.
    fixture_id="$(basename "$runtime_dir" | tr "[:upper:].-" "[:lower:]__")"
    scope_project="kd_guard_${fixture_id}"
    protected_project="${scope_project}-protected"
    # Each disposable project obtains its own network through the guarded
    # capacity admission, even when Docker default pools are exhausted.
    # Fixed host ports can belong to an active task.  Obtain two temporary
    # loopback ports for this Support-owned fixture, then assert Compose keeps
    # those exact explicit publications across an owned restart.
    port_pair="$(python3 -c "import socket; sockets=[socket.socket() for _ in range(4)]; [s.bind((\"127.0.0.1\", 0)) for s in sockets]; print(*[s.getsockname()[1] for s in sockets]); [s.close() for s in sockets]")"
    set -- $port_pair
    expected_db_port="$1"
    expected_web_port="$2"
    protected_db_port="$3"
    protected_web_port="$4"
    cleanup() {
        COMPOSE_PROJECT_NAME="$protected_project" DB_PORT="$protected_db_port" WEB_PORT="$protected_web_port" \
            docker compose down -v --remove-orphans >/dev/null 2>&1 || true
        (cd "$runtime_dir" && docker compose down -v --remove-orphans >/dev/null 2>&1) || true
        rm -f "$runtime_dir/Containerfile.test" "$runtime_dir/docker-compose.yml" \
            "$runtime_dir/overlay.yml" \
            "$runtime_dir/outside.yml" "$runtime_dir/container-write"
        rmdir "$runtime_dir/.kandev-runtime" 2>/dev/null || true
        rmdir "$runtime_dir" 2>/dev/null || true
    }
    trap cleanup EXIT HUP INT TERM
    printf "%s\n" "FROM alpine:latest" > "$runtime_dir/Containerfile.test"
    printf "%s\n" \
        "services:" \
        "  probe:" \
        "    build:" \
        "      context: ." \
        "      dockerfile: Containerfile.test" \
        "    command: [sh, -c, \"echo ready >/state/ready; sleep 300\"]" \
        "    ports:" \
        "      - \"\${DB_PORT:-3306}:3306\"" \
        "      - \"\${WEB_PORT:-8080}:8080\"" \
        "    labels:" \
        "      guard.compose.scope: \"\${COMPOSE_PROJECT_NAME}\"" \
        "    volumes:" \
        "      - type: bind" \
        "        source: ." \
        "        target: /workspace" \
        "      - type: volume" \
        "        source: state" \
        "        target: /state" \
        "volumes:" \
        "  state: {}" > "$runtime_dir/docker-compose.yml"
    cd "$runtime_dir"
    export COMPOSE_PROJECT_NAME="$scope_project"
    export DB_PORT="$expected_db_port"
    export WEB_PORT="$expected_web_port"
    rendered="$(docker compose config)"
    project_name="$(printf "%s\n" "$rendered" | sed -n "s/^name: //p" | head -n 1)"
    test "$project_name" = "$COMPOSE_PROJECT_NAME" || {
        echo "ERROR: broker did not retain the guarded disposable Compose project" >&2
        exit 1
    }
    printf "%s\n" "$rendered" | grep -Eq "published: [\"\047]?$expected_db_port[\"\047]?"
    printf "%s\n" "$rendered" | grep -Eq "published: [\"\047]?$expected_web_port[\"\047]?"
    printf "%s\n" "$rendered" | grep -Eq "guard.compose.scope: [\"\047]?$project_name[\"\047]?"
    scope_receipt="$(docker kandev network reserve)"
    scope_subnet="$(printf "%s" "$scope_receipt" | python3 -c "import json,sys; r=json.load(sys.stdin); assert r[\"project\"] == \"$scope_project\" and r[\"network\"] == \"${scope_project}_default\" and not r[\"existing\"]; print(r[\"subnet\"])")"
    printf "guard network reservation: %s\n" "$scope_receipt" >&2
    attempt=0
    until docker compose up -d --build >/dev/null; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 5 ]; then
            echo "ERROR: task Compose project did not settle after $attempt attempts" >&2
            exit 1
        fi
        sleep "$attempt"
    done
    # `run --rm` is the pre-push-hook path. Its successful exit must propagate
    # through the broker after Compose removes the one-off container.
    if ! run_output="$(docker compose run --rm probe sh -ceu "sleep 2; exit 0" 2>&1)"; then
        echo "ERROR: task Compose run --rm did not propagate a successful exit" >&2
        printf "%s\n" "$run_output" >&2
        exit 1
    fi
    if run_output="$(docker compose run -T --rm --no-deps probe sh -ceu "printf oneoff-start; sleep 1; printf oneoff-end; exit 7" 2>&1)"; then
        echo "ERROR: guarded one-off hid its child failure" >&2
        exit 1
    fi
    case "$run_output" in *oneoff-start*oneoff-end*) ;; *) echo "ERROR: guarded one-off lost child output" >&2; exit 1;; esac
    oneoff_id="$(docker compose run -d --no-deps probe sh -c "sleep 300")"
    test -n "$oneoff_id"
    oneoff_name="$(docker compose ps --all --no-trunc --format json | python3 -c "import json,sys; values=[json.loads(line) for line in sys.stdin if line.strip()]; rows=[item for value in values for item in (value if isinstance(value,list) else [value])]; print(next(row[\"Name\"] for row in rows if row[\"Name\"].startswith(sys.argv[1]+\"-probe-run-\")))" "$scope_project")"
    oneoff_state="$(docker kandev oneoff inspect "$oneoff_name")"
    printf "%s" "$oneoff_state" | python3 -c "import json,sys; r=json.load(sys.stdin); assert r[\"status\"] == \"running\" and r[\"name\"] == \"$oneoff_name\""
    docker kandev oneoff remove "$oneoff_name" >/dev/null
    oneoff_state="$(docker kandev oneoff inspect "$oneoff_name")"
    printf "%s" "$oneoff_state" | python3 -c "import json,sys; assert json.load(sys.stdin)[\"status\"] == \"absent\""
    docker compose exec -T probe test -f /state/ready </dev/null
    # Redirected exec input must be streamed byte-for-byte through the guarded
    # broker; binary data and a multi-megabyte producer exercise backpressure.
    expected_stdin_hash="$(python3 -c "import hashlib; print(hashlib.sha256(bytes.fromhex(\"00677561726465642d737464696eff\") * 262144).hexdigest())")"
    python3 -c "import sys; sys.stdout.buffer.write(bytes.fromhex(\"00677561726465642d737464696eff\") * 262144)" \
        | docker compose exec -T probe sh -ceu "sha256sum | cut -d \" \" -f1 > /state/stdin.hash"
    test "$(docker compose exec -T probe cat /state/stdin.hash </dev/null)" = "$expected_stdin_hash"
    # A consumer that exits early must propagate its actual nonzero status;
    # the broker may drain the producer but must never turn it into success.
    if python3 -c "import sys; sys.stdout.buffer.write(b\"x\" * 1048576)" \
        | docker compose exec -T probe sh -ceu "exit 7"; then
        echo "ERROR: broker hid early Compose exec consumer failure" >&2
        exit 1
    fi
    published_db_port="$(docker compose port probe 3306)"
    published_web_port="$(docker compose port probe 8080)"
    case "$published_db_port" in *:"${DB_PORT}") ;; *) echo "ERROR: broker lost declared db port: $published_db_port" >&2; exit 1;; esac
    case "$published_web_port" in *:"${WEB_PORT}") ;; *) echo "ERROR: broker lost declared web port: $published_web_port" >&2; exit 1;; esac
    # Concurrent guarded streams remain isolated, and restarting an owned
    # project retains the exact declared port bindings.
    for stream_id in one two; do
        (printf "%s" "$stream_id" | docker compose exec -T probe sh -ceu "cat > /state/stream-$stream_id") &
    done
    wait
    test "$(docker compose exec -T probe cat /state/stream-one </dev/null)" = one
    test "$(docker compose exec -T probe cat /state/stream-two </dev/null)" = two
    docker compose restart probe >/dev/null
    case "$(docker compose port probe 3306)" in *:"${DB_PORT}") ;; *) echo "ERROR: restart lost db port" >&2; exit 1;; esac
    case "$(docker compose port probe 8080)" in *:"${WEB_PORT}") ;; *) echo "ERROR: restart lost web port" >&2; exit 1;; esac
    # A service-specific recreate retains its explicit publications.
    mkdir "$runtime_dir/.kandev-runtime"
    (cd "$runtime_dir/.kandev-runtime" && docker compose -f ../docker-compose.yml up -d --force-recreate probe >/dev/null)
    case "$(cd "$runtime_dir/.kandev-runtime" && docker compose -f ../docker-compose.yml port probe 3306)" in *:"${DB_PORT}") ;; *) echo "ERROR: runtime-wrapper force recreate lost db port" >&2; exit 1;; esac
    case "$(cd "$runtime_dir/.kandev-runtime" && docker compose -f ../docker-compose.yml port probe 8080)" in *:"${WEB_PORT}") ;; *) echo "ERROR: runtime-wrapper force recreate lost web port" >&2; exit 1;; esac
    # A stale base-only saved model must not replace the two-file overlay on a
    # service-only recreate. The dependency must keep the same container ID.
    cat > "$runtime_dir/overlay.yml" <<EOF
services:
  sidecar:
    image: alpine:latest
    command: [sh, -c, "echo overlay >/state/overlay; sleep 300"]
    depends_on:
      probe:
        condition: service_started
    volumes:
      - type: volume
        source: state
        target: /state
EOF
    docker compose -f docker-compose.yml -f overlay.yml up -d sidecar >/dev/null
    probe_before="$(docker compose -f docker-compose.yml -f overlay.yml ps -q probe)"
    test -n "$probe_before"
    docker compose -f docker-compose.yml config >/dev/null
    if docker compose -f docker-compose.yml -f overlay.yml up -d --force-recreate sidecar >/dev/null 2>&1; then
        echo "ERROR: dependent service recreation without --no-deps was accepted" >&2
        exit 1
    fi
    docker compose -f docker-compose.yml -f overlay.yml up -d --no-deps --force-recreate sidecar >/dev/null
    test "$(docker compose -f docker-compose.yml -f overlay.yml ps -q probe)" = "$probe_before"
    docker compose -f docker-compose.yml -f overlay.yml exec -T sidecar test -f /state/overlay </dev/null
    docker compose exec -T probe sh -c "echo container-write >/workspace/container-write" </dev/null
    test "$(cat container-write)" = container-write
    # A second synthetic project is independently model-bound.  Destroying the
    # first one must not select, stop, or remove the protected project state.
    COMPOSE_PROJECT_NAME="$protected_project" DB_PORT="$protected_db_port" WEB_PORT="$protected_web_port" \
        docker compose config >/dev/null
    protected_receipt="$(COMPOSE_PROJECT_NAME="$protected_project" docker kandev network reserve)"
    printf "%s" "$protected_receipt" | python3 -c "import json,sys; r=json.load(sys.stdin); assert r[\"project\"] == \"$protected_project\" and r[\"network\"] == \"${protected_project}_default\" and not r[\"existing\"] and r[\"subnet\"] != \"$scope_subnet\""
    printf "guard network reservation: %s\n" "$protected_receipt" >&2
    COMPOSE_PROJECT_NAME="$protected_project" DB_PORT="$protected_db_port" WEB_PORT="$protected_web_port" \
        docker compose up -d >/dev/null
    COMPOSE_PROJECT_NAME="$protected_project" DB_PORT="$protected_db_port" WEB_PORT="$protected_web_port" \
        docker compose exec -T probe sh -ceu "echo protected >/state/sentinel" </dev/null
    docker compose down -v --remove-orphans >/dev/null
    COMPOSE_PROJECT_NAME="$protected_project" DB_PORT="$protected_db_port" WEB_PORT="$protected_web_port" \
        docker compose exec -T probe sh -ceu "test \"\$(cat /state/sentinel)\" = protected" </dev/null
    printf "%s\n" \
        "services:" \
        "  escape:" \
        "    image: alpine:latest" \
        "    volumes:" \
        "      - /data/home/Code:/escape" > outside.yml
    if docker compose -f outside.yml up -d >/dev/null 2>&1; then
        echo "ERROR: broker accepted a bind outside the task" >&2
        exit 1
    fi
')

# Every materialized coordinator worktree is authorized from Kandev's trusted
# task/workspace/repository metadata. The shared source checkout is deliberately
# not used because multiple workspace coordinators can point at it.
coordinator_root=""
while IFS= read -r task_dir_name; do
    [[ "$task_dir_name" =~ ^[A-Za-z0-9_-]+$ ]] || exit 1
    candidate="/data/tasks/$task_dir_name/coordinator"
    [[ ! -L "/data/tasks/$task_dir_name" && ! -L "$candidate" ]] || continue
    [[ -f "$candidate/.git" ]] || continue
    candidate_gitdir="$(sed -n 's/^gitdir: //p' "$candidate/.git" | head -n 1)"
    registered_git_admin "$candidate_gitdir" || continue
    [[ -n "$candidate_gitdir" && -d "$candidate_gitdir" ]] || continue
    candidate_common="$candidate_gitdir"
    if [[ -f "$candidate_gitdir/commondir" ]]; then
        candidate_common="$(realpath -e -- "$candidate_gitdir/$(head -n 1 "$candidate_gitdir/commondir")")"
    fi
    if [[ "$candidate_common" == "/data/home/Code/coordinator/.git" ]]; then
        coordinator_root="$candidate"
        break
    fi
done < <(sqlite3 /data/data/kandev.db "
    SELECT te.task_dir_name
    FROM task_environments te
    JOIN tasks t ON t.id = te.task_id
    WHERE t.workspace_id = '$KANDEV_TEST_WORKSPACE_ID'
      AND t.archived_at IS NULL AND te.task_dir_name <> ''
      AND (SELECT COUNT(*) FROM task_repositories tr WHERE tr.task_id = t.id) = 1
      AND EXISTS (
          SELECT 1 FROM task_repositories tr
          JOIN repositories r ON r.id = tr.repository_id
          WHERE tr.task_id = t.id AND r.workspace_id = t.workspace_id
            AND r.local_path = '/data/home/Code/coordinator'
            AND r.deleted_at IS NULL
      )
      AND EXISTS (
          SELECT 1 FROM task_sessions ts
          WHERE ts.task_id = t.id
            AND ts.state IN ('CREATED', 'STARTING', 'RUNNING', 'WAITING_FOR_INPUT')
      )
    ORDER BY t.updated_at DESC;
")
[[ -n "$coordinator_root" ]] || {
    echo "ERROR: no registered coordinator task worktree available for source policy test" >&2
    exit 1
}
# An explicit but mismatched/partial launch attestation must fail closed even
# when the Git backlink looks like a coordinator worktree.
unauthenticated_coordinator_probe="/data/home/Code/coordinator/.kandev-unattested-probe-$$"
if (
    export KANDEV_TASK_ID=00000000-0000-0000-0000-000000000000
    export KANDEV_SESSION_ID=00000000-0000-0000-0000-000000000000
    export KANDEV_WORKSPACE_ID=00000000-0000-0000-0000-000000000000
    cd "$coordinator_root"
    "$GUARD" -- touch "$unauthenticated_coordinator_probe"
) 2>/dev/null; then
    rm -f "$unauthenticated_coordinator_probe"
    echo "ERROR: mismatched coordinator attestation received workspace elevation" >&2
    exit 1
fi
[[ ! -e "$unauthenticated_coordinator_probe" ]]
partial_coordinator_probe="/data/home/Code/coordinator/.kandev-partial-attestation-probe-$$"
if (
    export KANDEV_TASK_ID=00000000-0000-0000-0000-000000000000
    unset KANDEV_SESSION_ID KANDEV_WORKSPACE_ID
    cd "$coordinator_root"
    "$GUARD" -- touch "$partial_coordinator_probe"
) 2>/dev/null; then
    rm -f "$partial_coordinator_probe"
    echo "ERROR: incomplete coordinator task/session pair received workspace elevation" >&2
    exit 1
fi
[[ ! -e "$partial_coordinator_probe" ]]
coordinator_sources="$(cd "$coordinator_root" && "$GUARD" -- docker kandev source list)"
grep -q '"workspace"' <<<"$coordinator_sources"
grep -q '"containers"' <<<"$coordinator_sources"

coordinator_task_dir="${coordinator_root#/data/tasks/}"
coordinator_task_dir="${coordinator_task_dir%%/*}"
coordinator_context="$(sqlite3 -separator '|' /data/data/kandev.db "
    SELECT t.id, t.workspace_id
    FROM tasks t
    JOIN task_environments te ON te.task_id = t.id
    WHERE te.task_dir_name = '$coordinator_task_dir' AND t.archived_at IS NULL
    LIMIT 1;
")"
IFS='|' read -r coordinator_task_id coordinator_workspace_id <<<"$coordinator_context"
[[ -n "$coordinator_task_id" && -n "$coordinator_workspace_id" ]]
[[ "$coordinator_workspace_id" == "$KANDEV_TEST_WORKSPACE_ID" ]]
coordinator_session_id="$(sqlite3 /data/data/kandev.db "
    SELECT id FROM task_sessions
    WHERE task_id = '$coordinator_task_id'
      AND state IN ('CREATED', 'STARTING', 'RUNNING', 'WAITING_FOR_INPUT')
    ORDER BY is_primary DESC, updated_at DESC LIMIT 1;
")"
[[ -n "$coordinator_session_id" ]] || {
    echo "ERROR: no live coordinator session available for attestation test" >&2
    exit 1
}

# Kandev v0.92 does not export launch IDs. Verify the authoritative fallback:
# the exact task root plus one active executor launch in a read-only DB grants
# scope even during the launch-order window where the session still says idle.
fallback_db="${coordinator_root%/coordinator}/.kandev-guard-fallback-$$.db"
fallback_audit="${coordinator_root%/coordinator}/.kandev-guard-fallback-audit-$$.jsonl"
fallback_session_id=11111111-1111-1111-1111-111111111111
# A synthetic foreign task proves cross-workspace denial without selecting,
# opening, or attempting a write in any real private consumer worktree.
foreign_fixture_root="$(mktemp -d /data/tasks/kandev-guard-foreign-XXXXXX)"
foreign_fixture_dir="${foreign_fixture_root##*/}"
printf 'synthetic foreign fixture\n' > "$foreign_fixture_root/sentinel"
cleanup_fallback() {
    rm -f -- "$fallback_db" "$fallback_audit"
    rm -f -- "$foreign_fixture_root/sentinel" "$foreign_fixture_root/.kandev-coordinator-foreign-probe"
    rmdir -- "$foreign_fixture_root"
}
trap cleanup_fallback EXIT
sqlite3 "$fallback_db" <<SQL
CREATE TABLE workspaces (id TEXT PRIMARY KEY, name TEXT);
CREATE TABLE tasks (id TEXT PRIMARY KEY, workspace_id TEXT, archived_at TEXT);
CREATE TABLE task_environments (task_id TEXT, task_dir_name TEXT);
CREATE TABLE task_sessions (id TEXT PRIMARY KEY, task_id TEXT, state TEXT, workspace_path TEXT);
CREATE TABLE executors_running (session_id TEXT, task_id TEXT, status TEXT, agent_execution_id TEXT, worktree_path TEXT);
CREATE TABLE task_repositories (task_id TEXT, repository_id TEXT);
CREATE TABLE repositories (id TEXT PRIMARY KEY, workspace_id TEXT, local_path TEXT, deleted_at TEXT);
CREATE TABLE task_workspace_folders (task_id TEXT, local_path TEXT);
INSERT INTO workspaces VALUES ('$coordinator_workspace_id', 'fallback-test');
INSERT INTO workspaces VALUES ('00000000-0000-0000-0000-000000000002', 'synthetic-foreign');
INSERT INTO tasks VALUES ('$coordinator_task_id', '$coordinator_workspace_id', NULL);
INSERT INTO tasks VALUES ('00000000-0000-0000-0000-000000000003', '00000000-0000-0000-0000-000000000002', NULL);
INSERT INTO task_environments VALUES ('$coordinator_task_id', '$coordinator_task_dir');
INSERT INTO task_environments VALUES ('00000000-0000-0000-0000-000000000003', '$foreign_fixture_dir');
INSERT INTO task_sessions VALUES ('$fallback_session_id', '$coordinator_task_id', 'WAITING_FOR_INPUT', '$coordinator_root');
INSERT INTO executors_running VALUES ('$fallback_session_id', '$coordinator_task_id', 'starting', '33333333-3333-3333-3333-333333333333', '$coordinator_root');
INSERT INTO repositories VALUES ('22222222-2222-2222-2222-222222222222', '$coordinator_workspace_id', '/data/home/Code/coordinator', NULL);
INSERT INTO task_repositories VALUES ('$coordinator_task_id', '22222222-2222-2222-2222-222222222222');
SQL
fallback_probe="/data/home/Code/coordinator/.kandev-fallback-probe-$$"
(
    unset KANDEV_TASK_ID KANDEV_SESSION_ID KANDEV_WORKSPACE_ID
    export KANDEV_DB="$fallback_db"
    export KANDEV_COORDINATOR_SCOPE_AUDIT_LOG="$fallback_audit"
    cd "$coordinator_root"
    "$GUARD" -- sh -ceu 'printf fallback > "$1"; rm -f "$1"' sh "$fallback_probe"
)
[[ ! -e "$fallback_probe" ]]
grep -q "\"session_id\": \"$fallback_session_id\"" "$fallback_audit"
(
    export KANDEV_DB="$fallback_db"
    export KANDEV_COORDINATOR_SCOPE_AUDIT_LOG="$fallback_audit"
    export KANDEV_TASK_ID="$coordinator_task_id"
    export KANDEV_SESSION_ID="$fallback_session_id"
    export KANDEV_WORKSPACE_ID="$coordinator_workspace_id"
    cd "$coordinator_root"
    "$GUARD" -- sh -ceu '
        test ! -e "$1/sentinel"
        if touch "$1/.kandev-coordinator-foreign-probe" 2>/dev/null; then
            echo "ERROR: coordinator wrote into another workspace" >&2
            exit 1
        fi
    ' sh "$foreign_fixture_root"
)
test "$(cat "$foreign_fixture_root/sentinel")" = 'synthetic foreign fixture'
test ! -e "$foreign_fixture_root/.kandev-coordinator-foreign-probe"
cleanup_fallback
trap - EXIT
coordinator_guard() {
    (
        export KANDEV_TASK_ID="$coordinator_task_id"
        export KANDEV_SESSION_ID="$coordinator_session_id"
        # Match the live v0.92 launch environment: workspace_id is derived
        # authoritatively after the exact task/session pair is validated.
        unset KANDEV_WORKSPACE_ID
        cd "$coordinator_root"
        exec "$GUARD" -- "$@"
    )
}

workspace_target_id=""
workspace_target_root=""
while IFS='|' read -r candidate_id candidate_dir; do
    candidate_root="/data/tasks/$candidate_dir"
    if [[ -d "$candidate_root" && "$candidate_root" != "${coordinator_root%/coordinator}" ]] \
        && (cd "$candidate_root" && "$GUARD" -- true) >/dev/null 2>&1; then
        workspace_target_id="$candidate_id"
        workspace_target_root="$candidate_root"
        break
    fi
done < <(sqlite3 -separator '|' /data/data/kandev.db "
    SELECT t.id, te.task_dir_name
    FROM tasks t
    JOIN task_environments te ON te.task_id = t.id
    WHERE t.workspace_id = '$coordinator_workspace_id'
      AND t.archived_at IS NULL AND te.task_dir_name <> ''
      AND EXISTS (
          SELECT 1 FROM task_repositories tr
          JOIN repositories r ON r.id = tr.repository_id
          WHERE tr.task_id = t.id
            AND r.workspace_id = t.workspace_id
            AND r.local_path LIKE '/data/home/Code/%'
            AND r.deleted_at IS NULL
      )
      AND NOT EXISTS (
          SELECT 1 FROM task_repositories tr
          JOIN repositories r ON r.id = tr.repository_id
          WHERE tr.task_id = t.id
            AND (r.workspace_id <> t.workspace_id
                 OR r.local_path NOT LIKE '/data/home/Code/%' OR r.deleted_at IS NOT NULL)
      )
      AND NOT EXISTS (
          SELECT 1 FROM task_sessions ts
          WHERE ts.task_id = t.id AND ts.state IN ('STARTING', 'RUNNING')
      )
    ORDER BY t.updated_at DESC;
")
[[ -n "$workspace_target_id" && -n "$workspace_target_root" ]] || {
    echo "ERROR: no same-workspace target task available for coordinator scope test" >&2
    exit 1
}

# Coordinator elevation covers exact registered same-workspace task roots and
# repositories, while the managed parents and another workspace remain RO.
registered_repo=""
while IFS= read -r candidate_repo; do
    if [[ -d "$candidate_repo" ]]; then
        registered_repo="$candidate_repo"
        break
    fi
done < <(sqlite3 /data/data/kandev.db "
    SELECT local_path FROM repositories
    WHERE workspace_id = '$coordinator_workspace_id' AND deleted_at IS NULL
      AND local_path <> '/data/home/Code/coordinator'
      AND (local_path LIKE '/data/home/Code/%'
           OR local_path LIKE '/data/repos/workspaces/$coordinator_workspace_id/%')
    ORDER BY CASE WHEN local_path LIKE '/data/repos/workspaces/%' THEN 0 ELSE 1 END,
             local_path;
")
[[ -d "$registered_repo" ]] || { echo "ERROR: no registered source repository for coordinator test" >&2; exit 1; }
coordinator_guard sh -ceu '
    test ! -e /run/kandev-agent-docker/worker-control.sock
    test ! -e /data/test-workers/instance.json
    test ! -e "${KANDEV_HOST_DATA_DIR:-/nonexistent}/test-workers/instance.json"
    for path in "$1" "$2"; do
        options="$(findmnt -T "$path" -n -o OPTIONS)"
        case ",$options," in *",rw,"*) ;; *) echo "ERROR: coordinator path is not rw: $path ($options)" >&2; exit 1;; esac
        probe="$path/.kandev-coordinator-workspace-probe-$$"
        printf allowed > "$probe"
        rm -f "$probe"
    done
' sh "$workspace_target_root" "$registered_repo"

workspace_probe="$(coordinator_guard docker kandev workspace probe "$workspace_target_id")"
grep -q 'task_write=ok' <<<"$workspace_probe"

# A coordinator worktree can fast-forward/publish the shared knowledge checkout.
coordinator_probe="/data/home/Code/coordinator/.kandev-shared-write-probe-$$"
coordinator_guard sh -ceu '
    printf coordinator > "$1"
    test "$(cat "$1")" = coordinator
    rm -f "$1"
' sh "$coordinator_probe"
[[ ! -e "$coordinator_probe" ]]

# Coordinator processes are supervised in the background for periodic scope
# rechecks. Their original stdin must remain connected for ACP JSON-RPC.
printf 'coordinator-stdin\n' \
    | coordinator_guard sh -ceu 'IFS= read -r line; test "$line" = coordinator-stdin'

if (cd / && "$GUARD" -- true) 2>/dev/null; then
    echo "ERROR: guard accepted an unscoped root workspace" >&2
    exit 1
fi

echo "PASS: linked-task Git isolation, registered host-utility scope, writable task Compose/Android QA, attested coordinator workspace/source/probe scope, and cross-workspace/Code-root/raw-socket/sudo boundaries work"
