# Glossary

| Term | Meaning |
| --- | --- |
| **Scubadive** | This clean-room desktop computer-use agent project |
| **Original app** | The shipped macOS agent this repo re-implements (`com.openai.sky.dive`) |
| **Reply** | Model output containing line-based desktop commands |
| **Picture** | Current screen frame in points; the coordinate space for commands |
| **Picture points / pixels** | Commands use display points. A scaled PNG can contain more pixels than points. |
| **Command** | `scubadive.commands.Command` flat dataclass for one parsed line |
| **parse_reply** | Lenient parser: returns valid prefix + first error; enforces 8192-byte limit |
| **parse_commands** | Strict parser: raises `CommandError` on the first bad line |
| **Executor** | `DesktopExecutor`; runs commands and tracks holds, confirmations, screenshots |
| **Hold state** | Currently held keys, modifiers, and mouse buttons; cleared by `release` |
| **Annotation** | Glass drawing node on the desktop or a canvas; dismissed by plain left click |
| **Drawing node** | `DrawingNode` of kind platter/rect/line/polyline/circle/arc/label |
| **Canvas** | Attached drawing window; at most 32; unique node ids across desktop + canvases |
| **Ink** | Freehand/pen/text/selection/eraser/background layer per canvas |
| **Selection** | Lifted stroke(s) for copy/cut/paste in `InkState` |
| **Confirm** | Review click, local Mac only: `confirm MILLISECONDS X,Y` then a click after deadline |
| **Symbolic hotkey** | System-defined hotkey names (e.g. `spotlight`, `mission_control`) |
| **Preset speed** | `deliberate` 600, `balanced` 1200, `fast` 3000 points/second |
| **ModelSpec** | User-defined model option (provider, endpoint, model, key, temperature, command, extra) |
| **Provider** | Model transport: `echo`, `openai-compatible`, `command`, `script` |
| **Session** | One model -> commands -> executor -> picture loop (`scubadive.session.Session`) |
| **Action record** | Ordered, content-free action metadata. Replay never dispatches input. |
| **Dispatch** | The adapter accepted the action. Only a separate observation can confirm an app effect. |
| **SessionEvent** | Event emitted by `Session` (`input.text.append`, `computer.commands`, ...) |
| **Scubadive v1** | Wire event protocol; JSON events with `type`, max 65,536 bytes |
| **CLIENT_EVENTS / SERVER_EVENTS** | Event vocabularies, client -> engine vs engine -> client |
| **TaskStore** | SQLite-backed store modelled on `primary.sqlite3` v2 |
| **Task record** | JSON blob with id, title, state (active/queued/done), request, timestamps, hidden |
| **Note files** | Memory notes (`memory.md`, `preferences.md` at task id 0; per-task notes) |
| **MemoryPlatform** | In-memory platform recording actions; used in tests and offline runs |
| **Dry run** | Backend mode that records actions without touching the OS |
| **Capabilities** | `PlatformCapabilities` flags that drive validation (local_mac, symbolic_hotkeys, ...) |
| **Omarchy** | Linux desktop distribution target; Wayland/Hyprland backend via ydotool/grim |
| **WSL** | Windows Subsystem for Linux; drives Windows via PowerShell/User32 |
| **Annex B** | Start-code prefixed H.264/H.265 NAL stream format |
| **Opus** | 48 kHz stereo audio codec; encode/decode via ffmpeg helpers |
| **Frame tokens** | 14-px patch-grid estimate of vision token cost (`codec.frame_tokens`) |
| **FINDINGS.md** | Reverse-engineering evidence ledger for the shipped app |
| **PROTOCOL.md** | Observable contract reproduced by the clean-room package |
| **LLM wiki** | This directory; curated pages + generated references + manifest |
