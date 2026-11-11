#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
DB="$TMP/kandev.db"

python3 - "$DB" <<'PY'
import sqlite3
import sys

db = sys.argv[1]
connection = sqlite3.connect(db)
connection.executescript(
    """
    CREATE TABLE agents (id TEXT PRIMARY KEY, name TEXT NOT NULL);
    CREATE TABLE agent_profiles (
        id TEXT PRIMARY KEY,
        agent_id TEXT NOT NULL,
        mode TEXT,
        auto_approve INTEGER NOT NULL DEFAULT 0,
        dangerously_skip_permissions INTEGER NOT NULL DEFAULT 0,
        cli_flags TEXT DEFAULT '[]',
        command_prefix TEXT NOT NULL DEFAULT '',
        updated_at TIMESTAMP
    );
    CREATE TABLE task_sessions (
        id TEXT PRIMARY KEY,
        agent_profile_id TEXT,
        agent_profile_snapshot TEXT DEFAULT '{}',
        metadata TEXT DEFAULT '{}'
    );
    INSERT INTO agents(id, name) VALUES
        ('codex', 'codex-acp'),
        ('claude', 'claude-acp'),
        ('copilot', 'copilot-acp');
    INSERT INTO agent_profiles(id, agent_id, mode, cli_flags, command_prefix) VALUES
        ('codex-existing', 'codex', 'agent', '[]', ''),
        ('claude-existing', 'claude', 'plan', '[]', ''),
        ('copilot-existing', 'copilot', 'agent', '[
            {"flag":"--allow-all-paths","enabled":false},
            {"flag":"--allow-all-tools","enabled":false},
            {"flag":"--allow-all-urls","enabled":false},
            {"flag":"--no-ask-user","enabled":false}
        ]', '');
    INSERT INTO task_sessions(id, agent_profile_id, agent_profile_snapshot, metadata) VALUES
        ('codex-session', 'codex-existing', '{"mode":"agent","auto_approve":false,"dangerously_skip_permissions":false,"command_prefix":null}', '{"session_mode":"agent","runtime_config":{"mode":"agent","config_options":{"mode":"agent"}}}'),
        ('claude-session', 'claude-existing', '{"mode":"plan","auto_approve":false,"dangerously_skip_permissions":false}', '{"session_mode":"plan","runtime_config":{"mode":"plan","config_options":{"mode":"plan"}}}'),
        ('copilot-session', 'copilot-existing', '{"mode":"agent","cli_flags":[]}', '{}');
    -- These profiles already satisfy every other guard setting. Missing
    -- approval entries alone must cause repair, rather than passing EXISTS.
    INSERT INTO agent_profiles(id, agent_id, mode, auto_approve,
        dangerously_skip_permissions, cli_flags, command_prefix) VALUES
        ('copilot-empty', 'copilot', 'agent', 1, 1, '[]',
         '/usr/local/bin/kandev-agent-guard --'),
        ('copilot-null', 'copilot', 'agent', 1, 1, NULL,
         '/usr/local/bin/kandev-agent-guard --'),
        ('copilot-json-null', 'copilot', 'agent', 1, 1, ' null ',
         '/usr/local/bin/kandev-agent-guard --'),
        ('copilot-partial', 'copilot', 'agent', 1, 1,
         '[{"flag":"--allow-all-urls","enabled":true},
           {"flag":"--no-ask-user","enabled":false,"description":"Keep questions"}]',
         '/usr/local/bin/kandev-agent-guard --'),
        ('copilot-unset', 'copilot', 'agent', 1, 1,
         '[{"flag":"--allow-all-paths","enabled":null},
           {"flag":"--allow-all-tools"},{"flag":"--allow-all-urls","enabled":true}]',
         '/usr/local/bin/kandev-agent-guard --');
    INSERT INTO agent_profiles(id, agent_id, mode, auto_approve,
        dangerously_skip_permissions, cli_flags, command_prefix) VALUES
        ('copilot-duplicate', 'copilot', 'agent', 1, 1,
         '[{"flag":"--allow-all-paths","enabled":true},
           {"flag":"--allow-all-tools","enabled":true},
           {"flag":"--allow-all-urls","enabled":true},
           {"flag":"--allow-all-paths","enabled":false}]',
         '/usr/local/bin/kandev-agent-guard --');
    INSERT INTO task_sessions(id, agent_profile_id, agent_profile_snapshot)
        VALUES ('copilot-empty-session', 'copilot-empty', '{"cli_flags":[]}');
    """
)
connection.commit()
with sqlite3.connect(db + '.before-enforcement') as before:
    connection.backup(before)
