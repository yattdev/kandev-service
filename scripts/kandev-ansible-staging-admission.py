"""Staging-only admission library for 39107831; NOT an installed executor.

The host transport must supply a freshly authenticated launch record. A caller
JSON file, exported identity variables, or the predecessor's admission cannot
supply it. This module has no network, subprocess, credential or task writer.
"""
import hashlib
import re
from pathlib import PurePosixPath

TASK = '8096dddf-62d8-4418-b0e2-6be6229942d9'
SESSION = '01ac46ab-9bbf-4bf1-8d59-c0bdc2cf50c5'
WORKSPACE = '25f53734-5aea-490e-b7ba-d5da6fe821dd'
ROOT = '/data/tasks/8353-co-up-and-inatr_jobh9tr5'
CWD = ROOT + '/inno-staging'
HEAD = 'b019a832aad09b068d41f759d93dc5a347c3d40f'
HOST = 'coup-stg-01.ovh-ca.sfl'
TARGET = 'staging10'
USER = 'sflinno'
CHECK = ('-i', 'inventory', '-l', TARGET, 'coup-docker-staging.yml', '--check')
SOURCE = frozenset(('coup-docker-staging.yml', 'inventory',
    'vars/co-up-inatrace.yml', 'tasks/co-up-inatrace-preflight.yml',
    'tasks/co-up-inatrace-deploy.yml', 'tasks/inatrace-origin-preflight.yml',
    'templates/co-up-inatrace/compose-co-up.yml.j2'))
IDENTITY = frozenset(('task_id', 'workspace_id', 'session_id', 'execution_id',
    'incarnation', 'environment_id', 'ownership_generation', 'root'))
KEYS = frozenset(('coup_loopback_port', 'coup_runtime_env_file',
    'coup_existing_env_file', 'coup_db_ca_path', 'coup_storage_path',
    'co_up_inatrace_network_name'))
REFERENCES = KEYS - {'coup_loopback_port', 'co_up_inatrace_network_name'}
UUID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')


class Denied(ValueError):
    """Only a fixed, nonsecret denial code crosses the public boundary."""


def require(ok, code):
    if not ok:
        raise Denied(code)


def request(cwd, argv):
    require(cwd == CWD, 'STAGING_CWD_REQUIRED')
    if tuple(argv) == ('--contract',):
        return 'contract'
    if tuple(argv) == ('--discover-staging-metadata',):
        return 'discovery'
    require(tuple(argv) == CHECK, 'STAGING_EXACT_ARGV_REQUIRED')
    return 'check'


def launch(record):
    """Validate transport evidence; this function DOES NOT authenticate it."""
    require(type(record) is dict and set(record) == IDENTITY, 'LAUNCH_SCHEMA_REJECTED')
    require((record['task_id'], record['session_id'], record['workspace_id'], record['root'])
        == (TASK, SESSION, WORKSPACE, ROOT), 'CURRENT_OWNER_BINDING_REQUIRED')
    for key in ('task_id', 'session_id', 'workspace_id', 'execution_id', 'incarnation', 'environment_id'):
        require(type(record[key]) is str and UUID.fullmatch(record[key]), 'LAUNCH_UUID_REQUIRED')
    require(type(record['ownership_generation']) is int and record['ownership_generation'] > 0,
            'LAUNCH_GENERATION_REQUIRED')
    return dict(record)


def fence(approved, current):
    require(launch(approved) == launch(current), 'LAUNCH_CHANGED_OR_REVOKED')


def inventory():
    """A generated single-host inventory, never the full project inventory."""
    return ('[staging]\n' + TARGET + ' ansible_host=' + HOST + '\n').encode('ascii')


def source(head, expected, observed):
    """Inputs are bytes from a separately reviewed retained-descriptor reader."""
    require(head == HEAD, 'STAGING_HEAD_CHANGED')
    require(type(expected) is dict and type(observed) is dict
            and set(expected) == set(observed) == SOURCE, 'SOURCE_CLOSURE_CHANGED')
    for name in SOURCE:
        require(type(observed[name]) is bytes and len(observed[name]) <= 128 * 1024,
                'SOURCE_LIMIT_REJECTED')
        require(type(expected[name]) is str and re.fullmatch('[0-9a-f]{64}', expected[name])
                and hashlib.sha256(observed[name]).hexdigest() == expected[name], 'SOURCE_BYTES_CHANGED')


