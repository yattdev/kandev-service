"""Private protocol fixtures, not lifecycle provenance or owner acceptance."""

import array
import json
import os
from pathlib import Path
import runpy
import socket
import struct
import tempfile
import threading
import unittest
from unittest import mock

MODULE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/kandev-native-provider-binding.py"))


class NativeBindingTests(unittest.TestCase):
    def test_broker_authentication_precedes_binding_dispatch(self):
        broker = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/kandev-agent-docker-broker"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            key = b"private-source-fixture-key"
            request = {"task_root": str(root), "cwd": str(root), "token": "wrong", "args": ["kandev", "native-provider-binding", "a" * 64]}
            with mock.patch.object(broker["runpy"], "run_path") as helper:
                with self.assertRaises(broker["BrokerError"]):
                    broker["handle_request"](request, key)
                helper.assert_not_called()
            request["token"] = broker["expected_token"](key, root)
            # Claimed PID does not replace the required original connected FD.
            response = broker["handle_request"](request, key, peer_pid=123456789)
            self.assertEqual(response["returncode"], 78)
            self.assertEqual(response["stdout"], "")

    def test_original_connected_fd_forwarded_without_pid_body(self):
        with tempfile.TemporaryDirectory() as directory:
            address = str(Path(directory) / "private.sock")
            listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            listener.bind(address)
            listener.listen()
            original, client = socket.socketpair()
            observed = {}

            def backend():
                with listener.accept()[0] as connection:
                    data, ancillary, flags, _ = connection.recvmsg(8192, socket.CMSG_SPACE(4))
                    while not connection.recv(1024) == b"":
                        pass
                    request = json.loads(data)
                    observed["keys"] = set(request)
                    descriptors = array.array("i")
                    descriptors.frombytes(ancillary[0][2])
                    with socket.socket(fileno=descriptors[0]) as forwarded:
                        observed["pid"] = struct.unpack("3i", forwarded.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0]
                    binding = {name: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" for name in ["task", "session", "workspace", "profile", "execution", "incarnation"]}
                    binding.update(generation=1, digest="a" * 64)
                    connection.sendall(json.dumps({"version": 1, "nonce": request["nonce"], "binding": binding}).encode() + b"\n")

            thread = threading.Thread(target=backend)
            thread.start()
            try:
                result = MODULE["handle"](original, "/private-fixture", "/private-fixture", "synthetic-token", ["a" * 64], bridge_socket=address)
                self.assertEqual(result["returncode"], 0)
                thread.join(timeout=3)
                self.assertFalse(thread.is_alive())
                self.assertEqual(observed["pid"], os.getpid())
                self.assertEqual(observed["keys"], {"version", "nonce", "task_root", "cwd", "token"})
                self.assertNotIn("synthetic-token", result["stdout"])
            finally:
                original.close()
                client.close()
                listener.close()

    def test_missing_peer_and_unavailable_bridge_are_closed(self):
        self.assertEqual(MODULE["handle"](None, "/fixture", "/fixture", "private-canary", ["a" * 64])["returncode"], 78)
        original, peer = socket.socketpair()
        try:
            result = MODULE["handle"](original, "/fixture", "/fixture", "private-canary", ["a" * 64], bridge_socket="/nonexistent-private-fixture/socket")
            self.assertEqual(result["stdout"], "")
            self.assertEqual(result["stderr"], "CALLER_BINDING_UNAVAILABLE\n")
        finally:
            original.close()
            peer.close()

    def test_unknown_fields_and_duplicate_keys_denied(self):
        self.assertFalse(MODULE["qualified_reply"]({"version": 1, "nonce": "a" * 64, "binding": {}, "Env": "private-canary"}, "a" * 64))
        with self.assertRaises(ValueError):
            json.loads('{"version":1,"version":1}', object_pairs_hook=MODULE["closed_object"])


if __name__ == "__main__":
    unittest.main()