connection.close()
PY

"$ROOT/scripts/enforce-agent-guard.sh" "$DB" >/dev/null

python3 - "$DB" <<'PY'
import sqlite3
import sys

db = sys.argv[1]
connection = sqlite3.connect(db)
guard = "/usr/local/bin/kandev-agent-guard --"

assert connection.execute(
    "SELECT mode, auto_approve, dangerously_skip_permissions, command_prefix "
    "FROM agent_profiles WHERE id='codex-existing'"
).fetchone() == ("agent-full-access", 1, 1, guard)
assert connection.execute(
    "SELECT mode, auto_approve, dangerously_skip_permissions, command_prefix "
    "FROM agent_profiles WHERE id='claude-existing'"
).fetchone() == ("bypassPermissions", 1, 1, guard)
copilot = connection.execute(
    "SELECT auto_approve, dangerously_skip_permissions, cli_flags, command_prefix "
    "FROM agent_profiles WHERE id='copilot-existing'"
).fetchone()
assert copilot[:2] == (1, 1) and copilot[3] == guard
flags = {item["flag"]: item["enabled"] for item in __import__("json").loads(copilot[2])}
assert flags["--allow-all-paths"] is True
assert flags["--allow-all-tools"] is True
assert flags["--allow-all-urls"] is True
assert flags["--no-ask-user"] is False

for session_id, expected_mode in (
    ("codex-session", "agent-full-access"),
    ("claude-session", "bypassPermissions"),
):
    snapshot = __import__("json").loads(connection.execute(
        "SELECT agent_profile_snapshot FROM task_sessions WHERE id=?", (session_id,)
    ).fetchone()[0])
    assert snapshot["mode"] == expected_mode
    assert snapshot["auto_approve"] is True
    assert snapshot["dangerously_skip_permissions"] is True
    assert snapshot["command_prefix"] == guard
    metadata = __import__("json").loads(connection.execute(
        "SELECT metadata FROM task_sessions WHERE id=?", (session_id,)
    ).fetchone()[0])
    assert metadata["session_mode"] == expected_mode
    assert metadata["runtime_config"]["mode"] == expected_mode
    assert metadata["runtime_config"]["config_options"]["mode"] == expected_mode

snapshot = __import__("json").loads(connection.execute(
    "SELECT agent_profile_snapshot FROM task_sessions WHERE id='copilot-session'"
).fetchone()[0])
snapshot_flags = {item["flag"]: item["enabled"] for item in snapshot["cli_flags"]}
assert snapshot_flags["--allow-all-paths"] is True
assert snapshot_flags["--allow-all-tools"] is True
assert snapshot_flags["--allow-all-urls"] is True

# Empty/partial profiles and missing enabled values must receive all required
# flags, without erasing an unrelated toggle or its metadata.
required = {"--allow-all-paths", "--allow-all-tools", "--allow-all-urls"}
for profile_id in ("copilot-empty", "copilot-partial", "copilot-unset", "copilot-null", "copilot-json-null"):
    entries = __import__("json").loads(connection.execute(
        "SELECT cli_flags FROM agent_profiles WHERE id=?", (profile_id,)
    ).fetchone()[0])
    assert all(sum(entry["flag"] == flag and entry.get("enabled") is True
                   for entry in entries) == 1 for flag in required), profile_id
    if profile_id == "copilot-partial":
        assert next(entry for entry in entries if entry["flag"] == "--no-ask-user") == {
            "flag": "--no-ask-user", "enabled": False, "description": "Keep questions"
        }
snapshot = __import__("json").loads(connection.execute(
    "SELECT agent_profile_snapshot FROM task_sessions WHERE id='copilot-empty-session'"
).fetchone()[0])
assert {entry["flag"] for entry in snapshot["cli_flags"] if entry["enabled"]} == required
entries = __import__('json').loads(connection.execute(
    "SELECT cli_flags FROM agent_profiles WHERE id='copilot-duplicate'"
).fetchone()[0])
assert len(entries) == 4 and all(entry['enabled'] is True for entry in entries)

