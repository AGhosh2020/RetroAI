# RetroAI

RetroAI is a retro-style AI BBS server for Telnet clients. It provides a
text-based interface for selecting AI models, entering AI chat mode,
configuring model sampling parameters, viewing server information, and
using locally hosted AI models through LM Studio.

The interface is designed to work with modern systems while retaining
compatibility with simple and vintage-style Telnet environments.

## Screenshots

### RetroAI on modern Windows

![RetroAI server terminal](docs/screenshots/modern-windows-server-terminal.png)


### Windows 10/11 + PuTTY

RetroAI has also been tested using PuTTY as a Telnet client on Windows 10/11.

![RetroAI Windows 10/11 PuTTY model selection](docs/screenshots/windows-10-11-putty-model-selection.png)

![RetroAI Windows 10/11 PuTTY model loading](docs/screenshots/windows-10-11-putty-model-loading.png)

![RetroAI Windows 10/11 PuTTY thinking](docs/screenshots/windows-10-11-putty-thinking.png)

![RetroAI Windows 10/11 PuTTY chat](docs/screenshots/windows-10-11-putty-chat.png)

### Windows 95

RetroAI running through the Windows 95 Microsoft Telnet Client in 86Box.

![RetroAI Windows 95 model selection](docs/screenshots/windows-95-model-selection.png)

![RetroAI Windows 95 chat](docs/screenshots/windows-95-chat.png)

### MS-DOS 6.22

RetroAI running through mTCP Telnet in an MS-DOS 6.22 environment in 86Box.

![RetroAI MS-DOS chat](docs/screenshots/msdos-chat.png)

![RetroAI MS-DOS model selection](docs/screenshots/msdos-model-selection.png)

### LM Studio configuration

![LM Studio Engine Protocol](docs/screenshots/lm-studio-engine-protocol.png)

![LM Studio different port configuration](docs/screenshots/different-port-number.png)

## Current Release

**RetroAI v2.0.0**

v2.0.0 is a major release that expands RetroAI beyond the original LM
Studio integration and adds additional configuration and multi-user
capabilities.

The detailed `README-2.0.0.md` is provided separately with the
**v2.0.0 GitHub release** for users downloading that release from the
GitHub Releases section. It is not required for normal use of the
project.

## v2.0.0 highlights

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

RetroAI v2.0.0 has been tested with:

```text
LM Studio 0.4.22 (Build 1)
Python 3.13.14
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
LOAD      - Select and load an AI model.
CHAT      - Enter AI chat mode.
NODES     - Show connected Telnet users.
RESET     - Reset chat/model configuration values.
CLEAR     - Clear the screen and conversation history.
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
Windows 10/11 may not work correctly with RetroAI in some configurations.

In particular, problems may occur when:

- RetroAI's Telnet server is running on computer X.
- The Microsoft Telnet Client is running on computer Y.
- Computer Y connects to the RetroAI Telnet server on computer X.

This client has caused compatibility problems during testing.

The Telnet client versions/behavior on Windows XP, Vista, 7, 8, and 8.1
have not been fully documented or tested for this project, so RetroAI
does not make a compatibility claim for those versions.

### Windows 95/98 Telnet Client

Based on testing, the Microsoft Telnet Client on Windows 95/98 did not
show the same issue observed with the optional Microsoft Telnet Client
on modern Windows 10/11.

Windows 95/98 testing was performed in 86Box.

### Vintage Telnet environments

RetroAI has been tested with vintage-style Telnet environments, but
compatibility is not guaranteed for every Telnet client or terminal
configuration.

## Tested and documented environments

### Windows 95 RTM + Microsoft Telnet Client

RetroAI has been documented running through the Microsoft Telnet Client
included with Windows 95 RTM in 86Box.

### MS-DOS 6.22 + mTCP Telnet

RetroAI has been documented running through MS-DOS 6.22 using mTCP
Telnet in 86Box.

### Modern Windows + PuTTY

RetroAI has also been tested using PuTTY as a Telnet client on a modern
Windows system.

The Windows 95 and MS-DOS demonstration environments use an emulated
56,000-bps Hayes-compatible modem and SLIP networking in 86Box. This is
part of the retro networking environment used for the demonstration,
not a requirement of RetroAI itself.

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

For the v2.0.0 release, a separate `README-2.0.0.md` is included with
the **GitHub v2.0.0 release download**. This release README documents
that specific version and is intended for users downloading v2.0.0
from the GitHub Releases section.

## Project

GitHub repository:

https://github.com/AGhosh2020/RetroAI

## License

RetroAI is licensed under the GNU General Public License v3.

See [LICENSE](LICENSE) for the full license text.

Copyright (C) 2026 Aniruddha Ghosh.
