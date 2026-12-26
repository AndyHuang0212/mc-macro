# Minecraft AFK Macro Tool (mc-macro)

[繁體中文](README.md) | English

A Windows tool with a graphical interface for repeating actions and recording / replaying input in Minecraft.

> The interface is in Traditional Chinese. Where this document refers to an on-screen label, the original text is shown in parentheses.

## Features

- **Repeated actions**: left click, right click, sneak, jump, move forward, and custom keys. Each can be set to repeated presses or a continuous hold, with configurable hold time, interval, random jitter, and run duration.
- **Record / replay**: records keyboard, mouse button, and scroll wheel input over a period of time for repeated replay. Supports repeat count, interval between rounds, and speed multiplier, and can save to / load from `.json`.
- **Background mode**: sends input directly to the selected Minecraft window. The game doesn't need to be in the foreground, so you can do other things at the same time.
- **Global hotkeys**:

| Hotkey | Function |
|---|---|
| F6 | Start / stop repeated actions |
| F8 | Start / stop recording |
| F9 | Start / stop replay |
| F10 | Stop everything |

## Installation and Usage

### Download the executable

Download `McMacro.exe` from [Releases](https://github.com/AndyHuang0212/mc-macro/releases/latest) and double-click it. Python is not required. Settings are saved in `mc_macro_config.json` next to the exe, so keep it in a folder you can write to.

> The exe is not code-signed and it simulates keyboard and mouse input, so antivirus software or Windows SmartScreen may warn about it. On the SmartScreen prompt, choose "More info" → "Run anyway". If you would rather not, run from source as described below.

### Run from source

Requirements: Windows, Python 3.9 or later.

```bat
start.bat
```

Or manually:

```bat
py -m pip install -r requirements.txt
py mc_macro.py
```

### Build the executable

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

The result is `dist\McMacro.exe`.

## Using Background Mode

1. In the game, press **F3 + P** to turn off "Pause on lost focus".
2. Leave the game on the normal play screen (no inventory or menu open), and do not minimize the game window.
3. Under Output method (輸出方式) at the bottom of the interface, choose Background (背景) and select the Minecraft window.
4. Press start or use a hotkey, then switch away and do other things.

Background mode uses `PostMessage` to send messages to the window. Whether it works depends on the game version and launcher, and may vary between environments. Foreground mode uses `SendInput`.

## Limitations

- Mouse movement / camera rotation is not recorded. Keep the camera still while recording.
- If Minecraft is running as administrator, this tool must also be run as administrator.
- In background mode, clicks always land at the center of the window (the crosshair).

## Disclaimer

Many multiplayer servers prohibit macros or AFK programs, and using them may get you banned. Use this tool only in single-player, or where the server rules allow it. The author is not responsible for any consequences.

## License

[MIT](LICENSE)