def settings(data):
    """Optional approved nonsecret values/references; no defaults or credential bodies.

    The future transport must bind this to an approved exact descriptor/hash and
    this target. It must never pass arbitrary extra-vars from a caller file.
    Incomplete settings are allowed here; Ansible owns its missing-input error.
    """
    require(type(data) is dict and set(data) <= KEYS, 'SETTING_KEY_REJECTED')
    for key, value in data.items():
        if key == 'coup_loopback_port':
            require(type(value) is int and 1024 <= value <= 65535, 'PORT_REJECTED')
        elif key == 'co_up_inatrace_network_name':
            require(type(value) is str and re.fullmatch('[a-z0-9][a-z0-9_-]{0,62}', value)
                    and value.endswith('-staging'), 'STAGING_NETWORK_REQUIRED')
        else:
            require(type(value) is str and len(value) <= 1024
                    and re.fullmatch('/[A-Za-z0-9_./-]+', value), 'REFERENCE_GRAMMAR_REJECTED')
            path = PurePosixPath(value)
            require(str(path) == value and '..' not in path.parts and value != '/'
                    and not any(part in ('prod', 'production') for part in path.parts),
                    'REFERENCE_SCOPE_REJECTED')
            require(value != '/opt/co-up-inatrace/staging/co-up/source'
                    and not value.startswith('/opt/co-up-inatrace/staging/co-up/source/'),
                    'RUNTIME_SOURCE_OVERLAP_REJECTED')
    return dict(data)


def discovery_references(values, trusted_reference_values):
    """Fixed stat-only scope. No content reads, glob/find, shell or Docker query.

    Actual port/network state is UNKNOWN in this revision. A name or a declared
    port is not runtime proof. Values are never guessed to enable discovery.
    """
    # trusted_reference_values must come from the operator-reviewed exact
    # target/key/hash/descriptor receipt, NOT another caller-authored argument.
    # Grammar alone never proves that /srv/... belongs to staging.
    data = settings(values)
    require(data == settings(trusted_reference_values), 'EXACT_REFERENCE_APPROVAL_REQUIRED')
    result = {'project_directory': '/opt/co-up-inatrace/staging/co-up',
              'compose_reference': '/opt/co-up-inatrace/staging/co-up/docker-compose.yml'}
    result.update({key: value for key, value in data.items() if key in REFERENCES})
    return result


def discovery_projection(metadata, trusted_references):
    """Project only bounded stat scalars keyed by the closed reference labels."""
    allowed = REFERENCES | {'project_directory', 'compose_reference'}
    require(type(trusted_references) is dict and set(trusted_references) <= allowed,
            'DISCOVERY_REFERENCE_SET_REJECTED')
    require(type(metadata) is dict and set(metadata) == set(trusted_references), 'DISCOVERY_KEY_REJECTED')
    projected = {}
    for key, row in metadata.items():
        require(type(row) is dict and set(row) == {'exists', 'isreg', 'isdir', 'islnk'},
                'DISCOVERY_FIELDS_REJECTED')
        require(all(type(value) is bool for value in row.values()), 'DISCOVERY_TYPE_REJECTED')
        require(not row['islnk'], 'DISCOVERY_LINK_REJECTED')
        require((not row['exists'] and not row['isreg'] and not row['isdir'])
                or (row['exists'] and row['isreg'] != row['isdir']), 'DISCOVERY_INCONSISTENT_STAT')
        projected[key] = dict(row)
    return {'references': projected, 'port_runtime_status': 'UNKNOWN',
            'network_runtime_status': 'UNKNOWN', 'configuration_contents_read': False}


def admit(cwd, argv, approved, current, head, expected, observed, values=None):
    """Pure admission only. Callers must not infer installation or host execution."""
    mode = request(cwd, argv)
    fence(approved, current)
    source(head, expected, observed)
    data = settings({} if values is None else values)
    return {'mode': mode, 'target': TARGET, 'host': HOST, 'remote_user': USER,
            'settings': data, 'production_authorized': False, 'executor_installed': False}
