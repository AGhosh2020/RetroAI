# RetroAI

RetroAI is a retro-style AI BBS server for Telnet clients. It provides a
text-based interface for selecting AI models, entering AI chat mode,
configuring model sampling parameters, viewing server information, and
using locally hosted AI models through LM Studio.

The interface is designed to work with modern systems while retaining
compatibility with simple and vintage-style Telnet environments.

## Screenshots

### RetroAI server

RetroAI v2.0.1 running on Windows, macOS and Fedora Linux.

![RetroAI server on Windows](docs/screenshots/server-windows.png)

![RetroAI server on macOS Tahoe 26](docs/screenshots/server-macos.png)

![RetroAI server on Fedora Linux with a different Telnet port](docs/screenshots/server-fedora-telnet-port-2323.png)

### LM Studio

Tested with LM Studio 0.4.30 (Build 2).

![LM Studio version](docs/screenshots/lm-studio-version.png)

![LM Studio Local Server](docs/screenshots/lm-studio-model-server.png)

![LM Studio Engine Protocol disabled](docs/screenshots/lm-studio-engine-protocol.png)

### Windows 10/11 + PuTTY

RetroAI has also been tested using PuTTY as a Telnet client on Windows 10/11.

![RetroAI PuTTY welcome](docs/screenshots/putty-welcome.png)

![RetroAI PuTTY information](docs/screenshots/putty-info.png)

![RetroAI PuTTY model selection](docs/screenshots/putty-model-selection.png)

![RetroAI PuTTY chat](docs/screenshots/putty-chat.png)

### Windows 11 + Microsoft Telnet Client

