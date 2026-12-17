"""Builds and sends the supported PID configuration command."""

try:
    from ..models.pid import validate_pid_config
except ImportError:
    # Also supports running backend/main.py directly as an Electron child process.
    from models.pid import validate_pid_config


def send_pid_config(serial_manager, request_id, config):
    validated_config = validate_pid_config(config)
    command = {
        "type": "SET_PID_CONFIG",
        "request_id": request_id,
        "config": validated_config,
    }
    return serial_manager.send_pid_command(command, request_id)
