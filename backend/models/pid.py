"""PID configuration schema and validation."""

import math


RATE_AXES = ("roll", "pitch", "yaw")
RATE_FIELDS = ("p", "i", "d", "i_limit")
ANGLE_AXES = ("roll", "pitch")
ANGLE_FIELDS = ("p",)


def validate_pid_config(config):
    if not isinstance(config, dict):
        raise ValueError("PID config must be an object")
    if set(config) != {"rate", "angle"}:
        raise ValueError("PID config must contain only rate and angle")

    normalized = {}
    schemas = (
        ("rate", RATE_AXES, RATE_FIELDS),
        ("angle", ANGLE_AXES, ANGLE_FIELDS),
    )
    for section_name, axes, fields in schemas:
        section = config.get(section_name)
        if not isinstance(section, dict) or set(section) != set(axes):
            raise ValueError(section_name + " must contain " + ", ".join(axes))

        normalized_section = {}
        for axis in axes:
            values = section[axis]
            if not isinstance(values, dict) or set(values) != set(fields):
                raise ValueError(
                    section_name + "." + axis + " must contain only " + ", ".join(fields)
                )

            normalized_values = {}
            for field in fields:
                value = values[field]
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ValueError(section_name + "." + axis + "." + field + " must be a number")
                if not math.isfinite(float(value)):
                    raise ValueError(section_name + "." + axis + "." + field + " must be finite")
                normalized_values[field] = float(value)
            normalized_section[axis] = normalized_values
        normalized[section_name] = normalized_section

    return normalized