The deprecated Microsoft Telnet Client on Windows 11 (see
[Known issues](#known-issues)).

![RetroAI Windows 11 Telnet connect](docs/screenshots/ms-telnet-win11-connect.png)

![RetroAI Windows 11 Telnet welcome](docs/screenshots/ms-telnet-win11-welcome.png)

![RetroAI Windows 11 Telnet information](docs/screenshots/ms-telnet-win11-info.png)

![RetroAI Windows 11 Telnet chat](docs/screenshots/ms-telnet-win11-chat.png)

### Fedora Linux + Telnet

![RetroAI Fedora Linux Telnet connect](docs/screenshots/fedora-telnet-connect.png)

![RetroAI Fedora Linux Telnet model selection](docs/screenshots/fedora-telnet-model-selection.png)

![RetroAI Fedora Linux Telnet chat](docs/screenshots/fedora-telnet-chat.png)

![RetroAI Fedora Linux Telnet configuration and help](docs/screenshots/fedora-telnet-config-help.png)

### macOS Tahoe 26 + GTelnet

![RetroAI macOS GTelnet connect](docs/screenshots/macos-gtelnet-connect.png)

![RetroAI macOS GTelnet model selection](docs/screenshots/macos-gtelnet-model-selection.png)

![RetroAI macOS GTelnet chat](docs/screenshots/macos-gtelnet-chat.png)

![RetroAI macOS GTelnet unload](docs/screenshots/macos-gtelnet-unload.png)

### Windows 95

RetroAI running through the Windows 95 Microsoft Telnet Client in 86Box (LAN network).

![RetroAI Windows 95 welcome](docs/screenshots/windows-95-welcome.png)

![RetroAI Windows 95 Telnet version](docs/screenshots/windows-95-about-telnet.png)

![RetroAI Windows 95 model selection](docs/screenshots/windows-95-model-selection.png)

![RetroAI Windows 95 chat](docs/screenshots/windows-95-chat.png)

![RetroAI Windows 95 nodes](docs/screenshots/windows-95-nodes.png)

### MS-DOS 6.22

RetroAI running through mTCP Telnet in an MS-DOS 6.22 environment in 86Box (9600 bps).

![RetroAI MS-DOS connect](docs/screenshots/msdos-connect.png)

![RetroAI MS-DOS welcome](docs/screenshots/msdos-welcome.png)

![RetroAI MS-DOS model selection](docs/screenshots/msdos-model-selection.png)

![RetroAI MS-DOS chat](docs/screenshots/msdos-chat.png)

![RetroAI MS-DOS unload](docs/screenshots/msdos-unload.png)

## Current Release

**RetroAI v2.0.1**

v2.0.1 is a bug-fix release. It does not add new features.

### v2.0.1 bug fixes

- Fixed the text cursor and input problems on the Windows 95/98 Microsoft
  Telnet Client and mTCP Telnet caused by the NUL byte that Telnet clients
  send after Enter (CR+NUL).
- Fixed a crash when LM Studio is running but has no models available.
  RetroAI now shows a message instead of disconnecting the user.
- Fixed disconnect handling in `CONFIG`, chat, and model selection, so a
  client that closes the connection no longer leaves the session running or
  writes false errors to `retroai.log`.
- Fixed refused connections (when the server is full) staying in the node
  list and eventually blocking every new user.
- Fixed an error when unloading the current model failed while loading
  another model.
- Fixed a temperature of `0.0` being displayed as `MODEL DEFAULT`.
- Fixed incorrect redraw when using Backspace across a line wrap in the
  `CONFIG` prompts.
- Pressing `N` or `P` at the end or start of the model list now shows a
  message instead of silently redrawing the list.
- Clearer startup messages when the Telnet port is already in use or
  permission is denied (Linux ports below 1024).

The **v2.0.1 GitHub release** includes its own separate
`README-2.0.1.md`, which documents this specific version for users
downloading it from the GitHub Releases section. The v2.0.0 release has its
own `README-2.0.0.md`. These release READMEs are not required for normal
use of the project.

## Features

Features introduced in v2.0.0 and available in v2.0.1:

- Native LM Studio API support.
- OpenAI-compatible API support.
- Streaming AI responses.
- Model thinking/reasoning output when available.
- Multiple simultaneous Telnet users.
- Maximum user limit of 10 by default.
- Optional unlimited-user mode with `--allow-unlimited-users`.
- Configurable temperature.
- Configurable maximum output tokens.
- Configurable Top-P, Top-K, Min-P, and Repeat Penalty where supported.
- ASCII terminal encoding by default.
`--encoding {ascii,utf-8}` — Select terminal/output encoding (default: `ascii`).
- Optional LM Studio API-key authentication.
- Configurable LM Studio host and API port.
- Configurable RetroAI Telnet listening port.
- Debug mode with diagnostic output and raw API JSON.
- Error-only logging to `retroai.log`.
- IPv4 validation for the LM Studio host.
- Per-client connection handling and server-side IP-aware error logging.
- Retro-style BBS commands including `HELP`, `INFO`, `CONFIG`, `LOAD`,
  `CHAT`, `NODES`, `RESET`, `CLEAR`, `UNLOAD`, `DATETIME`, and `QUIT`.
- GNU General Public License v3.

## Requirements

### Tested versions

RetroAI v2.0.1 has been tested with:

```text
LM Studio 0.4.30 (Build 2)
Python 3.15.2
telnetlib3 5.0.3
```

Tested operating systems for the RetroAI server (Python 3.15.2 on all of
them):

```text
Windows
macOS Tahoe 26
Fedora 45 Linux (RetroAI server and LM Studio server)
```

RetroAI requires Python 3 and these third-party packages:

```text
requests
telnetlib3
```

The other imported modules are part of Python's standard library.

## Installation

A virtual environment is recommended, but it is not required.

### Windows

```text
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python server.py
```

### Linux

```text
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

### macOS

```text
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

### Linux and macOS: Telnet port 23

On Linux, ordinary users cannot listen on ports below 1024, so the default
Telnet port 23 may fail with `Permission denied`. Use a higher port:

```text
python server.py --telnet-port 2323
```

Then connect your Telnet client to port 2323.

Do not commit `.venv` or `venv` to Git.

## LM Studio

RetroAI supports two API modes:

- `lmstudio_api` — LM Studio's native API.
- `openai_compatible_api` — LM Studio's OpenAI-compatible Responses API.

If `--api-mode` is omitted, RetroAI uses `lmstudio_api` by default.

By default, RetroAI expects LM Studio at:

```text
127.0.0.1:1234
```

For LM Studio running on another computer:

```text
python server.py --lm-host 192.168.1.50 --lm-port 1234
```

Make sure the LM Studio Local Server is configured to accept LAN
connections and that the firewall allows the LM Studio API port.

RetroAI's Telnet server listens on:

```text
0.0.0.0:23
```

by default.

Make sure the firewall allows the RetroAI Telnet port.

### API mode

Native LM Studio API:

```text
python server.py --api-mode lmstudio_api
```

OpenAI-compatible API:

```text
python server.py --api-mode openai_compatible_api
```

## API key

API-key authentication is optional.

When the selected LM Studio server requires authentication:

```text
python server.py --api-key YOUR_API_KEY
```

Never publish a real API key in GitHub, screenshots, command history, or
logs.

## Command-line usage

Only server-level options are configured from the command line. Model
sampling parameters such as temperature, maximum output tokens, Top-P,
Top-K, Min-P, and Repeat Penalty are configured through the Telnet
`CONFIG` menu and are not global command-line arguments.

Show help:

```text
python server.py --help
```

Run normally:

```text
python server.py
```

Enable debug output:

```text
python server.py --debug
```

Use a different LM Studio host and port:

```text
python server.py --lm-host 192.168.1.50 --lm-port 1234
```

Use a different Telnet port:

```text
python server.py --telnet-port 2323
```

Use unlimited Telnet users:

```text
python server.py --allow-unlimited-users
```

By default, RetroAI allows a maximum of 10 connected users.

Use UTF-8 instead of the default ASCII encoding:

```text
python server.py --encoding utf-8
```

Select the API mode:

```text
python server.py --api-mode lmstudio_api
python server.py --api-mode openai_compatible_api
```

Combine options:

```text
python server.py --lm-host 192.168.1.50 \
    --lm-port 1234 \
    --telnet-port 2323 \
    --api-mode openai_compatible_api \
    --encoding utf-8 \
    --api-key YOUR_API_KEY
```

Enable unlimited users with the OpenAI-compatible API:

```text
python server.py --api-mode openai_compatible_api \
    --allow-unlimited-users
```

## BBS commands

Once connected through Telnet:

```text
HELP      - Show available commands.
INFO      - Show RetroAI server information and configuration.
CONFIG    - Configure model sampling and chat settings.
LEGACY    - Toggle legacy terminal compatibility mode.
LOAD      - Select and load an AI model.
CHAT      - Enter AI chat mode.
NODES     - Show connected Telnet users.
RESET     - Reset settings and clear conversation history.
CLEAR     - Clear the terminal screen.
UNLOAD    - Unload the current AI model.
DATETIME  - Show the current server date and time.
QUIT      - Disconnect from RetroAI.
```

## Streaming

RetroAI supports streaming AI responses. Text is displayed as it is
received rather than waiting for the entire response to finish.

Where the selected API/model provides it, RetroAI can also display
thinking/reasoning output and generation statistics.

If a stream terminates unexpectedly after useful thinking or answer text
has already been received, RetroAI attempts to preserve the received
content rather than discarding it solely because the stream did not
complete normally.

Statistics are only available when the API provides them.

## Configuration

The Telnet `CONFIG` menu can configure:

- Temperature.
- Maximum output tokens.
- Top-P.
- Top-K.
- Min-P.
- Repeat Penalty.
- Thinking/reasoning display where supported.

Some sampling parameters are backend/model dependent. If the selected
model or API rejects a value, RetroAI reports that the setting was not
changed.

## Multiple users

RetroAI supports multiple simultaneous Telnet users.

The default maximum is:

```text
10 users
```

Use:

```text
python server.py --allow-unlimited-users
```

to remove the configured user limit.

Each Telnet connection has its own client/session state.

## Logging and troubleshooting

RetroAI writes error logs to:

```text
retroai.log
```

The log file is created only when an error is actually logged.

Debug mode is intended for the person running the RetroAI server:

```text
python server.py --debug
```

Debug mode can report additional diagnostic information such as raw API
JSON and model thinking/reasoning output when available.

Never publish API keys or sensitive information from `retroai.log`.

## Known issues

### Model compatibility

Some AI models may not work correctly with RetroAI's terminal interface
or may not work at all.

Model behavior, supported sampling parameters, reasoning output,
streaming behavior, and API compatibility can vary between models.
RetroAI cannot guarantee that every model will behave correctly.

### LM Studio Engine Protocol

It is recommended to **disable LM Studio Engine Protocol** when using
RetroAI.

During testing, enabling LM Studio Engine Protocol caused some models
to behave incorrectly or fail to work through RetroAI.

If a model does not work as expected, disable LM Studio Engine Protocol
in LM Studio and try again.

### Microsoft Telnet Client on Windows 10/11

The Microsoft Telnet Client available as an optional Windows feature on
Windows 10/11 is deprecated and still has some minor bugs. They sometimes
appear when you first connect to the RetroAI server, for example minor
display or cursor glitches in the first screens. The client can also behave
differently depending on the configuration, for example when the RetroAI
Telnet server runs on computer X and the client runs on computer Y.

If you see problems, use PuTTY or another Telnet client on modern
Windows.

The Telnet client versions/behavior on Windows XP, Vista, 7, 8, and 8.1
have not been fully documented or tested for this project, so RetroAI
does not make a compatibility claim for those versions.

### Windows 95/98 Telnet Client

Based on testing, the Microsoft Telnet Client on Windows 95/98 did not
show the minor initial-connection issues seen with the deprecated
Microsoft Telnet Client on modern Windows 10/11.

Windows 95/98 testing was performed in 86Box.

### Vintage Telnet environments

RetroAI has been tested with vintage-style Telnet environments, but
compatibility is not guaranteed for every Telnet client or terminal
configuration.

## Tested and documented environments

### Windows 95 RTM + Microsoft Telnet Client

RetroAI has been documented running through the Microsoft Telnet Client
included with Windows 95 RTM in 86Box. The Windows 95 environment connects
to the RetroAI server over an emulated LAN network.

### MS-DOS 6.22 + mTCP Telnet

RetroAI has been documented running through MS-DOS 6.22 using mTCP
Telnet in 86Box. This environment connects at 9600 bps and works fine
for the most part.

### Modern Windows + PuTTY

RetroAI has also been tested using PuTTY as a Telnet client on a modern
Windows system.

### Fedora 45 Linux

The RetroAI server and the LM Studio server were tested on Fedora 45 Linux,
with the Fedora Linux Telnet client connecting to RetroAI.

### macOS Tahoe 26

The RetroAI server was tested on macOS Tahoe 26 with Python 3.15.2, and
RetroAI was used from the GTelnet client on macOS.

## Demo

The v2.0.0 demonstration video shows RetroAI running with modern and
vintage-style Telnet clients, multiple users, LM Studio, and the
OpenAI-compatible API.

The demonstration includes:

- RetroAI v2.0.0.
- LM Studio.
- RetroAI Telnet server.
- PuTTY.
- Windows 95 in 86Box using the Microsoft Telnet Client.
- MS-DOS 6.22 in 86Box using mTCP Telnet.
- Multiple Telnet users.
- Same and different AI models.
- Streaming responses.
- LM Studio API.
- OpenAI-compatible API.
- Default RetroAI settings.

**YouTube:** https://www.youtube.com/watch?v=0zUEdi5PQGc

The demonstration uses the default RetroAI settings unless otherwise
shown in the video.

## Release documentation

The main `README.md` is the current project documentation.

For the v2.0.1 release, a separate `README-2.0.1.md` is included with
the **GitHub v2.0.1 release download**. This release README documents
that specific version and is intended for users downloading v2.0.1
from the GitHub Releases section.

The v2.0.0 release has its own `README-2.0.0.md`, included with the
**GitHub v2.0.0 release download**.

## Project

GitHub repository:

https://github.com/AGhosh2020/RetroAI

## License

RetroAI is licensed under the GNU General Public License v3.

See [LICENSE](LICENSE) for the full license text.

Copyright (C) 2026 Aniruddha Ghosh.
