# Reference: wire events

Scubadive v1 JSON event vocabulary from `scubadive.protocol`.
These are reference names, not a list of HTTP server features.

- `MAX_EVENT_BYTES` = 65536 bytes
- Event shape: JSON object with string `type`; optional `event_id`, `observed_at_ntp_ms`.

## Client -> engine (`CLIENT_EVENTS`)

- `input.text.append`
- `tool.result.submit`
- `computer.label.updated`
- `computer.safety.started`
- `computer.safety.finished`
- `computer.inspect.started`
- `computer.input.nack`
- `telemetry.report`
- `task.activate`
- `task.dismiss`
- `task.finish`
- `memory.attachment.request`
- `memory.attachment.unavailable`
- `memory.attachment.chunk`
- `memory.history.request`
- `canvas.list`
- `annotations.clear`
- `audio_clear`

## Engine -> client (`SERVER_EVENTS`)

- `session.created`
- `session.history`
- `session.state_snapshot`
- `computer.commands`
- `computer.command.results`
- `memory.history.page`
- `session.closed`

## Error codes

`oversized`, `invalid_json`, `invalid_event`, `unsupported_event`,
`too_many_canvases`, `revision_conflict`, `task_state_conflict`,
`execution_failed`, `rate_limit_exceeded`.

## Helpers

- `WireEvent(type, payload, event_id, observed_at_ntp_ms)`: `to_dict()`, `encode()`, `decode(data)`
- `event`, `session_created`, `computer_commands`, `command_results`,
  `input_text_append`, `tool_result_submit`, `telemetry_report`, `task_event`
- `EventDecoder.decode_line(line, known_types)` collects `errors` and `unsupported`

## Implementation notes

- `WireEvent.decode` rejects payloads larger than 65,536 bytes with
  `ProtocolError("oversized", "Scubadive event exceeds 65,536 bytes.")`.
- Invalid JSON yields `invalid_json`; a JSON value without a string `type`
  yields `invalid_event`.
