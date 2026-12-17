"""Native Windows uses the same checked PowerShell bridge as WSL."""

from .wsl import WSLPlatform


class WindowsPlatform(WSLPlatform):
    name = "windows"
