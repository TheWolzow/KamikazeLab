import json
import os
import subprocess
import sys
import time
import unittest
from collections import deque
from types import SimpleNamespace
from unittest.mock import patch

from backend.communication.protocol import encode_json_line
from backend.communication.serial_manager import (
    ControllerCommandError,
    SerialConnectionError,
    SerialManager,
    SerialProtocolError,
    SerialTimeoutError,
    list_serial_ports,
)
from backend.models.pid import validate_pid_config
from backend.services.pid_service import send_pid_config


VALID_CONFIG = {
    "rate": {
        "roll": {"p": 0.05, "i": 0.01, "d": 0.0, "i_limit": 0.3},
        "pitch": {"p": 0.051, "i": 0.011, "d": 0.001, "i_limit": 0.31},
        "yaw": {"p": 0.02, "i": 0.0, "d": 0.0, "i_limit": 0.0},
    },
    "angle": {
        "roll": {"p": 1.1},
        "pitch": {"p": 1.2},
    },
}


class FakeSerial:
    def __init__(self, response=b"", read_error=None):
        self.is_open = True
        self.response = deque(response)
        self.read_error = read_error
        self.writes = []
        self.closed = False

    @property
    def in_waiting(self):
        return len(self.response)

    def write(self, payload):
        self.writes.append(payload)
        return len(payload)

    def flush(self):
        return None

    def read(self, _size):
        if self.read_error:
            raise self.read_error
        if self.response:
            return bytes((self.response.popleft(),))
        time.sleep(0.002)
        return b""

    def close(self):
        self.closed = True
        self.is_open = False


class FakeSerialModule:
    def __init__(self, response=b"", open_error=None, read_error=None):
        self.response = response
        self.open_error = open_error
        self.read_error = read_error
        self.instance = None

    def Serial(self, **_kwargs):
        if self.open_error:
            raise self.open_error
        self.instance = FakeSerial(self.response, self.read_error)
        return self.instance