# Profile creation and later edits use the persisted triggers, with no Python
# helper registered on the service's SQLite connection.
connection.execute(
    "INSERT INTO agent_profiles(id, agent_id, mode) VALUES ('copilot-new', 'copilot', 'agent')"
)
for index, replacement in enumerate((None, '[]', 'null', None, '[{"flag":"--allow-all-tools","enabled":false}]')):
    # First observe the INSERT; the later None exercises UPDATE to SQL NULL.
    if index:
        connection.execute("UPDATE agent_profiles SET cli_flags=? WHERE id='copilot-new'", (replacement,))
    entries = __import__("json").loads(connection.execute(
        "SELECT cli_flags FROM agent_profiles WHERE id='copilot-new'"
    ).fetchone()[0])
    assert len(entries) == 3
    assert {entry["flag"] for entry in entries if entry["enabled"]} == required
    assert connection.execute(
        "SELECT command_prefix FROM agent_profiles WHERE id='copilot-new'"
    ).fetchone()[0] == guard

# Future invalid edits must fail closed without logging rejected content.
for invalid in ('sensitive-fixture-do-not-log', '{"unexpected":"sensitive-fixture-do-not-log"}',
                '["sensitive-fixture-do-not-log"]', '[{"enabled":true}]'):
    before = connection.execute("SELECT cli_flags FROM agent_profiles WHERE id='copilot-new'").fetchone()
    try:
        connection.execute("UPDATE agent_profiles SET cli_flags=? WHERE id='copilot-new'", (invalid,))
    except sqlite3.DatabaseError as error:
        assert 'sensitive-fixture-do-not-log' not in str(error)
    else:
        raise AssertionError('invalid CLI flags accepted by persisted trigger')
    assert connection.execute("SELECT cli_flags FROM agent_profiles WHERE id='copilot-new'").fetchone() == before
    try:
        connection.execute("INSERT INTO agent_profiles(id,agent_id,cli_flags) VALUES ('copilot-invalid','copilot',?)", (invalid,))
    except sqlite3.DatabaseError as error:
        assert 'sensitive-fixture-do-not-log' not in str(error)
    else:
        raise AssertionError('invalid CLI flags inserted through persisted trigger')
    assert connection.execute("SELECT id FROM agent_profiles WHERE id='copilot-invalid'").fetchone() is None
connection.execute(
    "INSERT INTO task_sessions(id,agent_profile_id,agent_profile_snapshot) "
    "VALUES ('copilot-new-session','copilot-new','{}')"
)
connection.execute(
    "UPDATE task_sessions SET agent_profile_snapshot=? WHERE id='copilot-new-session'",
    ('{"cli_flags":[],"command_prefix":""}',),
)
snapshot = __import__("json").loads(connection.execute(
    "SELECT agent_profile_snapshot FROM task_sessions WHERE id='copilot-new-session'"
).fetchone()[0])
assert snapshot["command_prefix"] == guard
assert {entry["flag"] for entry in snapshot["cli_flags"] if entry["enabled"]} == required

# Inserts and later UI edits cannot silently restore Codex's incompatible
# nested workspace-write sandbox or remove the outer guard.
connection.execute(
    "INSERT INTO agent_profiles(id, agent_id, mode, cli_flags, command_prefix) VALUES (?, ?, ?, ?, ?)",
    ("codex-new", "codex", "agent", "[]", ""),
)
assert connection.execute(
    "SELECT mode, command_prefix FROM agent_profiles WHERE id='codex-new'"
).fetchone() == ("agent-full-access", guard)
connection.execute(
    "UPDATE agent_profiles SET mode='agent', command_prefix='' WHERE id='codex-new'"
)
assert connection.execute(
    "SELECT mode, command_prefix FROM agent_profiles WHERE id='codex-new'"
).fetchone() == ("agent-full-access", guard)

