"""JSON Lines helpers used by the Electron and ESP32 links."""

import json


MAX_SERIAL_MESSAGE_BYTES = 4096
MAX_BACKEND_LINE_BYTES = 65536


def _reject_json_constant(value):
    raise ValueError("Invalid JSON number: " + value)


def encode_json_line(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ) + "\n"


def parse_json_object(value):
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="strict")
    parsed = json.loads(value, parse_constant=_reject_json_constant)
    if not isinstance(parsed, dict):
        raise ValueError("JSON message must be an object")
    return parsed


def parse_serial_message(line):
    if len(line) > MAX_SERIAL_MESSAGE_BYTES:
        raise ValueError("Serial message exceeds the 4096 byte limit")
    return parse_json_object(line.rstrip(b"\r\n"))
