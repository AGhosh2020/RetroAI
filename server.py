import asyncio
import argparse
import datetime
import telnetlib3
import requests
import platform
import socket
import textwrap
import json
import logging
from pathlib import Path

LOG_FILE = Path(__file__).parent / "retroai.log"

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.ERROR,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


LINE_WIDTH = 78

TERMINAL_WIDTH = 80

VERSION = "1.0.1"

MODEL=""

MODELS_PER_PAGE = 5

DEBUG = False

CLIENT_CONNECTED = False

AUTHOR = "Aniruddha Ghosh"

TITLE = f"RetroAI BBS v{VERSION}"

DEFAULT_TELNET_PORT = 23
DEFAULT_LM_HOST = "127.0.0.1"
DEFAULT_LM_PORT = 1234

PORT_NO = DEFAULT_TELNET_PORT
LM_HOST = DEFAULT_LM_HOST
LM_PORT = DEFAULT_LM_PORT
LM_API_KEY = ""

TEMPERATURE = 0.7
MAX_TOKENS = None

url = ""
model_list = ""



def configure_lm_server(host, port, api_key=""):
    global LM_HOST, LM_PORT, LM_API_KEY, url, model_list
    LM_HOST = host
    LM_PORT = port
    LM_API_KEY = api_key or ""
    url = f"http://{LM_HOST}:{LM_PORT}/v1/chat/completions"
    model_list = f"http://{LM_HOST}:{LM_PORT}/v1/models"

def lm_headers():
    """Return headers for LM Studio; API authentication is optional."""
    headers = {"Content-Type": "application/json"}
    if LM_API_KEY:
        headers["Authorization"] = f"Bearer {LM_API_KEY}"
    return headers

