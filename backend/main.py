"""JSON Lines child process launched by Electron."""

import logging
import sys

from communication.protocol import MAX_BACKEND_LINE_BYTES, encode_json_line, parse_json_object
from communication.serial_manager import SerialManager, list_serial_ports
from services.pid_service import send_pid_config


logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def _write_response(response):
    sys.stdout.write(encode_json_line(response))
    sys.stdout.flush()


def _discard_rest_of_line():
    while True:
        remainder = sys.stdin.buffer.readline(MAX_BACKEND_LINE_BYTES + 1)
        if not remainder or remainder.endswith(b"\n"):
            return


def _handle_request(request, serial_manager):
    request_id = request.get("id")
    request_type = request.get("type")

    if request_type == "shutdown":
        return {"id": request_id, "ok": True, "shutdown": True}, True
    if request_type == "list_ports":
        return {"id": request_id, "ok": True, "ports": list_serial_ports()}, False
    if request_type == "connect":
        status = serial_manager.connect(request.get("port"), request.get("baud_rate"))
        return {"id": request_id, "ok": True, **status}, False
    if request_type == "disconnect":
        return {"id": request_id, "ok": True, **serial_manager.disconnect()}, False
    if request_type == "connection_status":
        return {"id": request_id, "ok": True, **serial_manager.status()}, False
    if request_type == "set_pid_config":
        serial_request_id = request.get("request_id")
        ack = send_pid_config(serial_manager, serial_request_id, request.get("config"))
        return {
            "id": request_id,
            "ok": True,
            "connected": True,
            "ack": ack,
        }, False
    raise ValueError("Unknown backend request type")


def run():
    serial_manager = SerialManager()
    while True:
        raw_line = sys.stdin.buffer.readline(MAX_BACKEND_LINE_BYTES + 1)
        if not raw_line:
            break
        if len(raw_line) > MAX_BACKEND_LINE_BYTES:
            if not raw_line.endswith(b"\n"):
                _discard_rest_of_line()
            _write_response({
                "id": None,
                "ok": False,
                "error": "Backend request exceeds the maximum line size",
                "connected": serial_manager.connected,
            })
            continue

        request_id = None
        try:
            request = parse_json_object(raw_line)
            request_id = request.get("id")
            response, should_shutdown = _handle_request(request, serial_manager)
        except Exception as error:
            logger.warning("Backend request failed: %s", error)
            response = {
                "id": request_id,
                "ok": False,
                "error": str(error),
                "connected": serial_manager.connected,
            }
            should_shutdown = False

        _write_response(response)
        if should_shutdown:
            break

    serial_manager.disconnect()


if __name__ == "__main__":
    run()
