# Models

The same command parser handles model output and literal input. `run` needs a
configured model or the explicit offline demo. The repository's
[example config](../examples/config.toml) selects `echo` by default.

```sh
python3 -m scubadive --config examples/config.toml models
python3 -m scubadive --config examples/config.toml run --model echo "rehearse"
```

`echo` returns fixed commands. It does not interpret requests. To try another
model, set `model` and `base_url` for the `local` entry and use `--model local`.
The server must already be running. Use `api_key_env` to reference a variable
when authentication is necessary. Keep keys out of config files.

## What the provider receives

A request includes the command instructions, saved global notes if present,
recent conversation, the goal and previous results. Without vision there is no
automatic capture. `run --vision` adds a **full display** before each decision,
including the first. Model input leaves the process even when desktop actions
are simulated. Use an endpoint you trust. Scubadive does not control its logs.

## Providers

| `provider` value | Class | Behaviour |
| --- | --- | --- |
| `echo` | `EchoModel` | Pops `spec.extra["replies"]` (list) or returns `spec.extra["reply"]`; otherwise `""`. Offline, deterministic. |
| `openai-compatible` (also `openai`, `openai_compatible`, `http`) | `OpenAICompatibleModel` | POST `<base_url>/chat/completions`, OpenAI chat body, optional `Authorization: Bearer <key>`, returns `choices[0].message.content` |
| `command` (also `cli`, `exec`) | `CommandModel` | Runs `spec.command`; JSON prompt on stdin; stdout is the reply |
| `script` (also `python`) | `ScriptModel` | Calls `spec.extra["fn"]` in-process; returns `str` or `ModelResponse` |

### OpenAI-compatible endpoint

The URL is `base_url`, then `OPENAI_BASE_URL`, then the public OpenAI API
base if neither is set. Scubadive appends `/chat/completions` unless the URL
already ends in it. Set an explicit base for a local-only integration. The
current image uses a `data:image/png;base64,` URL. The model must accept image
parts. A request containing an image does not prove the model used it.

### Command provider

Use only a program you trust. It runs with the caller's permissions and inherits
the process environment. Rehearsal does not sandbox the provider. It receives
JSON on stdin: `model`, `messages`, `prompt` and `reasoning`. Each message has
`role` and `content`; optional `name` and `image` carry a name and base64 PNG.
The `prompt` string contains text only. Write one desktop command per line to
stdout. A nonzero exit is a provider error.

### Python model

Supply a Python object with `complete(messages)` returning a string, or use a
`script` model with a Python callable. A TOML file cannot embed a callable.
See the [session example](recipes.md) and [configuration reference](reference-config.md).

## Adding a provider

1. Subclass `ChatModel` and implement `complete(messages, **kwargs) -> str`.
2. Register its name in `ModelRegistry.get` (map to your class).
3. Add a test in `scubadive/tests/test_models.py` (local `HTTPServer` fixture
   pattern avoids network).
4. Re-run `python3 tools/build_wiki.py` if you changed `ModelSpec`/`Config`.
