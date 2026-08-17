# RetroAI

RetroAI is a retro-style AI BBS server for Telnet clients. It provides a text-based interface for selecting AI models, entering AI chat mode, viewing server information, and using locally hosted AI models through LM Studio.

The interface is designed to work with modern systems while retaining compatibility with simple and vintage-style Telnet environments.

![RetroAI running through Telnet](docs/screenshots/retroai-current-version.png)

## Current Release

**RetroAI v1.0.1**

v1.0.1 is a minor patch release following the initial public release, v1.0.0.

### v1.0.1 changes

- Fixed the `--debug` command-line option so debug mode is correctly enabled.
- Debug status is correctly reported by the server.
- Debug output continues to provide raw LM Studio JSON and model thinking/reasoning output when available.
- No changes to the core BBS interface or normal operation.

The screenshots documenting the original BBS interface were captured with **RetroAI v1.0.0**. They are retained as documentation of the initial public release and are not being presented as v1.0.1 screenshots.

## Features

- Retro-style Telnet BBS interface
- AI model discovery and paginated model selection
- AI chat mode
- `INFO` command for server and configuration information
- Configurable sampling temperature
- Configurable maximum output tokens
- Optional LM Studio API key authentication
- Configurable LM Studio host and API port
- Configurable Telnet listening port
- Debug mode with raw JSON and model thinking/reasoning output when available
- Server-side debug reporting of exceptions to the terminal running RetroAI
- ASCII-oriented terminal output
- Works with modern Telnet clients and vintage-style Telnet environments
- GNU General Public License v3

## Requirements

RetroAI requires Python 3 and these third-party packages:

```text
requests
telnetlib3
```

The other imported modules are part of Python's standard library.

## Installation

A virtual environment is recommended, but it is not required.

### Windows

Create a virtual environment:

```text
python -m venv .venv
```

Activate it:

```text
.venv\Scripts\activate
```

Install dependencies:

```text
python -m pip install -r requirements.txt
```

Run RetroAI:

```text
python server.py
```

### Linux

Create a virtual environment:

```text
python3 -m venv .venv
```

Activate it:

```text
source .venv/bin/activate
```

Install dependencies:

```text
python -m pip install -r requirements.txt
```

Run RetroAI:

```text
python server.py
```

### macOS

Create a virtual environment:

```text
python3 -m venv .venv
```

Activate it:

```text
source .venv/bin/activate
```

Install dependencies:

```text
python -m pip install -r requirements.txt
```

Run RetroAI:

```text
python server.py
```

### Without a virtual environment

A virtual environment is optional. The dependencies can also be installed directly:

```text
python -m pip install -r requirements.txt
python server.py
```

Do not commit `.venv` or `venv` to Git.

## requirements.txt

The repository includes:

```text
requests
telnetlib3
```

Install them with:

```text
python -m pip install -r requirements.txt
```

## LM Studio

RetroAI v1.0.1 currently connects to LM Studio through its **OpenAI-compatible API**.

By default, RetroAI expects LM Studio at:

```text
127.0.0.1:1234
```

For LM Studio running on another computer on the local network:

```text
python server.py --lm-host 192.168.1.50 --lm-port 1234
```

Make sure the LM Studio Local Server is configured to accept LAN connections and that the firewall allows the LM Studio API port.

RetroAI's Telnet server listens on:

```text
0.0.0.0:23
```

by default. Make sure the firewall allows the RetroAI Telnet port.

For users, the `INFO` screen displays the actual local Telnet address used by the current connection rather than the bind address `0.0.0.0`.

### LM Studio example

![LM Studio Local Server](docs/screenshots/lm-studio-local-server.png)

## API key

LM Studio API authentication is optional.

When authentication is enabled:

```text
python server.py --api-key YOUR_API_KEY
```

Never publish a real API key in GitHub, screenshots, command history, or logs.

## Logging and Troubleshooting

RetroAI writes error logs to a file named:

```text
retroai.log
```

The log file is created in the same directory as `server.py`.

RetroAI currently records **ERROR-level events and exceptions** rather than normal BBS activity. The logging format is:

```text
timestamp | log level | message
```

### Debug mode and server-side exception reporting

Debug mode is intended for the person running the RetroAI server, not for the Telnet user.

Start RetroAI with:

```text
python server.py --debug
```