def get_local_machine_ip():
    """Return the local machine's preferred IPv4 address for LAN display."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


def get_local_telnet_endpoint(writer):
    """Return the local IP:port used by this Telnet connection."""
    sockname = writer.get_extra_info("sockname")

    if isinstance(sockname, tuple) and len(sockname) >= 2:
        return f"{sockname[0]}:{sockname[1]}"

    return f"0.0.0.0:{TELNET_PORT}"

def ascii_only(text):
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "--",
        "\u2026": "...",
        "\u00a0": " ",
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    return text.encode("ascii", "ignore").decode("ascii")

def terminal_supports_cursor_control(writer):
    term = str(writer.get_extra_info("TERM") or "").lower()
    return any(name in term for name in (
        "ansi", "vt100", "vt102", "vt220", "xterm", "screen", "cygwin"
    ))

async def erase_input_character(writer, text_length, prompt_length):
    # The normal case: the cursor is somewhere on the current physical line.
    old_cursor_col = (prompt_length + text_length) % TERMINAL_WIDTH

    if old_cursor_col != 0 or not terminal_supports_cursor_control(writer):
        writer.write("\b \b")
        await writer.drain()
        return

    # The input wrapped exactly at the terminal boundary. The cursor is now
    # at column 0 of the next physical line. Move to the previous line's last
    # character and erase it without disturbing subsequent typed input.
    writer.write("\b")
    writer.write("\x1b[1A")
    writer.write("\x1b[79C")
    writer.write("\x1b[1P")
    await writer.drain()


async def processing_animation(writer):
    dots = 0
    while True:
        dots = (dots % 4) + 1

        writer.write(
            "\rStatus : Processing" + "." * dots + " " * (4 - dots) 
        )
        await writer.drain()
        await asyncio.sleep(0.3)

def ask_llm(prompt, history, model):

    thinking = ""
    answer = ""

    history.append({
        "role": "user",
        "content": prompt
    })

    if len(history) > 20:
        history[:] = [history[0]] + history[-19:]


    payload = {
        "model": model,
        "messages": history,
        "temperature": TEMPERATURE,

    }
    # Leave max_tokens unset by default so the selected model/backend
    # determines the appropriate output-token limit.
    if MAX_TOKENS is not None:
        payload["max_tokens"] = MAX_TOKENS

    try:
        r = requests.post(url, json=payload, headers=lm_headers(), timeout=(5, 120))
        r.raise_for_status()

        data = r.json()

        if DEBUG:
            print(json.dumps(data, indent=2))

        msg = data["choices"][0]["message"]
        usage = data.get("usage", {})

        thinking = msg.get("reasoning_content", "")
        answer = msg.get("content", "")

        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)
        total_tokens = usage.get("total_tokens", 0)

        if thinking:
            thinking = "\r\n".join(
                textwrap.wrap(thinking, width=LINE_WIDTH)
            )

        answer = "\r\n".join(
            textwrap.wrap(answer, width=LINE_WIDTH)
        )

        history.append({
            "role": "assistant",
            "content": answer
        })

        return (
            "",
            thinking,
            answer,
            prompt_tokens,
            completion_tokens,
            total_tokens
        )

    except requests.exceptions.ConnectionError as ce:
        logging.exception("LM Studio connection failed")
        if DEBUG:
            print(ce)
        return (
            "OFFLINE",
            "",
            "ERROR:\r\nCannot connect to LM Studio.\r\nVerify the Local Server is running.\r\nSee retroai.log for details.\r\n",
            0,
            0,
            0
        )
    
    except requests.exceptions.HTTPError as e:
         logging.exception(f"HTTP {e.response.status_code}")
         if DEBUG:
             print(e)
         if e.response.status_code == 400:
            return (
                "INVALID_MODEL",
                "",
                "ERROR:\r\nSelected model cannot answer chat requests.\r\nSelect another model using MODEL from the main menu.\r\nSee retroai.log for details.\r\nReturning to the main menu...\r\n",
                0,
                0,
                0
            )
         else:
            return(
                "HTTP_ERROR",
                "",
                "ERROR:\r\nThe AI server returned an HTTP error.\r\nSee retroai.log for details.\r\n",
                0,
                0,
                0
            )
                 
         
    except requests.exceptions.Timeout as t:
        logging.exception("LM Studio request timed out")
        if DEBUG:
                print(t)
        return (
                "TIMEOUT",
                "",
                "ERROR:\r\nThe AI server did not respond.\r\nPlease try again later.\r\nSee retroai.log for details.\r\n",
                0,
                0,
                0
            )

    except Exception as uie:
        logging.exception("Unexpected internal error")
        if DEBUG:
                print(uie)
        return (
            "ERROR",
            "",
            "ERROR:\r\nUnexpected internal error.\r\nSee retroai.log for details.\r\n",
            0,
            0,
            0
        )

def get_models():
    try:
        r = requests.get(
            model_list,
            headers=lm_headers(), 
            timeout=5
        )
        r.raise_for_status()

        data = r.json()

        models = []

        for m in data["data"]:
            models.append(m["id"])

        return models

    except Exception as e:
        if DEBUG:
            print(e)
        return None
    
def model_page(models, page, current_model):

    total = len(models)
    pages = (total + MODELS_PER_PAGE - 1) // MODELS_PER_PAGE

    if page < 0:
        page = 0

    if page >= pages:
        page = pages - 1

    start = page * MODELS_PER_PAGE
    end = min(start + MODELS_PER_PAGE, total)

    text = ""
    text += "+------------------------------------------------------------------------------+\r\n"
    text += "|                         RetroAI Model Selection                              |\r\n"
    text += "+------------------------------------------------------------------------------+\r\n"
    text += f"| Page {page+1} of {pages}".ljust(79) + "|\r\n"
    text += "|                                                                              |\r\n"

    for i in range(start, end):

        number = i + 1
        name = models[i]

        if name == current_model:
            state = "CURRENT"
        else:
            state = ""

        display_name = name[:55]
        content = f" {number:02d}. {display_name:<55} {state:<9}"
        text += f"|{content:<78}|\r\n"

    while end - start < MODELS_PER_PAGE:
        text += "|                                                                              |\r\n"
        end += 1

    text += "+------------------------------------------------------------------------------+\r\n"
    text += "| N=Next  P=Prev  Number=Select  Q=Quit                                        |\r\n"
    text += "+------------------------------------------------------------------------------+\r\n"
    return text

async def shell(reader, writer):
    
    WELCOME = (
        "+------------------------------------------------------------------------------+\r\n"
        f"|{TITLE:^{LINE_WIDTH}}|\r\n"
        "+------------------------------------------------------------------------------+\r\n"
        "| Node: 1                              BBS: ONLINE                             |\r\n"
        "|                                                                              |\r\n"
        f"|{' Welcome to RetroAI Local BBS!':<78}|\r\n"
        f"|{' Author: ' + AUTHOR:<78}|\r\n"
        "|                                                                              |\r\n"
        "| Commands:                                                                    |\r\n"
        "|   HELP    - Show available commands.                                         |\r\n"
        "|   INFO    - Show RetroAI server information and configuration.               |\r\n"
        "|   MODEL   - Select an AI model.                                              |\r\n"
        "|   CHAT    - Enter AI chat mode.                                              |\r\n"
        "|   UNLOAD  - Unload the current AI model.                                     |\r\n"
        "|   CLEAR   - Clear the screen and conversation history.                       |\r\n"
        "|   TIME    - Show the current server date and time.                           |\r\n"
        "|   QUIT    - Disconnect from RetroAI.                                         |\r\n"
        "|                                                                              |\r\n"
        "| Powered by:                                                                  |\r\n"
        "| LM Studio | OpenAI-Compatible API | Python | telnetlib3                      |\r\n"
        "+------------------------------------------------------------------------------+\r\n"
    )

    chat_mode = False

    MODEL=""

    global CLIENT_CONNECTED

    if CLIENT_CONNECTED:
        writer.write(
            "\r\n"
            "+------------------------------------------------+\r\n"
            "|              RetroAI BBS                       |\r\n"
            "+------------------------------------------------+\r\n"
            "\r\n"
            "System is currently in use.\r\n"
            "\r\n"
            "Only one user may be connected at a time.\r\n"
            "\r\n"
            "Please try again later.\r\n"
            "\r\n"
            "Disconnecting...\r\n"
        )
        await writer.drain()
        writer.close()
        await writer.wait_closed()
        return

    CLIENT_CONNECTED = True

    status = ""
    
    history = [
        {
            "role": "system",
            "content": """You are a modern AI assistant communicating through a text-based RetroAI terminal.
                Answer questions accurately using modern knowledge.
                Rules:
                - Plain ASCII only.
                - Maximum 78 characters per line.
                - No Markdown.
                - No Unicode.
                - No tables.
                - No emojis.
                - Be concise.
                - Default to 5-10 lines.
                - Give a direct answer first.
                - Only provide detailed explanations if the user explicitly asks.
                - Avoid long numbered lists unless requested.
                - Keep paragraphs short.
                - Do not invent menus, prompts, fake downloads, fake commands,
                or role-play a login sequence.
                - Only answer the user's question.
            """
        }
    ]

    writer.write(WELCOME)

    await writer.drain()

    try:
        while True:
                if chat_mode:
                    writer.write("\r\nChat> ")
                else:
                    writer.write("\r\nRetroAI> ")   

                await writer.drain()

                cmd = ""

                while True:
                    ch = await reader.read(1)

                    if not ch:
                        return

                    # Ignore Arrow Keys
                    if ch == "\x1b":
                        escape_type = await reader.read(1)
                        if escape_type == "[":
                            await reader.read(1)
                        continue

                    # Ignore LF
                    if ch == "\n":
                        continue

                    # Enter pressed
                    if ch == "\r":
                        writer.write("\r\n")
                        break

                    if ch in ("\x08", "\x7f"): # Backspace or DEL
                        if cmd:
                            old_length = len(cmd)
                            cmd = cmd[:-1]
                            prompt_length = len("Chat> ") if chat_mode else len("RetroAI> ")
                            await erase_input_character(
                                writer,
                                old_length,
                                prompt_length
                            )
                        continue
                    writer.write(ch)   # Echo typed character
                    await writer.drain()
                    cmd += ch

                cmd = cmd.strip()   

                if not chat_mode:
                    if not cmd:
                        continue
                    
                    if cmd.upper() == "QUIT":
                        writer.write("\r\nGoodbye!\r\n")
                        break
                    
                    elif cmd.upper() == "HELP":
                        writer.write(
                            "\r\n"
                            "RetroAI Commands\r\n"
                            "--------\r\n"
                            "MODEL  - Select an AI model.\r\n"
                            "CHAT   - Enter AI Chat Mode.\r\n"
                            "UNLOAD - Unload the current AI model and clear conversation history.\r\n"
                            "CLEAR  - Clears the terminal screen and conversation history.\r\n"
                            "         The current AI model remains loaded.\r\n"
                            "HELP   - Show this help.\r\n"
                            "INFO   - Show RetroAI server information and configuration.\r\n"
                            "TIME   - Display the current server date and time.\r\n"
                            "QUIT   - Disconnect from RetroAI.\r\n"
                            "\r\n"
                        )
                        await writer.drain()
                        continue

                    elif cmd.upper() == "INFO":
                        lm_status = "CONFIGURED" if LM_API_KEY else "NOT CONFIGURED"
                        model_status = MODEL if MODEL else "NONE SELECTED"
                        python_version = platform.python_version()
                        telnet_endpoint = get_local_telnet_endpoint(writer)
                        lm_endpoint = (
                            f"{get_local_machine_ip()}:{LM_PORT}"
                            if LM_HOST == "127.0.0.1"
                            else f"{LM_HOST}:{LM_PORT}"
                        )
                        info_lines = (
                            "\r\n"
                            "+------------------------------------------------------------------------------+\r\n"
                            "|                         RetroAI Information                                 |\r\n"
                            "+------------------------------------------------------------------------------+\r\n"
                            f"| Version          : {VERSION:<58}|\r\n"
                            f"| Author           : {AUTHOR:<58}|\r\n"
                            f"| Python Version   : {python_version:<58}|\r\n"
                            f"| Telnet Address   : {telnet_endpoint:<58}|\r\n"
                            f"| Temperature      : {str(TEMPERATURE):<58}|\r\n"
                            f"| Max Tokens       : {('MODEL DEFAULT' if MAX_TOKENS is None else str(MAX_TOKENS)):<58}|\r\n"
                            f"| Model Selected   : {model_status:<58}|\r\n"
                            f"| LM Studio API    : {lm_endpoint:<58}|\r\n"
                            f"| API Key          : {lm_status:<58}|\r\n"
                            f"| Debug            : {('ENABLED' if DEBUG else 'DISABLED'):<58}|\r\n"
                            "+------------------------------------------------------------------------------+\r\n"
                        )

                        writer.write(info_lines)
                        await writer.drain()
                        continue


                    elif cmd.upper() == "MODEL":

                        models = get_models()

                        if models is None:

                            writer.write(
                                "\r\nCannot connect to LM Studio.\r\n"
                                "Verify the Local Server is running.\r\n"
                            )

                            await writer.drain()
                            continue

                        page = 0

                        while True:

                            writer.write("\r\n")
                            writer.write(model_page(models, page, MODEL))
                            writer.write("\r\nModel> ")

                            await writer.drain()

                            choice = ""

                            while True:

                                ch = await reader.read(1)

                                if not ch:
                                    return
                                
                                if ch == "\x1b":
                                    escape_type = await reader.read(1)
                                    if escape_type == "[":
                                        await reader.read(1)
                                    continue

                                if ch == "\n":
                                    continue

                                if ch == "\r":
                                    writer.write("\r\n")
                                    await writer.drain()
                                    break
                                
                                if ch in ("\x08", "\x7f"):
                                    if choice:
                                        old_length = len(choice)
                                        choice = choice[:-1]
                                        await erase_input_character(
                                            writer,
                                            old_length,
                                            len("Model> ")
                                        )
                                    continue


                                writer.write(ch) 
                                await writer.drain()

                                choice += ch


                            choice = choice.strip().upper()

                            if choice == "Q":
                                break

                            elif choice == "N":

                                if (page + 1) * MODELS_PER_PAGE < len(models):
                                    page += 1

                            elif choice == "P":

                                if page > 0:
                                    page -= 1

                            elif choice.isdigit():

                                idx = int(choice) - 1
                                if 0 <= idx < len(models):
                                    had_conversation = len(history) > 1

                                    MODEL = models[idx]

                                    history[:] = history[:1]

                                    writer.write(f"\r\nModel Selected : {MODEL}\r\n")

                                    if had_conversation:
                                        writer.write("Conversation cleared.\r\n")

                                    await writer.drain()
                                    break
                            else:
                                writer.write("\r\nInvalid selection.\r\nEnter a model number, N, P, or Q.\r\n")
                                await writer.drain()

                        continue    
                    
                    elif cmd.upper() == "TIME":
                        writer.write("\r\n" + str(datetime.datetime.now()) + "\r\n")
                        await writer.drain()
                        continue

                    elif cmd.upper() == "UNLOAD":
                        if MODEL:
                            had_conversation = len(history) > 1
                            
                            history[:] = history[:1]
                            
                            old_model = MODEL

                            MODEL = ""

                            if had_conversation:
                                writer.write("\r\nConversation cleared.\r\n")
                    
                            writer.write(f"\r\nModel '{old_model}' unselected.\r\n")

                        else:
                            writer.write("\r\nNo AI model is currently selected.\r\n")
                            
                        await writer.drain()
                        continue
                    elif cmd.upper() == "CHAT":
                        if not MODEL:
                            writer.write(
                                "\r\n"
                                "No AI model is currently selected.\r\n"
                                "Type MODEL to select an AI model.\r\n"
                            )
                            await writer.drain()
                            continue

                        writer.write(
                            "\r\n"
                            "Entering AI Chat...\r\n"
                            "Type EXIT to return to the main menu.\r\n"
                        )

                        await writer.drain()

                        chat_mode = True
                        await writer.drain()
                        continue
                    
                    elif cmd.upper() == "CLEAR":
                        had_conversation = len(history) > 1

                        history[:] = history[:1]

                        writer.write("\r\n" * 50)
                        if had_conversation:
                            writer.write("\r\nConversation cleared.\r\n")

                        writer.write(WELCOME)

                        await writer.drain()
                        continue
                    else:
                        writer.write("\r\nInvalid command.\r\nType HELP for a list of available commands.\r\n")
                        await writer.drain()
                        continue
                else:
                    try:
                        if cmd.upper() == "EXIT":
                            chat_mode = False
                            writer.write(
                                "\r\n"
                                "Returning to the main menu...\r\n"
                            )
                            await writer.drain()
                            continue
                        
                        elif not cmd:
                             writer.write("\r\nNothing entered.\r\n")
                             await writer.drain()
                             continue
                        else:
                            await writer.drain()

                            status = ""
                            thinking = ""
                            answer = ""

                            writer.write(f"\r\nModel: {MODEL}\r\n")   


                            task = asyncio.create_task(processing_animation(writer))

    
                            try:
                                status, thinking, answer, prompt_tokens, completion_tokens, total_tokens = await asyncio.to_thread(
                                    ask_llm,
                                    cmd,
                                    history,
                                    MODEL
                                )
                                

                                thinking = ascii_only(thinking)

                                answer = ascii_only(answer)

                            finally:
                                task.cancel()
                                
                            writer.write("\r\n")

                            if status == "INVALID_MODEL":
                                MODEL = ""
                                history[:] = history[:1]
                                status_text = status
                                writer.write(f"\r\n{answer}")
                                writer.write(f"\r\nStatus : {status_text}\r\n")
                                chat_mode=False
                            
                            elif status == "OFFLINE":
                                history[:] = history[:1]
                                status_text = status
                                writer.write(f"\r\n{answer}")
                                writer.write(f"\r\nStatus : {status_text}\r\n")

                            elif status == "TIMEOUT":
                                 status_text = status
                                 writer.write(f"\r\n{answer}")
                                 writer.write(f"\r\nStatus : {status_text}\r\n")

                            elif status == "HTTP_ERROR":
                                status_text = status
                                writer.write(f"\r\n{answer}")
                                writer.write(f"\r\nStatus : {status_text}\r\n")
                            
                            elif status == "ERROR":
                                status_text = status
                                writer.write(f"\r\n{answer}")
                                writer.write(f"\r\nStatus : {status_text}\r\n")
                            else:
                                if DEBUG and thinking.strip():
                                    writer.write("\r\nThinking...\r\n")
                                    await writer.drain()
                                    lines = thinking.splitlines()
                                    thinking = "\r\n".join(lines[:8])
                                    writer.write(thinking)
                                    writer.write("\r\n")
                    
                                writer.write("\r\nAnswer...\r\n")
                                writer.write(answer)
                                writer.write("\r\n")
                                writer.write(
                                    f"\r\nPrompt Tokens     : {prompt_tokens}"
                                    f"\r\nCompletion Tokens : {completion_tokens}"
                                    f"\r\nTotal Tokens      : {total_tokens}\r\n"
                                )

                    except Exception as e:
                        logging.exception("Unexpected error in shell()")
                        if DEBUG:
                            print(e)
                        writer.write(
                                    "\r\n"
                                    "ERROR:\r\n"
                                    "Unexpected internal error.\r\n"
                                    "See retroai.log for details.\r\n"
                        )
                    await writer.drain()   
    finally:
        CLIENT_CONNECTED = False
        MODEL = ""
        history.clear()
        writer.close()
        await writer.wait_closed()



class FixHelpFormatter(argparse.RawDescriptionHelpFormatter):
    def __init__(self, prog):
        super().__init__(
            prog,
            indent_increment=2,
            max_help_position=32,
            width=80
        )


async def main():
    global DEBUG

    parser = argparse.ArgumentParser(
        usage="server.py [OPTIONS]",
        description="RetroAI Local BBS with LM Studio over Telnet.",
        formatter_class=FixHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python server.py\n"
            "  python server.py --debug\n"
            "  python server.py --temperature 0.7 --max-tokens 2048\n"
            "  python server.py --lm-host 192.168.1.50 --lm-port 1234\n"
            "  python server.py --lm-host 192.168.1.50 --api-key YOUR_API_KEY\n"
            "  python server.py --lm-host 192.168.1.50 \\\n"
            "      --lm-port 1234 --telnet-port 2323 \\\n"
            "      --api-key YOUR_API_KEY\n"
        )
    )

  
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Debug output, thinking, and raw JSON."
    )

    parser.add_argument(
        "--temperature",
        type=float,
        default=0.7,
        help="Temperature (default: 0.7)"
    )

    parser.add_argument(
        "--max-tokens",
        type=int,
        default=None,
        help="Max tokens; omitted = model default."
    )

    parser.add_argument(
        "--lm-host",
        default=DEFAULT_LM_HOST,
        help="LM Studio host (default: 127.0.0.1)"
    )

    parser.add_argument(
        "--lm-port",
        type=int,
        default=DEFAULT_LM_PORT,
        help="LM Studio port (default: 1234)"
    )

    parser.add_argument(
        "--api-key",
        default="",
        help="Optional LM Studio API key."
    )

    parser.add_argument(
        "--telnet-port",
        type=int,
        default=DEFAULT_TELNET_PORT,
        help="Telnet port (default: 23)"
    )

    args = parser.parse_args()

    DEBUG = args.debug

    if not (1 <= args.lm_port <= 65535):
        parser.error("--lm-port must be between 1 and 65535")

    if not (1 <= args.telnet_port <= 65535):
        parser.error("--telnet-port must be between 1 and 65535")
    
    if args.temperature < 0 or args.temperature > 2:
        parser.error("--temperature must be between 0 and 2")

    if args.max_tokens is not None and args.max_tokens <= 0:
        parser.error("--max-tokens must be greater than 0")


    global TELNET_PORT, TEMPERATURE, MAX_TOKENS
    TELNET_PORT = args.telnet_port
    TEMPERATURE = args.temperature
    MAX_TOKENS = args.max_tokens

    configure_lm_server(args.lm_host, args.lm_port, args.api_key)


    try:
        server = await telnetlib3.create_server(
            host="0.0.0.0",
            port=TELNET_PORT,
            shell=shell,
            timeout=False
        )
    except OSError as e:
        if e.errno == 10048:
            print()
            print("ERROR: Unable to start the RetroAI Telnet server.")
            print(f"Port {TELNET_PORT} is already in use.")
            print("Another RetroAI instance or another application")
            print("may already be using this Telnet port.")
            print()
            print(f"Choose another port with --telnet-port, for example:")
            print(f"  python server.py --telnet-port 2323")
            print()
            print("RetroAI stopped.")
            return
        raise
    
    print(f"\nRetroAI v{VERSION}")
    print(f"Author: {AUTHOR}")
    print("Licensed under the GNU General Public License v3")
    print(f"\nRetroAI Telnet server listening on 0.0.0.0:{TELNET_PORT}")

    if LM_HOST == "127.0.0.1":
        display_lm_host = get_local_machine_ip()
    else:
        display_lm_host = LM_HOST

    print(f"LM Studio API server: {display_lm_host}:{LM_PORT}")
    print(f"\nLM Studio API key: {'configured' if LM_API_KEY else 'not configured (optional)'}")
    print(f"\nTemperature: {TEMPERATURE}")
    print(f"\nMax tokens: {'model/backend default' if MAX_TOKENS is None else MAX_TOKENS}")
    print(
        "\nNetwork note: "
        "\nIf LM Studio is on another computer, make sure its Local Server accepts LAN connections"
        "\nand the firewall allows the LM Studio API port. "
        "\nAlso make sure the firewall allows the RetroAI Telnet port.\n"
        "\nIf LM Studio requires an API key, provide the matching key with --api-key."
    )
    print(f"\nRetroAI running on Telnet port {TELNET_PORT}")
    print("\nAPI key authentication is optional.")
    print("\nNever expose the API key in shared command histories or logs.")
    if DEBUG:
        print("\nDebug Enabled")

    await server.wait_closed()



if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nRetroAI stopped.")