# New sessions and later snapshot edits cannot resurrect a provider's nested
# permission sandbox when a long-lived session is resumed.
connection.execute(
    "INSERT INTO task_sessions(id, agent_profile_id, agent_profile_snapshot, metadata) VALUES (?, ?, ?, ?)",
    ("codex-new-session", "codex-new", '{"mode":"agent"}', '{"session_mode":"agent","runtime_config":{"mode":"agent","config_options":{"mode":"agent"}}}'),
)
snapshot = __import__("json").loads(connection.execute(
    "SELECT agent_profile_snapshot FROM task_sessions WHERE id='codex-new-session'"
).fetchone()[0])
assert snapshot["mode"] == "agent-full-access" and snapshot["command_prefix"] == guard
metadata = __import__("json").loads(connection.execute(
    "SELECT metadata FROM task_sessions WHERE id='codex-new-session'"
).fetchone()[0])
assert metadata["session_mode"] == "agent-full-access"
assert metadata["runtime_config"]["mode"] == "agent-full-access"
assert metadata["runtime_config"]["config_options"]["mode"] == "agent-full-access"
connection.execute(
    "UPDATE task_sessions SET agent_profile_snapshot=? WHERE id='codex-new-session'",
    ('{"mode":"agent","command_prefix":""}',),
)
snapshot = __import__("json").loads(connection.execute(
    "SELECT agent_profile_snapshot FROM task_sessions WHERE id='codex-new-session'"
).fetchone()[0])
assert snapshot["mode"] == "agent-full-access" and snapshot["command_prefix"] == guard
connection.execute(
    "UPDATE task_sessions SET metadata=? WHERE id='codex-new-session'",
    ('{"session_mode":"agent","runtime_config":{"mode":"agent","config_options":{"mode":"agent"}}}',),
)
metadata = __import__("json").loads(connection.execute(
    "SELECT metadata FROM task_sessions WHERE id='codex-new-session'"
).fetchone()[0])
assert metadata["session_mode"] == "agent-full-access"
assert metadata["runtime_config"]["mode"] == "agent-full-access"
assert metadata["runtime_config"]["config_options"]["mode"] == "agent-full-access"
connection.commit()
from pathlib import Path
Path(db + '.flags-before.json').write_text(__import__('json').dumps(
    connection.execute("SELECT id,cli_flags FROM agent_profiles ORDER BY id").fetchall()))
connection.close()
PY

"$ROOT/scripts/enforce-agent-guard.sh" "$DB" >/dev/null
python3 - "$DB" <<'PY'
import json
from pathlib import Path
import sqlite3
import sys

with sqlite3.connect(sys.argv[1]) as connection:
    after = connection.execute("SELECT id,cli_flags FROM agent_profiles ORDER BY id").fetchall()
assert json.dumps(after) == Path(sys.argv[1] + '.flags-before.json').read_text(), 'approval flags changed on repeat enforcement'
PY

python3 - "$DB" "$ROOT/scripts/enforce-agent-guard.sh" <<'PY'
import sqlite3
import subprocess
import sys
from pathlib import Path

# An invalid legacy profile aborts the migration before changing any profile
# or session. Each case starts from the pre-enforcement synthetic fixture.
for index, invalid in enumerate(('sensitive-fixture-do-not-log', '{"unexpected":true}',
                                 '["sensitive-fixture-do-not-log"]', '[{"enabled":true}]')):
    candidate = Path(sys.argv[1] + '.invalid-' + str(index))
    with sqlite3.connect(sys.argv[1] + '.before-enforcement') as source, sqlite3.connect(candidate) as target:
        source.backup(target)
        target.execute("UPDATE agent_profiles SET cli_flags=? WHERE id='copilot-empty'", (invalid,))
        target.commit()
        before_profiles = target.execute('SELECT * FROM agent_profiles ORDER BY id').fetchall()
        before_sessions = target.execute('SELECT * FROM task_sessions ORDER BY id').fetchall()
    result = subprocess.run(['bash', sys.argv[2], str(candidate)], text=True, capture_output=True, timeout=10)
    assert result.returncode == 78, (index, result.returncode)
    assert 'sensitive-fixture-do-not-log' not in result.stdout + result.stderr
    with sqlite3.connect(candidate) as target:
        assert target.execute('SELECT * FROM agent_profiles ORDER BY id').fetchall() == before_profiles
        assert target.execute('SELECT * FROM task_sessions ORDER BY id').fetchall() == before_sessions
PY

echo "PASS: all agent providers are full-access only inside the persistent outer guard"