When debug mode is enabled, caught exception details are also reported to the **server-side console**. This helps the person running RetroAI diagnose problems while the Telnet client receives a short, user-facing error message.

Debug mode also enables additional diagnostic output such as raw LM Studio JSON and model thinking/reasoning output when available.

Errors are still written to `retroai.log` through the normal logging system. Debug mode therefore provides immediate server-side diagnostic output while the log provides a persistent record for troubleshooting.

Examples of errors recorded by RetroAI include:

- LM Studio connection failures
- HTTP errors returned by the LM Studio API
- LM Studio request timeouts
- Unexpected internal errors
- Unexpected errors while handling a Telnet session

When an error occurs, the Telnet client receives a short user-facing error message and is directed to `retroai.log` for details. The server log can contain the Python exception traceback needed for troubleshooting.

When `--debug` is enabled, RetroAI also reports exceptions directly to the **server-side terminal** running the program. This is intended for development and troubleshooting and allows the operator to see exceptions while the server is running.

For example:

```text
ERROR:
Cannot connect to LM Studio.
Verify the Local Server is running.
See retroai.log for details.
```

Check `retroai.log` when diagnosing connection, API, timeout, or unexpected server errors.

If the RetroAI Telnet port is already in use, RetroAI stops cleanly and reports the conflict instead of displaying a raw Python traceback. The message identifies the port and suggests selecting another port with `--telnet-port`, for example:

```text
ERROR: Unable to start the RetroAI Telnet server.
Port 23 is already in use.
Another RetroAI instance or another application
may already be using this Telnet port.

Choose another port with --telnet-port, for example:
  python server.py --telnet-port 2323

RetroAI stopped.
```

This usually means another RetroAI instance or another application is already listening on that port.

**Security note:** Do not publish `retroai.log` if it contains sensitive information from your environment. Also do not expose API keys in logs, command history, screenshots, or GitHub issues.

## Command-line usage

Show help:

```text
python server.py --help
```

Run normally:

```text
python server.py
```

Enable debug output and server-side exception reporting:

```text
python server.py --debug
```

When `--debug` is enabled, the RetroAI server reports caught exception details to the console of the machine running `server.py`. The Telnet client is not shown the internal exception details.

Debug mode also enables additional diagnostic output, including raw LM Studio JSON and model thinking/reasoning output when available.

Set temperature:

```text
python server.py --temperature 0.7
```

Set a maximum output-token limit:

```text
python server.py --max-tokens 2048
```

When `--max-tokens` is omitted, RetroAI leaves the setting unset so the selected model/backend can determine its default.

Use a different LM Studio host and port:

```text
python server.py --lm-host 192.168.1.50 --lm-port 1234
```

Use a different Telnet port:

```text
python server.py --telnet-port 2323
```

Combine options:

```text
python server.py --lm-host 192.168.1.50 \
    --lm-port 1234 \
    --telnet-port 2323 \
    --api-key YOUR_API_KEY
```

## BBS commands

Once connected through Telnet:

```text
HELP    - Show available commands.
INFO    - Show RetroAI server information and configuration.
MODEL   - Select an AI model.
CHAT    - Enter AI chat mode.
UNLOAD  - Unload the current AI model.
CLEAR   - Clear the screen and conversation history.
TIME    - Show the current server date and time.
QUIT    - Disconnect from RetroAI.
```

### Model selection

The `MODEL` command displays available models in pages.

```text
N          Next page
P          Previous page
Number     Select a model
Q          Quit model selection
```

Selecting another model clears the current conversation history.

### Chat

Enter:

```text
CHAT
```

to enter AI chat mode.

Use:

```text
EXIT
```

to return to the main menu.

## INFO

The `INFO` command displays:

- RetroAI version
- Author
- Python version
- Telnet address used by the current connection
- Temperature
- Maximum-token setting
- Selected model
- LM Studio API endpoint
- API-key configuration status
- Debug status

Example:

```text
RetroAI Information

Version          : 1.0.1
Author           : Aniruddha Ghosh
Python Version   : 3.13.14
Telnet Address   : 192.168.1.13:23
Temperature      : 0.7
Max Tokens       : MODEL DEFAULT
Model Selected   : NONE SELECTED
LM Studio API    : 192.168.1.13:1234
API Key          : NOT CONFIGURED
Debug            : DISABLED
```

When RetroAI is started with:

```text
python server.py --debug
```

the server reports:

```text
Debug Enabled
```