class PidValidationTests(unittest.TestCase):
    def test_accepts_current_rate_and_angle_model(self):
        self.assertEqual(validate_pid_config(VALID_CONFIG), VALID_CONFIG)

    def test_rejects_fields_not_supported_by_angle_model(self):
        config = json.loads(json.dumps(VALID_CONFIG))
        config["angle"]["roll"]["i"] = 0.1
        with self.assertRaisesRegex(ValueError, "only p"):
            validate_pid_config(config)

    def test_rejects_non_finite_numbers(self):
        config = json.loads(json.dumps(VALID_CONFIG))
        config["rate"]["roll"]["p"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite"):
            validate_pid_config(config)


class SerialManagerTests(unittest.TestCase):
    def make_manager(self, response=b"", timeout=0.05, read_error=None):
        module = FakeSerialModule(response=response, read_error=read_error)
        manager = SerialManager(serial_module=module, timeout_seconds=timeout)
        manager.connect("COM_TEST", 115200)
        return manager, module

    def ack(self, request_id=17):
        return encode_json_line({
            "type": "ACK",
            "request_id": request_id,
            "command": "SET_PID_CONFIG",
            "success": True,
        }).encode("utf-8")

    def test_sends_live_config_as_one_json_line_and_waits_for_matching_ack(self):
        manager, module = self.make_manager(self.ack())
        ack = send_pid_config(manager, 17, VALID_CONFIG)
        sent = json.loads(module.instance.writes[0].decode("utf-8"))

        self.assertEqual(ack["request_id"], 17)
        self.assertEqual(sent["type"], "SET_PID_CONFIG")
        self.assertEqual(sent["config"], VALID_CONFIG)
        self.assertTrue(module.instance.writes[0].endswith(b"\n"))

    def test_ignores_unexpected_request_id_before_matching_ack(self):
        unexpected = encode_json_line({
            "type": "ACK",
            "request_id": 16,
            "command": "SET_PID_CONFIG",
            "success": True,
        }).encode("utf-8")
        manager, _module = self.make_manager(unexpected + self.ack())
        self.assertEqual(
            send_pid_config(manager, 17, VALID_CONFIG)["request_id"],
            17,
        )

    def test_reports_controller_error_without_claiming_success(self):
        error_line = encode_json_line({
            "type": "ERROR",
            "request_id": 17,
            "command": "SET_PID_CONFIG",
            "message": "Invalid PID values",
        }).encode("utf-8")
        manager, _module = self.make_manager(error_line)
        with self.assertRaisesRegex(ControllerCommandError, "Invalid PID values"):
            send_pid_config(manager, 17, VALID_CONFIG)

    def test_malformed_json_is_a_protocol_error(self):
        manager, _module = self.make_manager(b"not-json\n")
        with self.assertRaisesRegex(SerialProtocolError, "invalid JSON"):
            send_pid_config(manager, 17, VALID_CONFIG)

    def test_timeout_is_not_reported_as_success(self):
        manager, _module = self.make_manager(timeout=0.03)
        with self.assertRaises(SerialTimeoutError):
            send_pid_config(manager, 17, VALID_CONFIG)

    def test_oversized_serial_message_is_rejected(self):
        manager, _module = self.make_manager(b"x" * 4097 + b"\n")
        with self.assertRaisesRegex(SerialProtocolError, "4096 byte limit"):
            send_pid_config(manager, 17, VALID_CONFIG)

    def test_lost_connection_closes_port(self):
        manager, module = self.make_manager(read_error=OSError("device removed"))
        with self.assertRaises(SerialConnectionError):
            send_pid_config(manager, 17, VALID_CONFIG)
        self.assertFalse(manager.status()["connected"])
        self.assertTrue(module.instance.closed)

    def test_missing_port_returns_connection_error(self):
        module = FakeSerialModule(open_error=OSError("port does not exist"))
        manager = SerialManager(serial_module=module)
        with self.assertRaisesRegex(SerialConnectionError, "Could not open COM_TEST"):
            manager.connect("COM_TEST", 115200)
        self.assertFalse(manager.status()["connected"])

    def test_port_listing_uses_pyserial_discovery(self):
        fake_ports = SimpleNamespace(comports=lambda: [
            SimpleNamespace(device="COM3", description="USB Serial Device")
        ])
        with patch(
            "backend.communication.serial_manager.importlib.import_module",
            side_effect=[object(), fake_ports],
        ):
            self.assertEqual(
                list_serial_ports(),
                [{"port": "COM3", "description": "USB Serial Device"}],
            )


class BackendProcessTests(unittest.TestCase):
    def test_json_lines_start_stop_and_missing_port_error(self):
        backend_main = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "main.py")
        )
        requests = [
            {"id": 1, "type": "connection_status"},
            {"id": 2, "type": "connect", "port": "COM_DOES_NOT_EXIST", "baud_rate": 115200},
            {"id": 3, "type": "shutdown"},
        ]
        process = subprocess.Popen(
            [sys.executable, backend_main],
            cwd=os.path.dirname(os.path.dirname(backend_main)),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        input_lines = [
            json.dumps(requests[0]),
            json.dumps(requests[1]),
            "{bad-json}",
            json.dumps(requests[2]),
        ]
        stdout, _stderr = process.communicate(
            "\n".join(input_lines) + "\n",
            timeout=5,
        )
        responses = [json.loads(line) for line in stdout.splitlines()]

        self.assertEqual(process.returncode, 0)
        self.assertEqual([item["id"] for item in responses], [1, 2, None, 3])
        self.assertTrue(responses[0]["ok"])
        self.assertFalse(responses[0]["connected"])
        self.assertFalse(responses[1]["ok"])
        self.assertTrue(responses[1]["error"])
        self.assertFalse(responses[2]["ok"])
        self.assertTrue(responses[2]["error"])
        self.assertTrue(responses[3]["shutdown"])


if __name__ == "__main__":
    unittest.main()
