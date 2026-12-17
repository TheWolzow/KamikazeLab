# ESP32 PID configuration protocol

KamikazeLab sends one UTF-8 JSON Lines command over the selected USB Serial port.
The line ends with a newline byte; the maximum accepted incoming line is 4096 bytes.
The configured baud rate is used in both directions. No telemetry or motor
commands are part of this interface.

## Command

~~~json
{"type":"SET_PID_CONFIG","request_id":1,"config":{"rate":{"roll":{"p":0.05,"i":0.01,"d":0.0,"i_limit":0.3},"pitch":{"p":0.05,"i":0.01,"d":0.0,"i_limit":0.3},"yaw":{"p":0.02,"i":0.0,"d":0.0,"i_limit":0.0}},"angle":{"roll":{"p":1.0},"pitch":{"p":1.0}}}}
~~~

The numbers above are an example only. KamikazeLab serializes the values
currently entered in the PID fields.

Supported configuration keys are exactly:

- rate.roll, rate.pitch, rate.yaw: p, i, d, i_limit.
- angle.roll, angle.pitch: p.

The firmware should reject malformed JSON, unknown command types, missing or
unsupported fields, and non-finite numeric values. It should validate the
values against the firmware's own safe limits before changing the active
controller configuration.

## Replies

After the configuration has been validated and applied, reply with an ACK
using the same request_id and command:

~~~json
{"type":"ACK","request_id":1,"command":"SET_PID_CONFIG","success":true}
~~~

If the command cannot be applied, reply with an ERROR:

~~~json
{"type":"ERROR","request_id":1,"command":"SET_PID_CONFIG","message":"Invalid PID values"}
~~~

The firmware should send exactly one newline-terminated response for each
command. It must not send ACK just because the bytes were received or parsed:
ACK means the requested configuration was accepted and applied. Unknown or
stale request IDs must not be used as confirmation for a later command.

KamikazeLab allows one PID command to wait for an ACK at a time. Its timeout is
three seconds. It ignores valid responses with other request IDs, rejects
malformed JSON, and closes the connection if Serial reports that the device
was removed during an exchange.

## Firmware work required

1. Read bounded newline-terminated Serial messages at the selected baud rate.
2. Parse JSON and validate the command type, request ID, and supported PID keys.
3. Validate coefficient ranges using limits defined by the controller firmware.
4. Apply all Rate and Angle values as one configuration update.
5. Reply with the matching ACK only after the update succeeds; otherwise reply
   with ERROR and a useful message.
6. Avoid emitting debug text on the same Serial stream, since the desktop
   application expects JSON Lines there.