and exceptions encountered by the server are also printed to the server-side terminal when debug handling is active.

The `INFO` command reports:

```text
Debug            : ENABLED
```

## Demo

The demo video shows **RetroAI v1.0.0**, the initial public release.

The current release is **RetroAI v1.0.1**. The demo does not show v1.0.1, because v1.0.1 is a minor patch release focused on fixing the debug-mode issue. The v1.0.0 demo remains representative of the main RetroAI BBS functionality.

The demo covers the default RetroAI configuration, including:

- LM Studio Local Server settings
- Windows 11
- Python
- RetroAI server
- Windows 11 Telnet Client
- Connecting to RetroAI over Telnet
- Model selection and AI chat

**YouTube:** https://www.youtube.com/watch?v=JtjWxA0q-mc

The demonstration uses the default RetroAI settings unless otherwise shown in the video.

## Tested and documented environments

### Windows 11 + Telnet

The application has been tested using Telnet from Windows 11. The screenshots below document the live BBS interface, model selection, and AI chat.

![Windows 11 Telnet welcome screen](docs/screenshots/windows11-telnet-info-model.png)

![Windows 11 Telnet model selection and chat](docs/screenshots/windows11-telnet-model-chat.png)

![Windows 11 Telnet chat answer](docs/screenshots/windows11-telnet-chat-answer.png)

### Windows 95 RTM + Microsoft Telnet Client

RetroAI has also been documented running through the Microsoft Telnet Client included with Windows 95 RTM.

**These screenshots were running in 86Box.**

![Windows 95 RTM RetroAI welcome screen](docs/screenshots/windows95-welcome.png)

![Windows 95 Microsoft Telnet Client](docs/screenshots/windows95-telnet-about.png)

![Windows 95 RetroAI model selection](docs/screenshots/windows95-model-selection.png)

![Windows 95 RetroAI chat start](docs/screenshots/windows95-chat-start.png)

![Windows 95 RetroAI chat answer](docs/screenshots/windows95-chat-answer.png)

### MS-DOS 6.22 + mTCP Telnet

RetroAI has also been documented running through MS-DOS 6.22 using mTCP Telnet.

**These screenshots were running in 86Box.**

![MS-DOS 6.22 + mTCP Telnet connection](docs/screenshots/msdos622-mtcp-connect.png)

![MS-DOS 6.22 RetroAI welcome screen](docs/screenshots/msdos622-welcome.png)

![MS-DOS 6.22 RetroAI model selection](docs/screenshots/msdos622-model-selection.png)

![MS-DOS 6.22 RetroAI model selection page 3](docs/screenshots/msdos622-model-selection-page3.png)

![MS-DOS 6.22 RetroAI chat start](docs/screenshots/msdos622-chat-start.png)

![MS-DOS 6.22 RetroAI chat answer](docs/screenshots/msdos622-chat-answer.png)

## Screenshot version note

The Windows 95 RTM and MS-DOS 6.22 screenshots, along with the documented Windows 11 screenshots above, were captured for the **RetroAI v1.0.0 initial public release**.

They are intentionally retained in the README as historical documentation of v1.0.0. **They should not be interpreted as v1.0.1 screenshots.**

The v1.0.1 update is a small maintenance release focused on fixing the debug-mode issue.

## 86Box note

The Windows 95 and MS-DOS 6.22 screenshots in this README are running in 86Box. They document RetroAI operating through vintage-era Telnet client software in an emulated environment.

The Windows 11 screenshots are from a modern native Windows environment and are not presented as 86Box tests.

## Current API architecture

The current v1.0.1 implementation uses LM Studio's **OpenAI-compatible API**.

A future version is planned to migrate RetroAI from the OpenAI-compatible integration to the **native LM Studio API**.

This migration is planned for a future release and is not part of v1.0.1.

## Possible Future Improvements

Possible future improvements may include:

- Multiple simultaneous users on the local network
- User/session logging and connection logging
- Improved multi-user BBS session management
- Migration from the current OpenAI-compatible API integration to the native LM Studio API
- Additional BBS administration features

These are possible future improvements, not commitments to a particular release schedule.

## Project

GitHub repository:

https://github.com/AGhosh2020/RetroAI

## License

RetroAI is licensed under the GNU General Public License v3.

See [LICENSE](LICENSE) for the full license text.

Copyright (C) 2026 Aniruddha Ghosh.
