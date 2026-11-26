#!/usr/bin/python3
"""Forward an authenticated own-context request with its original connected FD.

This is identity evidence only. It grants no provider access and never forwards
provider credentials. Source candidate: no listener or installation is started.
"""

from __future__ import annotations

import array
import json
import re
import socket

BRIDGE_SOCKET = "/run/kandev-agent-docker/native-context.sock"
LIMIT = 8192
HEX64 = re.compile(r"^[0-9a-f]{64}$")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def closed_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def qualified_reply(response, nonce):
    if not isinstance(response, dict) or set(response) != {"version", "nonce", "binding"}:
        return False
    if type(response["version"]) is not int or response["version"] != 1 or response["nonce"] != nonce:
        return False
    binding = response["binding"]
    fields = {"task", "session", "workspace", "profile", "execution", "incarnation", "generation", "digest"}
    if not isinstance(binding, dict) or set(binding) != fields:
        return False
    if any(not isinstance(binding[key], str) or not UUID.fullmatch(binding[key]) for key in fields - {"generation", "digest"}):
        return False
    return (type(binding["generation"]) is int and binding["generation"] > 0
            and isinstance(binding["digest"], str) and HEX64.fullmatch(binding["digest"]) is not None)


def handle(peer_socket, task_root, cwd, token, args, *, bridge_socket=BRIDGE_SOCKET):
    denied = {"returncode": 78, "stdout": "", "stderr": "CALLER_BINDING_UNAVAILABLE\n"}
    if not isinstance(peer_socket, socket.socket) or len(args) != 1 or not HEX64.fullmatch(args[0]):
        return denied
    nonce = args[0]
    request = {"version": 1, "nonce": nonce, "task_root": str(task_root), "cwd": str(cwd), "token": token}
    data = json.dumps(request, separators=(",", ":")).encode() + b"\n"
    if len(data) > LIMIT:
        return denied
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(2)
            connection.connect(bridge_socket)
            descriptors = array.array("i", [peer_socket.fileno()])
            sent = connection.sendmsg([data], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, descriptors)])
            if sent != len(data):
                return denied
            connection.shutdown(socket.SHUT_WR)
            result = bytearray()
            while not result.endswith(b"\n"):
                chunk = connection.recv(min(1024, LIMIT + 1 - len(result)))
                if not chunk:
                    return denied
                result.extend(chunk)
                if len(result) > LIMIT:
                    return denied
            response = json.loads(result, object_pairs_hook=closed_object)
            if not qualified_reply(response, nonce):
                return denied
            return {"returncode": 0, "stdout": json.dumps(response, separators=(",", ":")) + "\n", "stderr": ""}
    except (OSError, ValueError, TypeError, OverflowError):
        return denied
