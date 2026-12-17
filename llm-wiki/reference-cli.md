# Reference: CLI

Generated from `scubadive.cli.build_parser()`.

`scubadive`: Rehearse desktop commands and review model actions

## Global options

- `-h`, `--help`: show this help message and exit
- `--config`: config file (JSON or TOML)

## `scubadive platforms`

(no options)

## `scubadive models`

(no options)

## `scubadive parse`

- positional `text`
- `--width` <width>, type `float`
- `--height` <height>, type `float`
- `--strict` <strict> (default `False`)

## `scubadive replay`

- positional `file`

## `scubadive exec`

- positional `text`
- `--platform` <platform>
- `--record` FILE: create a sanitized JSONL action record
- `--live` <live> (default `False`): send these literal commands to the desktop
- `--vision` <vision> (default `False`): allow explicit screenshot commands

## `scubadive run`

- positional `prompt`
- `--model` <model>
- `--platform` <platform>
- `--steps` <steps>, type `int` (default `1`)
- `--persist` <persist> (default `False`)
- `--verbose` <verbose> (default `False`)
- `--record` FILE: create a sanitized JSONL action record
- `--live` <live> (default `False`): review each proposed action before desktop input
- `--vision` <vision> (default `False`): send a full display image to the model before every step

## `scubadive prompt`

- `--width` <width>, type `float`
- `--height` <height>, type `float`

## `scubadive serve`

- `--host` <host>
- `--port` <port>, type `int`
- `--platform` <platform>
