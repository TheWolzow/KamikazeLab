"""Owns the single serial connection to the flight controller."""

import importlib
import logging
import threading
import time

from .protocol import MAX_SERIAL_MESSAGE_BYTES, encode_json_line, parse_serial_message


logger = logging.getLogger(__name__)


class SerialUnavailableError(RuntimeError):
    pass


class SerialConnectionError(RuntimeError):
    pass


class SerialProtocolError(RuntimeError):
    pass


class SerialTimeoutError(SerialProtocolError):
    pass


class ControllerCommandError(RuntimeError):
    pass


def _load_pyserial():
    try:
        return importlib.import_module("serial")
    except ImportError as error:
        raise SerialUnavailableError(
            "pyserial is not installed. Run: py -3 -m pip install -r backend/requirements.txt"
        ) from error


def list_serial_ports():
    serial_module = _load_pyserial()
    try:
        ports_module = importlib.import_module("serial.tools.list_ports")
    except ImportError as error:
        raise SerialUnavailableError("pyserial port discovery is unavailable") from error

    return [
        {"port": port.device, "description": port.description}
        for port in ports_module.comports()
    ]


class SerialManager:
    def __init__(self, serial_module=None, timeout_seconds=3.0):
        self._serial_module = serial_module
        self._timeout_seconds = timeout_seconds
        self._connection = None
        self._port = None
        self._baud_rate = None
        self._request_lock = threading.Lock()

    @property
    def connected(self):
        return self._connection is not None and bool(
            getattr(self._connection, "is_open", True)
        )

    def status(self, check_device=True):
        if self._connection is None:
            return {"connected": False, "port": None, "baud_rate": None}
        if not self.connected:
            self._mark_disconnected()
            return {"connected": False, "port": None, "baud_rate": None}

        if check_device:
            try:
                # Accessing in_waiting lets pyserial surface a port removed while idle.
                _ = self._connection.in_waiting
            except Exception as error:
                self._mark_disconnected()
                return {
                    "connected": False,
                    "port": None,
                    "baud_rate": None,
                    "error": "Serial connection was lost: " + str(error),
                }

        return {
            "connected": True,
            "port": self._port,
            "baud_rate": self._baud_rate,
        }

    def connect(self, port, baud_rate):
        if self.connected:
            raise SerialConnectionError("A COM port is already connected")
        if self._connection is not None:
            self._mark_disconnected()
        if not isinstance(port, str) or not port.strip():
            raise ValueError("Select a COM port")
        if isinstance(baud_rate, bool) or not isinstance(baud_rate, int) or baud_rate <= 0:
            raise ValueError("Baud rate must be a positive integer")

        serial_module = self._serial_module or _load_pyserial()
        try:
            connection = serial_module.Serial(
                port=port,
                baudrate=baud_rate,
                timeout=0.1,
                write_timeout=1.0,
            )
        except Exception as error:
            self._connection = None
            self._port = None
            self._baud_rate = None
            raise SerialConnectionError("Could not open " + port + ": " + str(error)) from error

        self._serial_module = serial_module
        self._connection = connection
        self._port = port
        self._baud_rate = baud_rate
        return self.status(check_device=False)

    def disconnect(self):
        connection = self._connection
        self._connection = None
        self._port = None
        self._baud_rate = None
        if connection is not None:
            try:
                connection.close()
            except Exception as error:
                logger.warning("Error while closing serial port: %s", error)
        return {"connected": False, "port": None, "baud_rate": None}

    def _mark_disconnected(self):
        connection = self._connection
        self._connection = None
        self._port = None
        self._baud_rate = None
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass

    def send_pid_command(self, command, request_id):
        if not self._request_lock.acquire(blocking=False):
            raise SerialConnectionError("Another serial command is waiting for a response")

        try:
            if not self.connected:
                raise SerialConnectionError("ESP32 is not connected")
            if isinstance(request_id, bool) or not isinstance(request_id, int) or request_id < 1:
                raise ValueError("request_id must be a positive integer")

            expected_command = command.get("type")
            if expected_command != "SET_PID_CONFIG":
                raise ValueError("Unsupported serial command")

            payload = encode_json_line(command).encode("utf-8")
            try:
                written = self._connection.write(payload)
                if written != len(payload):
                    raise SerialConnectionError("Serial write was incomplete")
                self._connection.flush()
                return self._wait_for_ack(request_id, expected_command)
            except (SerialProtocolError, ControllerCommandError):
                raise
            except Exception as error:
                self._mark_disconnected()
                raise SerialConnectionError("Serial connection was lost: " + str(error)) from error
        finally:
            self._request_lock.release()

    def _wait_for_ack(self, request_id, expected_command):
        deadline = time.monotonic() + self._timeout_seconds
        unexpected_messages = 0
        while time.monotonic() < deadline:
            try:
                line = self._read_line(deadline)
            except SerialProtocolError:
                raise
            except Exception as error:
                self._mark_disconnected()
                raise SerialConnectionError("Serial connection was lost: " + str(error)) from error

            if line is None:
                continue
            try:
                message = parse_serial_message(line)
            except (UnicodeDecodeError, ValueError) as error:
                raise SerialProtocolError("ESP32 returned invalid JSON: " + str(error)) from error

            if message.get("request_id") != request_id:
                unexpected_messages += 1
                logger.warning("Ignoring serial message with an unexpected request_id")
                if unexpected_messages >= 32:
                    raise SerialProtocolError("Too many unexpected serial messages")
                continue

            if message.get("command") != expected_command:
                raise SerialProtocolError("ESP32 response command did not match the request")

            if message.get("type") == "ACK" and message.get("success") is True:
                return message
            if message.get("type") == "ERROR":
                error_message = message.get("message")
                if not isinstance(error_message, str) or not error_message:
                    raise SerialProtocolError("ESP32 returned an invalid ERROR response")
                raise ControllerCommandError(error_message)
            raise SerialProtocolError("ESP32 returned an invalid acknowledgement")

        raise SerialTimeoutError("Timed out waiting for ESP32 acknowledgement")

    def _read_line(self, deadline):
        line = bytearray()
        while time.monotonic() < deadline:
            chunk = self._connection.read(1)
            if not chunk:
                continue
            line.extend(chunk)
            if len(line) > MAX_SERIAL_MESSAGE_BYTES:
                raise SerialProtocolError(
                    "Serial message exceeds the 4096 byte limit"
                )
            if chunk == b"\n":
                return bytes(line)
        return None
