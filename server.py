import asyncio
import argparse
import datetime
import telnetlib3
import requests
import platform
import socket
import json
import errno
import logging
from pathlib import Path

LOG_FILE = Path(__file__).parent / "retroai.log"

file_handler = logging.FileHandler(
    LOG_FILE,
    mode="a",
    delay=True
)

file_handler.setLevel(logging.ERROR)
file_handler.setFormatter(
    logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )
)

logger = logging.getLogger()
logger.setLevel(logging.ERROR)
logger.addHandler(file_handler)

LINE_WIDTH = 78

TERMINAL_WIDTH = 78

CONFIG_WIDTH = 78

VERSION = "2.0.1"

MODELS_PER_PAGE = 5

PAGER_LINES = 10

DEBUG = False

AUTHOR = "Aniruddha Ghosh"

CURRENT_YEAR = datetime.date.today().year

if CURRENT_YEAR>2026:
    COPYRIGHT_YEAR_AUTHOR=f"Copyright (c) 2026-{CURRENT_YEAR} {AUTHOR}"
else:
    COPYRIGHT_YEAR_AUTHOR=f"Copyright (c) 2026 {AUTHOR}"

GITHUB_AUTHOR_PROFILE = "https://github.com/AGhosh2020"

GITHUB_PROJECT = "https://github.com/AGhosh2020/RetroAI"

TITLE = f"RetroAI BBS v{VERSION}"

DEFAULT_TELNET_PORT = 23
DEFAULT_LM_HOST = "127.0.0.1"
DEFAULT_LM_PORT = 1234

LM_HOST = DEFAULT_LM_HOST
LM_PORT = DEFAULT_LM_PORT
LM_API_KEY = ""

API_MODE_LIST = ["lmstudio_api", "openai_compatible_api"]

API_MODE = API_MODE_LIST[0]

CONNECTED_NODES = {}
NEXT_NODE_ID = 1

MAX_USERS = 10
ALLOW_UNLIMITED_USERS = False

url = ""
model_list = ""
model_load = ""
model_unload = ""


def configure_lm_server(host, port, api_key=""):
    global LM_HOST, LM_PORT, LM_API_KEY, url, model_list, model_load, model_unload
    LM_HOST = host
    LM_PORT = port
    LM_API_KEY = api_key or ""

    if API_MODE==API_MODE_LIST[0]:
        url = f"http://{LM_HOST}:{LM_PORT}/api/v1/chat"
        model_list = f"http://{LM_HOST}:{LM_PORT}/api/v1/models"

    elif API_MODE==API_MODE_LIST[1]:
        url = f"http://{LM_HOST}:{LM_PORT}/v1/responses"
        model_list = f"http://{LM_HOST}:{LM_PORT}/v1/models"

    model_load = f"http://{LM_HOST}:{LM_PORT}/api/v1/models/load"
    model_unload = f"http://{LM_HOST}:{LM_PORT}/api/v1/models/unload"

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

async def read_char(reader):
    """Read one character, skipping the NUL that follows CR in Telnet."""
    while True:
        ch = await reader.read(1)
        if ch != "\x00":
            return ch

async def erase_input_character(writer, old_text_length, new_cmd, prompt_string):
    old_cursor_col = (len(prompt_string) + old_text_length) % TERMINAL_WIDTH
    # If mid-line, use a standard destructive backspace
    if old_cursor_col != 0 or not terminal_supports_cursor_control(writer):
        writer.write("\b \b")
        await writer.drain()
        return

    # Boundary wrap backwards!
    # Bypass Windows Telnet's broken coordinate tracking by explicitly redrawing.
    full_string = prompt_string + new_cmd
    
    # We always redraw exactly the characters that belong on the upper line.
    chars_to_redraw = TERMINAL_WIDTH - 1
    line_to_redraw = full_string[-chars_to_redraw:] if len(full_string) >= chars_to_redraw else full_string

    # \r       -> Force client column tracker to 0
    # \x1b[2K  -> Erase current line
    # \x1b[1A  -> Move up 1 line
    # \r       -> Force client column tracker to 0 on the upper line
    writer.write("\r\x1b[2K\x1b[1A\r")
    
    # Redraw the line to push the cursor into position safely
    writer.write(line_to_redraw)
    
    # \x1b[K   -> Erase from cursor to the end of the line (clears the deleted char)
    writer.write("\x1b[K")
    await writer.drain()

async def legacy_erase_input_character(writer, text_length, prompt_length):
    old_cursor_col = (prompt_length + text_length) % TERMINAL_WIDTH

    # Normal backspace within the current physical line.
    if old_cursor_col != 0:
        writer.write("\b \b")
        await writer.drain()
        return

    # Cursor is at column 0 because the input wrapped.
    # Move to the previous physical line and delete its final character.
    writer.write("\x1b[1A")
    writer.write(f"\x1b[{TERMINAL_WIDTH - 1}C")
    writer.write("\x1b[P")
    await writer.drain()

async def model_processing_animation(writer, processing, model):
    dots = 0
    while True:
        dots = (dots % 4) + 1

        if processing=="LOADING_MODEL":
            writer.write(
                f"\rLoading Model '{model}'" + "." * dots + " " * (4 - dots) 
            )
        elif processing=="UNLOADING_MODEL":
            writer.write(
                 f"\rUnloading Model '{model}'" + "." * dots + " " * (4 - dots) 
            )

        await writer.drain()
        await asyncio.sleep(0.3)

def ask_llm(user_message, system_prompt, previous_response_id, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning, stream_queue, loop, client_ip):

    stream_completed = False

    thinking = ""
    answer = ""

    input_tokens = 0
    total_output_tokens = 0

    if API_MODE==API_MODE_LIST[0]:
        tokens_per_second = 0
        time_to_first_token_seconds = 0
        

    elif API_MODE==API_MODE_LIST[1]:
        reasoning_tokens = 0

    # Preserve the latest LM Studio API metadata received from the stream.
    last_result_data = {}
    last_stats = {}
    
    # Preserve the latest OpenAI-compatible API response metadata received from the stream.
    last_response_data = {}

    payload = {
        "model": model_instance_id,
        "input": user_message,           
        "stream": True
    }

    if DEBUG:
        print("ASK_LLM FINAL PREVIOUS RESPONSE:", repr(previous_response_id))

    if temperature is not None:
         payload["temperature"] = temperature

    if API_MODE==API_MODE_LIST[0]:
        payload["system_prompt"] = system_prompt

    elif API_MODE==API_MODE_LIST[1]:
        payload["instructions"] = system_prompt

    # Leave max_output_tokens unset by default so the selected model/backend
    # determines the appropriate output-token limit.
    if max_output_tokens is not None:
        payload["max_output_tokens"] = max_output_tokens

    if API_MODE==API_MODE_LIST[0]:
        if top_p is not None:
            payload["top_p"] = top_p

        if top_k is not None:
            payload["top_k"] = top_k

        if min_p is not None:
            payload["min_p"] = min_p

        if repeat_penalty is not None:
            payload["repeat_penalty"] = repeat_penalty
        


    if previous_response_id:
       payload["previous_response_id"] = previous_response_id


    if DEBUG:
            print("REQUEST PAYLOAD:")
            print(json.dumps(payload, indent=2))
    try:
        
        r = requests.post(url, json=payload, headers=lm_headers(), timeout=(5, 120), stream=True)
        r.raise_for_status()

        
        for line in r.iter_lines(decode_unicode=True):
            if DEBUG:
                    print("RAW STREAM LINE:", repr(line))

            if not line:
                continue

            if not line.startswith("data: "):
                continue

            event_data = line[6:]
            

            try:
                event = json.loads(event_data)
                
            except json.JSONDecodeError as jsonerror:
                if DEBUG:
                    print("JSON Error: ", jsonerror)
                continue

            if DEBUG:
                print("STREAM EVENT:", json.dumps(event, indent=2))

            event_type = event.get("type")


            if API_MODE==API_MODE_LIST[0]:

                result = event.get("result")

                if isinstance(result, dict):
                       last_result_data = result
                
                       stats = result.get("stats")
                
                       if isinstance(stats, dict):
                           last_stats = stats

                if event_type == "reasoning.delta":
                    
                    chunk = event.get("content", "")
                    thinking += chunk
            
                    if show_reasoning:
                        queue_stream_chunk(
                            stream_queue,
                            loop,
                            "thinking",
                            chunk
                        )

                elif event_type == "message.delta":

                    chunk = event.get("content", "")
                    answer += chunk

                    if chunk:
                        queue_stream_chunk(
                            stream_queue,
                            loop,
                            "answer",
                            chunk
                        )
                        

                elif event_type == "error":
                    error_info = event.get("error", {})
                    logging.error(
                        "LM Studio streaming error (ip=%s): %s",
                        client_ip,
                        error_info
                    )

                    if DEBUG:
                        print("LM STUDIO STREAM ERROR:")
                        print(json.dumps(error_info, indent=2))

                    return (
                        "ERROR",
                        "",
                        "ERROR:\r\n" +
                        error_info.get(
                            "message",
                            "LM Studio streaming error"
                        ) +
                        "\r\nSee retroai.log for the full error details.\r\n",
                        0,
                        0,
                        0,
                        0,
                        None,


                    )
                    
                elif event_type == "chat.end":
                    stream_completed = True
                    
                    data = event.get("result", {})

                    
                    if DEBUG:
                        print("RESPONSE:")
                        print(json.dumps(data, indent=2))

                    
                    previous_response_id = data.get("response_id")
                
                    stats = data.get("stats", {})

                    tokens_per_second = stats.get("tokens_per_second", 0)
                    input_tokens = stats.get("input_tokens", 0)
                    total_output_tokens = stats.get("total_output_tokens", 0)
                    time_to_first_token_seconds = stats.get("time_to_first_token_seconds", 0)

            
            elif API_MODE==API_MODE_LIST[1]:
                response = event.get("response")

                if isinstance(response, dict):
                    last_response_data = response
            
                if event_type == "response.reasoning_text.delta":
                    chunk = event.get("delta", "")
                    thinking += chunk
                
                    if show_reasoning and chunk:
                        queue_stream_chunk(
                            stream_queue,
                            loop,
                            "thinking",
                            chunk
                        )
                        
         

                elif event_type == "response.output_text.delta":
                    chunk = event.get("delta", "")
                    answer += chunk
            
                    if chunk:
                        queue_stream_chunk(
                            stream_queue,
                            loop,
                            "answer",
                            chunk
                        )
                        

                elif event_type == "error":
                    error_info = event.get("error", {})

                    logging.error(
                        "LM Studio streaming error (ip=%s): %s",
                        client_ip,
                        error_info
                    )

                    if DEBUG:
                        print("LM STUDIO STREAM ERROR:")
                        print(json.dumps(error_info, indent=2))

                   
                    return (
                        "ERROR", 
                        "", 
                        "ERROR:\r\n" +
                        error_info.get(
                            "message",
                            "LM Studio streaming error"
                        ) +
                        "\r\nSee retroai.log for the full error details.\r\n",
                        0, 
                        0,
                        0,
                        None                       
            
                    )
                    
                elif event_type == "response.completed":
                    stream_completed = True
                    
                    data = event.get("response", {})
            
                    
                    if DEBUG:
                        print("RESPONSE:")
                        print(json.dumps(data, indent=2))
            
                    
                    previous_response_id = data.get("id")
                
                    usage = data.get("usage", {})

              
                    input_tokens = usage.get("input_tokens", 0)
                    total_output_tokens = usage.get("output_tokens", 0)
                    reasoning_tokens = (
                        usage.get("output_tokens_details", {})
                             .get("reasoning_tokens", 0)
                    )
            
            
        if not stream_completed:
            if API_MODE==API_MODE_LIST[0]:

                if DEBUG:
                    print("STREAM ENDED WITHOUT chat.end")
                    print(f"HTTP STATUS: {r.status_code}")
                                                    
                if thinking.strip() or answer.strip():

                    # Use metadata saved from an earlier stream event.
                    data = last_result_data
                    stats = last_stats
                
                    previous_response_id = data.get(
                        "response_id",
                        previous_response_id
                    )
                    
                    

                    tokens_per_second = stats.get("tokens_per_second", tokens_per_second)
                    input_tokens = stats.get("input_tokens", input_tokens)
                    total_output_tokens = stats.get("total_output_tokens", total_output_tokens)
                    time_to_first_token_seconds = stats.get("time_to_first_token_seconds", time_to_first_token_seconds)

                    return (
                        "", 
                        thinking,
                        answer, 
                        tokens_per_second, 
                        total_output_tokens, 
                        input_tokens, 
                        time_to_first_token_seconds, 
                        previous_response_id 
                    )
                
                else:
                    logging.error(
                        "LM Studio stream ended unexpectedly without chat.end "
                        "(ip=%s, model=%s, http_status=%s, response_id=%s)",
                        client_ip,
                        model_instance_id,
                        r.status_code,
                        previous_response_id
                    )

                    
                    return (
                        "ERROR",
                        "",
                        "ERROR:\r\nLM Studio stream ended unexpectedly.\r\nSee retroai.log for the full error details.\r\n",
                        tokens_per_second,
                        total_output_tokens,
                        input_tokens,
                        time_to_first_token_seconds,
                        None,
                    )
        
            elif API_MODE==API_MODE_LIST[1]:

                if DEBUG:
                    print("STREAM ENDED WITHOUT response.completed")
                    print(f"HTTP STATUS: {r.status_code}")
                    print(f"RESPONSE ID: {previous_response_id}")
                
                if thinking.strip() or answer.strip():

                    # Use the latest response metadata received before
                    # the stream ended unexpectedly.
                    data = last_response_data
                    
                    previous_response_id = data.get(
                          "id",
                          previous_response_id
                    )

                    usage = data.get("usage", {})

                    input_tokens = usage.get(
                        "input_tokens",
                        input_tokens
                    )
                    
                    total_output_tokens = usage.get(
                        "output_tokens",
                        total_output_tokens
                    )
                    
                    reasoning_tokens = (
                        usage.get("output_tokens_details", {})
                             .get("reasoning_tokens", reasoning_tokens)
                    )
                    
                    return (
                        "",
                        thinking,
                        answer,
                        total_output_tokens,
                        input_tokens,
                        reasoning_tokens,
                        previous_response_id
                    )
                
                else:

                    logging.error(
                        "LM Studio stream ended unexpectedly without response.completed "
                        "(ip=%s, model=%s, http_status=%s, response_id=%s)",
                        client_ip,
                        model_instance_id,
                        r.status_code,
                        previous_response_id
                    )

                  
                    return (
                            "ERROR",
                            "",
                            "ERROR:\r\nLM Studio stream ended unexpectedly before "
                            "producing a response.\r\n"
                            "See retroai.log for the full error details.\r\n",
                            total_output_tokens,
                            input_tokens,
                            reasoning_tokens,
                            previous_response_id
                        )

        if API_MODE==API_MODE_LIST[0]:
            return (
                "", 
                thinking,
                answer, 
                tokens_per_second, 
                total_output_tokens, 
                input_tokens, 
                time_to_first_token_seconds, 
                previous_response_id 
            )
        
        elif API_MODE==API_MODE_LIST[1]:
            return (
                "",
                thinking,
                answer,
                total_output_tokens,
                input_tokens,
                reasoning_tokens,
                previous_response_id
            )

    except requests.exceptions.ConnectionError as ce:
        logging.exception(
            "LM Studio connection failed "
            "(ip=%s, model=%s, status_code=%s, response_id=%s)",
            client_ip,
            model_instance_id,
            ce,
            previous_response_id
        )
        if DEBUG:
              print(ce)

        if API_MODE==API_MODE_LIST[0]:
            return (
                "OFFLINE",
                "",
                "ERROR:\r\nCannot connect to LM Studio.\r\nVerify the Local Server is running.\r\nSee retroai.log for the full error details.\r\n",
                0,
                0,
                0,
                0,
                None
            )
        
        elif API_MODE==API_MODE_LIST[1]:
            return (
                "OFFLINE",
                "",
                "ERROR:\r\nCannot connect to LM Studio.\r\nVerify the Local Server is running.\r\nSee retroai.log for the full error details.\r\n",
                0,
                0,
                0,
                None
            )

    
    except requests.exceptions.HTTPError as hte:
        logging.exception(
            "LM Studio HTTP Error"
            "(ip=%s, model=%s, status_code=%s, response_id=%s)",
            client_ip,
            model_instance_id,
            hte.response.status_code,
            previous_response_id

        )
             
        if DEBUG:
               print(hte)

        if API_MODE==API_MODE_LIST[0]:
      
            if hte.response.status_code == 400:
                return (
                    "MODEL_INCOMPATIBLE",
                    "",
                    "ERROR:\r\nThe selected model is incompatible with the current chat request.\r\nThe model has been unloaded.\r\nSelect another model using MODEL from the main menu.\r\nSee retroai.log for the full error details.\r\n",
                    0,
                    0,
                    0,
                    0,
                    None
                )
            elif hte.response.status_code == 401:
                return (
                    "AUTH_ERROR",
                    "",
                    "ERROR:\r\nAPI authentication failed.\r\nLM Studio requires an API key.\r\nRestart RetroAI with --api-key YOUR_API_KEY.\r\nSee retroai.log for the full error details.\r\n",
                    0,
                    0,
                    0,
                    0,
                    None
                )
            else:
                
                return(
                    "HTTP_ERROR",
                    "",
                    "ERROR:\r\nThe AI server returned an HTTP error.\r\nSee retroai.log for the full error details.\r\n",
                    0,
                    0,
                    0,
                    0,
                    None
                )
            
        elif API_MODE==API_MODE_LIST[1]:
            if hte.response.status_code == 400:
                return (
                    "MODEL_INCOMPATIBLE",
                    "",
                    "ERROR:\r\nThe selected model is incompatible with the current chat request.\r\nThe model has been unloaded.\r\nSelect another model using MODEL from the main menu.\r\nSee retroai.log for the full error details.\r\n",
                    0,
                    0,
                    0,
                    None
                )
            elif hte.response.status_code == 401:
                return (
                    "AUTH_ERROR",
                    "",
                    "ERROR:\r\nAPI authentication failed.\r\nLM Studio requires an API key.\r\nRestart RetroAI with --api-key YOUR_API_KEY.\r\nSee retroai.log for the full error details.\r\n",
                    0,
                    0,
                    0,
                    None
                )
            else:
                return(
                    "HTTP_ERROR",
                    "",
                    "ERROR:\r\nThe AI server returned an HTTP error.\r\nSee retroai.log for the full error details.\r\n",
                    0,
                    0,
                    0,
                    None
                )
            
    except requests.exceptions.Timeout as t:
        logging.exception(
            "LM Studio Timeout "
            "(ip=%s, model=%s, status_code, response_id=%s)",
            client_ip,
            model_instance_id,
            t,
            previous_response_id
        )

        if DEBUG:
                print(t)

        if API_MODE==API_MODE_LIST[0]:
            return (
                "TIMEOUT",
                "",
                "ERROR:\r\nThe AI server did not respond.\r\nPlease try again later.\r\nSee retroai.log for the full error details.\r\n",
                0,
                0,
                0,
                0,
                None
            )
        elif API_MODE==API_MODE_LIST[1]:
            return (
                "TIMEOUT",
                "",
                "ERROR:\r\nThe AI server did not respond.\r\nPlease try again later.\r\nSee retroai.log for the full error details.\r\n",
                0,
                0,
                0,
                None
            )

    except Exception as uie:
        logging.exception(
            "LM Studio Unexcepted internal error "
            "(ip=%s, model=%s, status=%s, response_id=%s)",
            client_ip,
            model_instance_id,
            uie,
            previous_response_id
        )
        if DEBUG:
            print(uie)

        if API_MODE==API_MODE_LIST[0]:
            return (
                "ERROR",
                "",
                "ERROR:\r\nUnexpected internal error.\r\nSee retroai.log for the full error details.\r\n",
                0,
                0,
                0,
                0,
                None
            )
        elif API_MODE==API_MODE_LIST[1]:
            return (
                "ERROR",
                "",
                "ERROR:\r\nUnexpected internal error.\r\nSee retroai.log for the full error details.\r\n",
                0,
                0,
                0,
                None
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

        if API_MODE==API_MODE_LIST[0]:
            for m in data["models"]:
                if m["type"] == "llm":
                    models.append(m["key"])
                
        elif API_MODE==API_MODE_LIST[1]:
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
    text += "|                            RetroAI Load Model                                |\r\n"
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

def load_model(model):
    try:
        payload = {
            "model":model
        }
        if DEBUG:
            print("DEBUG model:", repr(model))
            print("DEBUG URL:", model_load)
         
        r = requests.post(
            model_load,
            headers=lm_headers(),
            json=payload,
            timeout = 300
        )

        if DEBUG:
            print("DEBUG headers:", lm_headers())
            print("DEBUG JSON:", {"model": model})
            
        r.raise_for_status()

        data = r.json()

        return data
    except Exception as e:
        if DEBUG:
            print("DEBUG load_model exception:", repr(e))
        return None

def unload_model(instance_id):
    try:
        r = requests.post(
            model_unload,
            headers=lm_headers(),
            json={
                "instance_id": instance_id
            },
            timeout=300
        )

        r.raise_for_status()
        return r.json()

    except Exception as e:
        if DEBUG:
            print(e)
        return None


def telnet_ascii(text):
    text = ascii_only(text)
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")
    text = text.replace("\n", "\r\n")
    return text

def stream_write(text, state, width=LINE_WIDTH, final=False):
    """
    Stream text progressively while wrapping at word boundaries.

    state keeps:
        line_len    - current terminal column
        pending_word - incomplete word from the current chunk
        pending_space - whether a space is waiting before the next word
    """
    text = ascii_only(text)
    output = []

    for char in text:
        if char == "\r":
            continue

        if char == "\n":
            if state["pending_word"]:
                word = state["pending_word"]
                state["pending_word"] = ""

                if state["pending_space"] and state["line_len"] > 0:
                    if state["line_len"] + 1 + len(word) <= width:
                        output.append(" ")
                        state["line_len"] += 1
                    else:
                        output.append("\r\n")
                        state["line_len"] = 0

                output.append(word)
                state["line_len"] += len(word)
                state["pending_space"] = False

            output.append("\r\n")
            state["line_len"] = 0
            state["pending_space"] = False
            continue

        if char.isspace():
            if state["pending_word"]:
                word = state["pending_word"]
                state["pending_word"] = ""

                if state["pending_space"] and state["line_len"] > 0:
                    if state["line_len"] + 1 + len(word) <= width:
                        output.append(" ")
                        state["line_len"] += 1
                    else:
                        output.append("\r\n")
                        state["line_len"] = 0

                output.append(word)
                state["line_len"] += len(word)
                state["pending_space"] = False

            state["pending_space"] = True
            continue

        state["pending_word"] += char

    # At the end of the complete response, output the final partial word.
    if final and state["pending_word"]:
        word = state["pending_word"]
        state["pending_word"] = ""

        if state["pending_space"] and state["line_len"] > 0:
            if state["line_len"] + 1 + len(word) <= width:
                output.append(" ")
                state["line_len"] += 1
            else:
                output.append("\r\n")
                state["line_len"] = 0

        output.append(word)
        state["line_len"] += len(word)
        state["pending_space"] = False

    return "".join(output)

def queue_stream_chunk(stream_queue, loop, chunk_type, chunk):
    future = asyncio.run_coroutine_threadsafe(
        stream_queue.put((chunk_type, chunk)),
        loop
    )
    future.result()

def display_response_stats(writer, tokens_per_second,total_output_tokens, input_tokens, time_to_first_token_seconds): #LM Studio API Stats aka Usage

    writer.write(
            f"\r\nTokens Per Second           : {tokens_per_second:.2f}"
            f"\r\nTotal Output Tokens         : {total_output_tokens}"
            f"\r\nInput Tokens                : {input_tokens}"
            f"\r\nTime to First Token Seconds : {time_to_first_token_seconds:.2f}\r\n"
        )

def display_response_usage(writer, total_output_tokens, input_tokens, reasoning_tokens): #OpenAI Compatible API Stats aka Usage

    writer.write(
            f"\r\nTotal Output Tokens : {total_output_tokens}"
            f"\r\nInput Tokens        : {input_tokens}"
            f"\r\nReasoning Tokens    : {reasoning_tokens}\r\n"
        )


def config_row(label, value):
    content = f"{label:<23}: {value}"
    return f"| {content:<{CONFIG_WIDTH - 2}}|\r\n"

def info_row(label, value):
    content = f"{label:<18}: {value}"
    return f"| {content:<77}|\r\n"

async def config_menu(reader, writer, model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning, legacy_terminal):
    while True:
        config_menu = (
            "\r\n"
            f"+{'-' * CONFIG_WIDTH}+\r\n"
            f"|{'RetroAI Configuration':^{CONFIG_WIDTH}}|\r\n"
            f"+{'-' * CONFIG_WIDTH}+\r\n"
            + config_row("Model", model if model else "NOT LOADED")
            + config_row("1. Temperature", temperature if temperature is not None else "MODEL DEFAULT")
            + config_row("2. Max Output Tokens", max_output_tokens if max_output_tokens is not None else "MODEL DEFAULT")
            + config_row("3. Top-P", "N/A" if not model
                            else top_p if top_p is not None
                            else "MODEL DEFAULT"
                         )
            + config_row(
                "4. Top-K",
                "N/A"
                if API_MODE == API_MODE_LIST[1]
                else (
                    "N/A" if not model
                    else top_k if top_k is not None
                    else "MODEL DEFAULT"
                )
             )
            + config_row(
               "5. Min-P",
               "N/A"
               if API_MODE == API_MODE_LIST[1]
               else (
                   "N/A" if not model
                   else min_p if min_p is not None
                   else "MODEL DEFAULT"
               )
            )
           + config_row(
               "6. Repeat Penalty",
               "N/A"
               if API_MODE == API_MODE_LIST[1]
               else (
                   "N/A" if not model
                   else repeat_penalty if repeat_penalty is not None
                   else "MODEL DEFAULT"
               )
            )
            + config_row("7. Show Reasoning",
                         "ENABLED" if show_reasoning else "DISABLED")
            + f"+{'-' * CONFIG_WIDTH}+\r\n"
            + f"| {'Number=Select':<16}{'Q=Quit':<{CONFIG_WIDTH - 17}}|\r\n"
            + f"+{'-' * CONFIG_WIDTH}+\r\n"
        )
        writer.write(config_menu)
        writer.write("\r\nConfig> ")



        await writer.drain()

        choice = ""

        while True:
            ch = await read_char(reader)
            if not ch:
                return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning
            
            # Safely swallow complex ANSI 
            if ch == "\x1b":
                next_char = await read_char(reader)
      
                if next_char == "[":
                    while True:
                        seq_char = await read_char(reader)
                        if seq_char.isalpha() or seq_char == "~":
                            break
                continue

           
            if legacy_terminal:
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
                        prompt_length = len("Config> ")
                        await legacy_erase_input_character(
                            writer,
                            old_length,
                            prompt_length
                        )
                    continue

            else:
                # Universal Enter-Key Handling
                if ch in ("\r", "\n"):
                    if ch == "\n" and not choice:
                        continue 
                    writer.write("\r\n")
                    break

                if ch in ("\x08", "\x7f"):
                    if choice:
                        old_length = len(choice)
                        choice = choice[:-1]
                        await erase_input_character(writer, old_length, choice, "Config> ")
                    continue


            if ((len("Config> ") + len(choice)) % TERMINAL_WIDTH == 0 and len(choice) > 0):
                writer.write("\r\n")

            writer.write(ch)   # Echo typed character
            await writer.drain()
            choice += ch
                
        choice = choice.strip().upper()

        if DEBUG:
            print(f"DEBUG CONFIG CHOICE: {choice}")

        if choice.upper() == "Q":
            break

        elif choice == "1":
            if not model_instance_id:
                writer.write("\r\nNo model is loaded.\r\nLoad a model before configuring Temperature.\r\n")
                await writer.drain()
                continue
            
            temp_no = ""
            writer.write(
                         "\r\n"
                         "Enter R for RetroAI Default Temperature (0.7).\r\n"
                         "Enter M for Model Default.\r\n"
                         f"Current Temperature: "
                         f"{'Model Default' if temperature is None else temperature}\r\n"
            )
            writer.write("\r\nEnter temperature (0.0-2.0) : ")
            await writer.drain()

            while True:
                user_input_temp_value = await read_char(reader)

                if not user_input_temp_value:
                    return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning
                
                if user_input_temp_value == "\x1b":
                    next_char = await read_char(reader)
                    if next_char == "[":
                        while True:
                            seq_char = await read_char(reader)
                            if seq_char.isalpha() or seq_char == "~":
                                break
                    continue

                
                if legacy_terminal:
                    if user_input_temp_value == "\n":
                            continue
                    
                    if user_input_temp_value == "\r":
                        writer.write("\r\n")
                        await writer.drain()
                        break

                    if user_input_temp_value in ("\x08", "\x7f"):
                        if temp_no:
                            old_length = len(temp_no)
                            temp_no = temp_no[:-1]
                            prompt_length = len("Enter temperature (0.0-2.0) : ")
                            await legacy_erase_input_character(
                                writer,
                                old_length,
                                prompt_length
                            )
                        continue

                else:
                    # Universal Enter-Key Handling
                    if user_input_temp_value in ("\r", "\n"):
                        if user_input_temp_value  == "\n" and not temp_no:
                            continue 
                        writer.write("\r\n")
                        break
    
                    if user_input_temp_value in ("\x08", "\x7f"):
                        if temp_no:
                            old_length = len(temp_no)
                            temp_no = temp_no[:-1]
                            await erase_input_character(writer, old_length, temp_no, "Enter temperature (0.0-2.0) : ")
                        continue

                if ((len("Enter temperature (0.0-2.0) : ") + len(temp_no)) % TERMINAL_WIDTH == 0 and len(temp_no) > 0):
                    writer.write("\r\n")
    
                writer.write(user_input_temp_value)   # Echo typed character
                await writer.drain()
                temp_no += user_input_temp_value

            temp_no  = temp_no.strip().upper()
            if temp_no == "R":
                temperature = 0.7
                writer.write(
                    "\r\n"  
                    "Temperature set to RetroAI default value (0.7)."
                )
            elif temp_no == "M":
                temperature = None
                writer.write(
                    "\r\n"  
                    "Temperature set to Model Default."
                )
            else:
                try:   
                    new_temperature = float(temp_no)
                    if 0 <= new_temperature <= 2:

                        test_temperature_config_payload = {
                                "model": model_instance_id,
                                "input": "Hi",
                                "temperature": new_temperature,
                                "max_output_tokens": 1,
                                "store":False
                        }

                        r = requests.post(url, json=test_temperature_config_payload, headers=lm_headers(), timeout=30)
                        r.raise_for_status()

                        if DEBUG:
                            print("TESTING TEMPERATURE : ")
                            print(json.dumps(r.json(), indent=2))
                        
                        temperature = new_temperature 
                        writer.write(f"\r\nTemperature set to {new_temperature}.\r\n")
                        if DEBUG:
                            print(f"DEBUG NEW TEMPERATURE: {temperature!r}")
                    else:
                        writer.write(
                            "\r\nInvalid temperature.\r\n"
                            "Temperature must be between 0 and 2.\r\n"
                        )
                except requests.exceptions.HTTPError as hte:
                    if DEBUG:
                        print(hte)
                    writer.write(
                        f"\r\nTemperature {new_temperature} is not supported by the selected model."
                    )
                    continue
                except requests.exceptions.Timeout as to:
                        if DEBUG:
                            print(to)
                        writer.write(
                            "\r\nThe AI server did not respond within the timeout period.\r\n"
                            "Temperature was not changed.\r\n"
                            "Please try again.\r\n"
                        )
                        continue
                except ValueError as ve:
                    if DEBUG:
                        print(ve)
                    writer.write(
                        "\r\nInvalid temperature value.\r\n"
                     )
                    continue
                except Exception as e:
                      logging.exception("Unexpected error while testing temperature")
                      if DEBUG:
                          print(e)
                      writer.write(
                            "\r\nUnexpected error while testing temperature.\r\n"
                            "Temperature was not changed.\r\n"
                            "See retroai.log for the full error details.\r\n"
                        )
                      continue
            await writer.drain()

        elif choice == "2":
            if not model_instance_id:
                writer.write("\r\nNo model is loaded.\r\nLoad a model before configuring Max Output Tokens.\r\n")
                await writer.drain()
                continue
            max_output_tokens_value = ""
            writer.write(
                "\r\n"
                "Enter R for RetroAI Default (4096) Max Output Tokens.\r\n"
                "Enter M for Model Default.\r\n"
                f"Current Max Output Tokens: "
                f"{'Model Default' if max_output_tokens is None else max_output_tokens}\r\n"
            )
            writer.write("\r\nEnter Max Output Tokens Value (16-16384) : ")
            await writer.drain()

            while True:
                user_input_max_output_tokens_value = await read_char(reader) 

                if not user_input_max_output_tokens_value:
                    return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning
                               
                if user_input_max_output_tokens_value == "\x1b":
                    next_char = await read_char(reader)
                    if next_char == "[":
                        while True:
                            seq_char = await read_char(reader)
                            if seq_char.isalpha() or seq_char == "~":
                                break
                    continue


                if legacy_terminal:
                    if user_input_max_output_tokens_value == "\n":
                        continue

                    if user_input_max_output_tokens_value == "\r":
                        writer.write("\r\n")
                        await writer.drain()
                        break

                    if user_input_max_output_tokens_value in ("\x08", "\x7f"):
                        if max_output_tokens_value:
                            old_length = len(max_output_tokens_value)
                            max_output_tokens_value = max_output_tokens_value[:-1]
                            prompt_length = len("Enter Max Output Tokens Value (16-16384) : ")
                            await legacy_erase_input_character(
                                writer,
                                old_length,
                                prompt_length
                            )
                        continue
    
                else:
                    # Universal Enter-Key Handling
                    if user_input_max_output_tokens_value in ("\r", "\n"):
                        if user_input_max_output_tokens_value == "\n" and not max_output_tokens_value:
                            continue 
                        writer.write("\r\n")
                        break

                    if user_input_max_output_tokens_value in ("\x08", "\x7f"):
                        if max_output_tokens_value:
                            old_length = len(max_output_tokens_value)
                            max_output_tokens_value = max_output_tokens_value[:-1]
                            await erase_input_character(writer, old_length, max_output_tokens_value, "Enter Max Output Tokens Value (16-16384) : ")
                        continue

                if ((len("Enter Max Output Tokens Value (16-16384) : ") + len(max_output_tokens_value)) % TERMINAL_WIDTH == 0 and len(max_output_tokens_value) > 0):
                    writer.write("\r\n")
    
                writer.write(user_input_max_output_tokens_value)   # Echo typed character
                await writer.drain()
                max_output_tokens_value += user_input_max_output_tokens_value 
                
            max_output_tokens_value = max_output_tokens_value.strip().upper()

            if max_output_tokens_value == "R":

                max_output_tokens = 4096

                writer.write(
                    "\r\n"
                    "Max Output Tokens set to RetroAI Default (4096).\r\n"
                )

            elif max_output_tokens_value == "M":
                    max_output_tokens = None
                
                    writer.write(
                        "\r\n"
                        "Max Output Tokens set to Model Default.\r\n"
                    )
            else:
                try:
                    new_max_output_tokens = int(max_output_tokens_value)

                    if 16 <= new_max_output_tokens <= 16384:
                        
                        test_max_output_tokens_config_payload = {
                                "model": model_instance_id,
                                "input": "Hi",
                                "temperature": temperature,
                                "max_output_tokens": new_max_output_tokens,
                                "store":False
                        }
                        r = requests.post(url, json=test_max_output_tokens_config_payload, headers=lm_headers(), timeout=30)
                        r.raise_for_status()

                        if DEBUG:
                            print("TESTING MAX OUTPUT TOKENS : ")
                            print(json.dumps(r.json(), indent=2))

                        max_output_tokens = new_max_output_tokens

                        writer.write(f"\r\nMax Output Tokens set to {max_output_tokens}.\r\n")
                    else:
                        writer.write(
                             "\r\n"
                             "Max Output Tokens must be from 16 to 16384.\r\n"
                         )
                        
                except requests.exceptions.HTTPError as hte:
                    if DEBUG:
                        print(hte)
                    writer.write(
                            "\r\n"
                            "The selected model or AI server rejected this Max Output Tokens value.\r\n"
                            "Max Output Tokens was not changed."
                    )
                    continue

                except requests.exceptions.Timeout as to:
                    if DEBUG:
                        print(to)
                    writer.write(
                        "\r\nThe AI server did not respond within the timeout period.\r\n"
                        "Max Output Tokens was not changed.\r\n"
                        "Please try again.\r\n"
                    )
                    continue
                except ValueError as ve:
                    if DEBUG:
                        print(ve)
                    writer.write(
                        "\r\n"
                        "Invalid Max Output Tokens value.\r\n"
                    )
                    continue
                except Exception as e:
                    logging.exception("Unexpected error while testing Max Output Tokens")
                    if DEBUG:
                        print(e)
                    writer.write(
                    "\r\nUnexpected error while testing Max Output Tokens.\r\n"
                    "Max Output Tokens was not changed.\r\n"
                    "See retroai.log for the full error details.\r\n"
                    )
                    continue

            await writer.drain()

        elif choice == "3":
            if not model_instance_id:
                writer.write(
                    "\r\nNo model is loaded.\r\n"
                    "Load a model before configuring Top P.\r\n"
                )
                await writer.drain()
                continue
            
            top_p_value = ""
        
            writer.write(
                "\r\n"
                "Enter M for Model Default.\r\n"
                f"Current Top P: "
                f"{'Model Default' if top_p is None else top_p}\r\n"
            )
           
           
            writer.write("\r\nEnter Top P Value (0.0-1.0) : ")
            await writer.drain()
        
            while True:
                user_input_top_p_value = await read_char(reader)
        
                if not user_input_top_p_value:
                    return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning
        
                if user_input_top_p_value == "\x1b":
                    next_char = await read_char(reader)
        
                    if next_char == "[":
                        while True:
                            seq_char = await read_char(reader)
                            if seq_char.isalpha() or seq_char == "~":
                                break
                    continue
        
                if legacy_terminal:
                    if user_input_top_p_value == "\n":
                        continue
        
                    if user_input_top_p_value == "\r":
                        writer.write("\r\n")
                        await writer.drain()
                        break
        
                    if user_input_top_p_value in ("\x08", "\x7f"):
                        if top_p_value:
                            old_length = len(top_p_value)
                            top_p_value = top_p_value[:-1]
        
                            prompt_length = len("Enter Top P Value (0.0-1.0) : ")
        
                            await legacy_erase_input_character(
                                writer,
                                old_length,
                                prompt_length
                            )
        
                        continue
        
                else:
                    if user_input_top_p_value in ("\r", "\n"):
                        if user_input_top_p_value == "\n" and not top_p_value:
                            continue
        
                        writer.write("\r\n")
                        await writer.drain()
                        break
        
                    if user_input_top_p_value in ("\x08", "\x7f"):
                        if top_p_value:
                            old_length = len(top_p_value)
                            top_p_value = top_p_value[:-1]
        
                            await erase_input_character(
                                writer,
                                old_length,
                                top_p_value,
                                "Enter Top P Value (0.0-1.0) : "
                            )
        
                        continue
                              

                if((len("Enter Top P Value (0.0-1.0) : ") + len(top_p_value)) % TERMINAL_WIDTH == 0 and len(top_p_value) > 0):
                    writer.write("\r\n")
        
                writer.write(user_input_top_p_value)
                await writer.drain()
        
                top_p_value += user_input_top_p_value
        
            top_p_value = top_p_value.strip().upper()
        
            if top_p_value == "M":
        
                top_p = None
        
                writer.write(
                    "\r\n"
                    "Top P set to Model Default.\r\n"
                )
        
            else:
        
                try:
                    new_top_p = float(top_p_value)
        
                    if 0.0 <= new_top_p <= 1.0:
        
                        test_top_p_config_payload = {
                            "model": model_instance_id,
                            "input": "Hi",
                            "temperature": temperature,
                            "top_p": new_top_p,
                            "max_output_tokens": 1,
                            "store": False
                        }
        
                        r = requests.post(
                            url,
                            json=test_top_p_config_payload,
                            headers=lm_headers(),
                            timeout=30
                        )
        
                        r.raise_for_status()
        
                        if DEBUG:
                            print("TESTING TOP P : ")
                            print(json.dumps(r.json(), indent=2))
        
                        top_p = new_top_p
        
                        writer.write(
                            f"\r\nTop P set to {top_p}.\r\n"
                        )
        
                    else:
        
                        writer.write(
                            "\r\n"
                            "Top P must be between 0.0 and 1.0.\r\n"
                        )
        
                except requests.exceptions.HTTPError as hte:
        
                    if DEBUG:
                        print(hte)
        
                    writer.write(
                        "\r\n"
                        "The selected model or AI server rejected this Top P value.\r\n"
                        "Top P was not changed.\r\n"
                    )
        
                except requests.exceptions.Timeout as to:
        
                    if DEBUG:
                        print(to)
        
                    writer.write(
                        "\r\n"
                        "The AI server did not respond within the timeout period.\r\n"
                        "Top P was not changed.\r\n"
                        "Please try again.\r\n"
                    )
        
                except ValueError as ve:
        
                    if DEBUG:
                        print(ve)
        
                    writer.write(
                        "\r\n"
                        "Invalid Top P value.\r\n"
                    )
        
                except Exception as e:
        
                    logging.exception(
                        "Unexpected error while testing Top P"
                    )
        
                    if DEBUG:
                        print(e)
        
                    writer.write(
                        "\r\n"
                        "Unexpected error while testing Top P.\r\n"
                        "Top P was not changed.\r\n"
                        "See retroai.log for the full error details.\r\n"
                    )
        
                    continue
        
            await writer.drain()

        elif choice == "4":
            if not model_instance_id:
                writer.write(
                    "\r\nNo model is loaded.\r\n"
                    "Load a model before configuring Top K.\r\n"
                )
                await writer.drain()
                continue

            if API_MODE==API_MODE_LIST[1]:
                writer.write(
                      "\r\nTop K is unavailable in OpenAI API Compatible mode.\r\n"
                )
                await writer.drain()
                continue

            top_k_value = ""
        
            writer.write(
                "\r\n"
                "Enter M for Model Default.\r\n"
                f"Current Top K: "
                f"{'Model Default' if top_k is None else top_k}\r\n"
            )
        
            writer.write("\r\nEnter Top K (0+) : ")
            await writer.drain()
        
            while True:
                user_input_top_k_value = await read_char(reader)
        
                if not user_input_top_k_value:
                    return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning
        
                if user_input_top_k_value == "\x1b":
                    next_char = await read_char(reader)
        
                    if next_char == "[":
                        while True:
                            seq_char = await read_char(reader)
        
                            if seq_char.isalpha() or seq_char == "~":
                                break
        
                    continue
        
                if legacy_terminal:
                    if user_input_top_k_value == "\n":
                        continue
        
                    if user_input_top_k_value == "\r":
                        writer.write("\r\n")
                        await writer.drain()
                        break
        
                    if user_input_top_k_value in ("\x08", "\x7f"):
                        if top_k_value:
                            old_length = len(top_k_value)
                            top_k_value = top_k_value[:-1]
        
                            prompt_length = len("Enter Top K (0+) : ")
        
                            await legacy_erase_input_character(
                                writer,
                                old_length,
                                prompt_length
                            )
        
                        continue
        
                else:
                    if user_input_top_k_value in ("\r", "\n"):
                        if user_input_top_k_value == "\n" and not top_k_value:
                            continue
        
                        writer.write("\r\n")
                        await writer.drain()
                        break
        
                    if user_input_top_k_value in ("\x08", "\x7f"):
                        if top_k_value:
                            old_length = len(top_k_value)
                            top_k_value = top_k_value[:-1]
        
                            await erase_input_character(
                                writer,
                                old_length,
                                top_k_value,
                                "Enter Top K (0+) : "
                            )
        
                        continue
        
                if ((len("Enter Top K (0+) : ") + len(top_k_value)) % TERMINAL_WIDTH == 0 and len(top_k_value) > 0):
                    writer.write("\r\n")
        
                writer.write(user_input_top_k_value)
                await writer.drain()
        
                top_k_value += user_input_top_k_value
        
            top_k_value = top_k_value.strip().upper()
        
            if top_k_value == "M":
        
                top_k = None
        
                writer.write(
                    "\r\n"
                    "Top K set to Model Default.\r\n"
                )
        
            else:
        
                try:
                    new_top_k = int(top_k_value)
        
                    if new_top_k >= 0:
        
                        test_top_k_config_payload = {
                            "model": model_instance_id,
                            "input": "Hi",
                            "temperature": temperature,
                            "top_k": new_top_k,
                            "max_output_tokens": 1,
                            "store": False
                        }
        
                        r = requests.post(
                            url,
                            json=test_top_k_config_payload,
                            headers=lm_headers(),
                            timeout=30
                        )
        
                        r.raise_for_status()
        
                        if DEBUG:
                            print("TESTING TOP K : ")
                            print(json.dumps(r.json(), indent=2))
        
                        top_k = new_top_k
        
                        writer.write(
                            f"\r\nTop K set to {top_k}.\r\n"
                        )
        
                    else:
                        writer.write(
                            "\r\n"
                            "Top K must be 0 or greater.\r\n"
                        )
        
                except requests.exceptions.HTTPError as hte:
        
                    if DEBUG:
                        print(hte)
        
                        writer.write(
                                "\r\n"
                                "The selected model or AI server rejected this Top K value.\r\n"
                                "Top K was not changed.\r\n"
                        )
        
                except requests.exceptions.Timeout as to:
        
                    if DEBUG:
                        print(to)
        
                    writer.write(
                        "\r\n"
                        "The AI server did not respond within "
                        "the timeout period.\r\n"
                        "Top K was not changed.\r\n"
                        "Please try again.\r\n"
                    )
        
                except ValueError as ve:
        
                    if DEBUG:
                        print(ve)
        
                    writer.write(
                        "\r\n"
                        "Invalid Top K value.\r\n"
                    )
        
                except Exception as e:
        
                    logging.exception(
                        "Unexpected error while testing Top K"
                    )
        
                    if DEBUG:
                        print(e)

                    writer.write(
                        "\r\n"
                        "Unexpected error while testing Top K.\r\n"
                        "Top K was not changed.\r\n"
                        "See retroai.log for the full error details.\r\n"
                    )    
                    continue
        
            await writer.drain()

        elif choice == "5":
            if not model_instance_id:
                writer.write(
                    "\r\nNo model is loaded.\r\n"
                    "Load a model before configuring Min P.\r\n"
                )
                await writer.drain()
                continue

            if API_MODE==API_MODE_LIST[1]:
                writer.write(
                      "\r\nMin P is unavailable in OpenAI API Compatible mode.\r\n"
                )
                await writer.drain()
                continue

            min_p_value = ""
        
            writer.write(
                "\r\n"
                "Enter M for Model Default.\r\n"
                f"Current Min P: "
                f"{'Model Default' if min_p is None else min_p}\r\n"
            )
        
            writer.write("\r\nEnter Min P Value (0.0-1.0) : ")
            await writer.drain()
        
            while True:
                user_input_min_p_value = await read_char(reader)
        
                if not user_input_min_p_value:
                    return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning
        
                if user_input_min_p_value == "\x1b":
                    next_char = await read_char(reader)
        
                    if next_char == "[":
                        while True:
                            seq_char = await read_char(reader)
        
                            if seq_char.isalpha() or seq_char == "~":
                                break
        
                    continue
        
                if legacy_terminal:
                    if user_input_min_p_value == "\n":
                        continue
        
                    if user_input_min_p_value == "\r":
                        writer.write("\r\n")
                        await writer.drain()
                        break
        
                    if user_input_min_p_value in ("\x08", "\x7f"):
                        if min_p_value:
                            old_length = len(min_p_value)
                            min_p_value = min_p_value[:-1]
        
                            prompt_length = len("Enter Min P Value (0.0-1.0) : ")
        
                            await legacy_erase_input_character(
                                writer,
                                old_length,
                                prompt_length
                            )
        
                        continue
        
                else:
                    if user_input_min_p_value in ("\r", "\n"):
                        if user_input_min_p_value == "\n" and not min_p_value:
                            continue
        
                        writer.write("\r\n")
                        await writer.drain()
                        break
        
                    if user_input_min_p_value in ("\x08", "\x7f"):
                        if min_p_value:
                            old_length = len(min_p_value)
                            min_p_value = min_p_value[:-1]
        
                            await erase_input_character(
                                writer,
                                old_length,
                                min_p_value,
                                "Enter Min P Value (0.0-1.0) : "
                            )
        
                        continue
        
                if ((len("Enter Min P Value (0.0-1.0) : ") + len(min_p_value)) % TERMINAL_WIDTH == 0 and len(min_p_value) > 0):
                    writer.write("\r\n")
        
                writer.write(user_input_min_p_value)
                await writer.drain()
        
                min_p_value += user_input_min_p_value
        
            min_p_value = min_p_value.strip().upper()
        
            if min_p_value == "M":
        
                min_p = None
        
                writer.write(
                    "\r\n"
                    "Min P set to Model Default.\r\n"
                )
        
            else:
        
                try:
                    new_min_p = float(min_p_value)
        
                    if 0.0 <= new_min_p <= 1.0:
        
                        test_min_p_config_payload = {
                            "model": model_instance_id,
                            "input": "Hi",
                            "temperature": temperature,
                            "min_p": new_min_p,
                            "max_output_tokens": 1,
                            "store": False
                        }
        
                        r = requests.post(
                            url,
                            json=test_min_p_config_payload,
                            headers=lm_headers(),
                            timeout=30
                        )
        
                        r.raise_for_status()
        
                        if DEBUG:
                            print("TESTING MIN P : ")
                            print(json.dumps(r.json(), indent=2))
        
                        min_p = new_min_p
        
                        writer.write(
                            f"\r\nMin P set to {min_p}.\r\n"
                        )
        
                    else:
                        writer.write(
                            "\r\n"
                            "Min P must be between 0.0 and 1.0.\r\n"
                        )
        
                except requests.exceptions.HTTPError as hte:
        
                    if DEBUG:
                        print(hte)
        
                    writer.write(
                        "\r\n"
                        "The selected model or AI server rejected this Min P value.\r\n"
                        "Min P was not changed.\r\n"
                    )
        
                except requests.exceptions.Timeout as to:
        
                    if DEBUG:
                        print(to)
        
                    writer.write(
                        "\r\n"
                        "The AI server did not respond within "
                        "the timeout period.\r\n"
                        "Min P was not changed.\r\n"
                        "Please try again.\r\n"
                    )
        
                except ValueError as ve:
        
                    if DEBUG:
                        print(ve)
        
                    writer.write(
                        "\r\n"
                        "Invalid Min P value.\r\n"
                    )
        
                except Exception as e:
        
                    logging.exception(
                        "Unexpected error while testing Min P"
                    )
        
                    if DEBUG:
                        print(e)
        
                    writer.write(
                        "\r\n"
                        "Unexpected error while testing Min P.\r\n"
                        "Min P was not changed.\r\n"
                        "See retroai.log for the full error details.\r\n"
                    )
        
                    continue
        
            await writer.drain()

        elif choice == "6":
            if not model_instance_id:
                writer.write(
                    "\r\nNo model is loaded.\r\n"
                    "Load a model before configuring Repeat Penalty.\r\n"
                )
                await writer.drain()
                continue

            if API_MODE==API_MODE_LIST[1]:
                writer.write(
                        "\r\nRepeat Penalty is unavailable in OpenAI API Compatible mode.\r\n"
                )
                await writer.drain()
                continue
            
            repeat_penalty_value = ""
        
            writer.write(
                "\r\n"
                "Enter M for Model Default.\r\n"
                f"Current Repeat Penalty: "
                f"{'Model Default' if repeat_penalty is None else repeat_penalty}\r\n"
            )
        
            writer.write("\r\nEnter Repeat Penalty Value (0.1-2.0) : ")
            await writer.drain()
        
            while True:
                user_input_repeat_penalty_value = await read_char(reader)
        
                if not user_input_repeat_penalty_value:
                    return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning
        
                if user_input_repeat_penalty_value == "\x1b":
                    next_char = await read_char(reader)
        
                    if next_char == "[":
                        while True:
                            seq_char = await read_char(reader)
        
                            if seq_char.isalpha() or seq_char == "~":
                                break
        
                    continue
        
                if legacy_terminal:
                    if user_input_repeat_penalty_value == "\n":
                        continue
        
                    if user_input_repeat_penalty_value == "\r":
                        writer.write("\r\n")
                        await writer.drain()
                        break
        
                    if user_input_repeat_penalty_value in ("\x08", "\x7f"):
                        if repeat_penalty_value:
                            old_length = len(repeat_penalty_value)
                            repeat_penalty_value = repeat_penalty_value[:-1]
        
                            prompt_length = len(
                                "Enter Repeat Penalty Value (0.1-2.0) : "
                            )
        
                            await legacy_erase_input_character(
                                writer,
                                old_length,
                                prompt_length
                            )
        
                        continue
        
                else:
                    if user_input_repeat_penalty_value in ("\r", "\n"):
                        if (
                            user_input_repeat_penalty_value == "\n"
                            and not repeat_penalty_value
                        ):
                            continue
        
                        writer.write("\r\n")
                        await writer.drain()
                        break
        
                    if user_input_repeat_penalty_value in ("\x08", "\x7f"):
                        if repeat_penalty_value:
                            old_length = len(repeat_penalty_value)
                            repeat_penalty_value = repeat_penalty_value[:-1]
        
                            await erase_input_character(
                                writer,
                                old_length,
                                repeat_penalty_value,
                                "Enter Repeat Penalty Value (0.1-2.0) : "
                            )
        
                        continue
        
                if ((len("Enter Repeat Penalty Value (0.1-2.0) : ") + len(repeat_penalty_value)) % TERMINAL_WIDTH == 0 and len(repeat_penalty_value) > 0):
                    writer.write("\r\n")
        
                writer.write(user_input_repeat_penalty_value)
                await writer.drain()
        
                repeat_penalty_value += user_input_repeat_penalty_value
        
            repeat_penalty_value = repeat_penalty_value.strip().upper()
        
            if repeat_penalty_value == "M":
        
                repeat_penalty = None
        
                writer.write(
                    "\r\n"
                    "Repeat Penalty set to Model Default.\r\n"
                )
        
            else:
        
                try:
                    new_repeat_penalty = float(repeat_penalty_value)
        
                    if 0.1 <= new_repeat_penalty <= 2.0:
        
                        test_repeat_penalty_config_payload = {
                            "model": model_instance_id,
                            "input": "Hi",
                            "temperature": temperature,
                            "repeat_penalty": new_repeat_penalty,
                            "max_output_tokens": 1,
                            "store": False
                        }
        
                        r = requests.post(
                            url,
                            json=test_repeat_penalty_config_payload,
                            headers=lm_headers(),
                            timeout=30
                        )
        
                        r.raise_for_status()
        
                        if DEBUG:
                            print("TESTING REPEAT PENALTY : ")
                            print(json.dumps(r.json(), indent=2))
        
                        repeat_penalty = new_repeat_penalty
        
                        writer.write(
                            f"\r\nRepeat Penalty set to "
                            f"{repeat_penalty}.\r\n"
                        )
        
                    else:
                        writer.write(
                            "\r\n"
                            "Repeat Penalty must be between "
                            "0.1 and 2.0.\r\n"
                        )
        
                except requests.exceptions.HTTPError as hte:
        
                    if DEBUG:
                        print(hte)
        
                    writer.write(
                        "\r\n"
                        "The selected model or AI server rejected this Repeat Penalty value.\r\n"
                        "Repeat Penalty was not changed.\r\n"
                    )
        
                except requests.exceptions.Timeout as to:
        
                    if DEBUG:
                        print(to)
        
                    writer.write(
                        "\r\n"
                        "The AI server did not respond within "
                        "the timeout period.\r\n"
                        "Repeat Penalty was not changed.\r\n"
                        "Please try again.\r\n"
                    )
        
                except ValueError as ve:
        
                    if DEBUG:
                        print(ve)
        
                    writer.write(
                        "\r\n"
                        "Invalid Repeat Penalty value.\r\n"
                    )
        
                except Exception as e:
        
                    logging.exception(
                        "Unexpected error while testing Repeat Penalty"
                    )
        
                    if DEBUG:
                        print(e)
        
                    writer.write(
                        "\r\n"
                        "Unexpected error while testing "
                        "Repeat Penalty.\r\n"
                        "Repeat Penalty was not changed.\r\n"
                        "See retroai.log for the full error details.\r\n"
                    )
        
                    continue
        
            await writer.drain()

        elif choice == "7":
            show_reasoning = not show_reasoning
            writer.write(
                "\r\n"
                f"Show Reasoning : "
                f"{'ENABLED' if show_reasoning else 'DISABLED'}\r\n"
            )
            await writer.drain()


        else:
            writer.write(
                    "\r\n"
                    "Invalid selection.\r\n"
                    "Choose 1-7 or Q to quit.\r\n"
                )
        await writer.drain()

    return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning

async def select_an_ai_model(reader, writer, legacy_terminal, model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id, client_ip):
        while True:
            models = get_models()
            if models is None:
                writer.write(
                    "\r\nCannot connect to LM Studio.\r\n"
                    "Verify the Local Server is running.\r\n"
                )
                await writer.drain()
                return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
            
            if not models:
                writer.write(
                    "\r\nNo AI models were found in LM Studio.\r\n"
                    "Download a model in LM Studio and try again.\r\n"
                )
                await writer.drain()
                return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
            
            page = 0
        
            while True:

                    writer.write("\r\n")
                    writer.write(model_page(models, page, model))
                    writer.write("\r\nModel> ")
        
                    await writer.drain()

                    choice = ""

                    while True:

                        ch = await read_char(reader)

                        if not ch:
                            return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
                        
                        # Safely swallow complex ANSI 
                        if ch == "\x1b":
                            next_char = await read_char(reader)
                            if next_char == "[":
                                while True:
                                    seq_char = await read_char(reader)
                                    if seq_char.isalpha() or seq_char == "~":
                                        break
                            continue
                            
                        if legacy_terminal:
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
                                    prompt_length = (
                                        len("Model> ")
                                    )
                                    await legacy_erase_input_character(
                                        writer,
                                        old_length,
                                        prompt_length
                                    )
                                continue
        
                        else:
                            # Universal Enter-Key Handling
                            if ch in ("\r", "\n"):
                                if ch == "\n" and not choice:
                                    continue 
                                writer.write("\r\n")
                                break

                            if ch in ("\x08", "\x7f"):
                                if choice:
                                    old_length = len(choice)
                                    choice = choice[:-1]
                                    await erase_input_character(writer, old_length, choice, "Model> ")
                                continue

                        
                        if ((len("Model> ") + len(choice)) % TERMINAL_WIDTH == 0 and len(choice) > 0):
                            writer.write("\r\n")
        
                        writer.write(ch) 
                        await writer.drain()

                        choice += ch
        
                    choice = choice.strip().upper()
        
                    if choice == "Q":
                        break
        
                    elif choice == "N":

                        if (page + 1) * MODELS_PER_PAGE < len(models):
                            page += 1
                        
                        else:
                            total_pages = (len(models) + MODELS_PER_PAGE - 1) // MODELS_PER_PAGE
                            if total_pages == 1:
                                writer.write("\r\nThere is only one page of models.\r\n")
                            else:
                                writer.write("\r\nYou are already on the last page.\r\n")
                            await writer.drain()
        
                    elif choice == "P":

                        if page > 0:
                            page -= 1
                        
                        else:
                            total_pages = (len(models) + MODELS_PER_PAGE - 1) // MODELS_PER_PAGE
                            if total_pages == 1:
                                writer.write("\r\nThere is only one page of models.\r\n")
                            else:
                                writer.write("\r\nYou are already on the first page.\r\n")
                            await writer.drain()

                    elif choice.isdigit():
                       
                        selected = int(choice)
                    
                        if 1 <= selected <= len(models):
                            idx = selected - 1
                            new_model = models[idx]
                    
                            old_model = model
                    
                            if new_model == model:
                                writer.write(
                                    f"\r\nModel already loaded : '{model}'.\r\n"
                                )
                                await writer.drain()
                                continue
                       
                            if DEBUG:
                                print("choice =", repr(choice))
                                print("idx =", idx)
                                print("models[idx] =", repr(models[idx]))
                                print("new_model =", repr(new_model))

                            writer.write("\r\n")
                            task = None
                            try:
                                use_crlf  = False
                                if model_instance_id:
                                    task0 = asyncio.create_task(model_processing_animation(writer, 'UNLOADING_MODEL', old_model))
                                    unload_result =  await asyncio.to_thread(unload_model, model_instance_id)
                                    if not unload_result:
                                        task0.cancel() 
                                        writer.write(
                                            f"Failed to unload current model '{old_model}'.\r\n"
                                        )
                                        await writer.drain()
                                        return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
                                    else:
                                        model = ""
                                        model_instance_id = None
                                        writer.write(f"\r\nUnloaded Model '{old_model}'.\r\n")

                                        if temperature != 0.7 or max_output_tokens != 4096 or top_p is not None or top_k is not None or min_p is not None or repeat_penalty is not None or previous_response_id is not None:

                                            if use_crlf is False:
                                                use_crlf = True

                                            if temperature is not None:
                                                if temperature != 0.7:
                                                    temperature = 0.7
                                                    writer.write("\r\nTemperature reset to RetroAI default value (0.7).")
                                            
                                            if max_output_tokens is not None:
                                                if max_output_tokens != 4096:
                                                    max_output_tokens = 4096
                                                    writer.write(
                                                        "\r\nMax Output Tokens reset to RetroAI default value (4096).\r\n"
                                                    )

                                            if top_p is not None:
                                                top_p = None
                                                writer.write(
                                                    "\r\nTop P reset to Model Default value."
                                                )
                                            
                                            if top_k is not None:
                                                top_k = None
                                                writer.write(
                                                    "\r\nTop K reset to Model Default value."
                                                )
                                            
                                            if min_p is not None:
                                                min_p = None
                                                writer.write(
                                                    "\r\nMin P reset to Model Default value."
                                                )
                                            
                                            if repeat_penalty is not None:
                                                repeat_penalty = None
                                                writer.write(
                                                    "\r\nRepeat Penalty reset to Model Default value."
                                                )
                                            
                                            
                                            if previous_response_id is not None:
                                                previous_response_id = None
                                                writer.write("\r\nPrevious Conversation cleared.")
                                            
                                            
                                        task0.cancel()
                                                                          
                               
                                if use_crlf:
                                    writer.write("\r\n")
                                    writer.write("\r\n")
                                                                    
                                task = asyncio.create_task(model_processing_animation(writer, 'LOADING_MODEL', new_model))

                                result = await asyncio.to_thread(
                                    load_model,
                                    new_model
                                )
                                
                                if result and result.get("status") == "loaded":
                                
                                    model = new_model
                                    model_instance_id = result.get("instance_id")
                                    writer.write(
                                        f"\r\nModel Loaded : '{model}'.\r\n"
                                    )
                                
                                else:
                                    writer.write(
                                        f"\r\nFailed to load model : '{new_model}'.\r\n"
                                    )

                                await writer.drain()
                                break
                            except Exception as e:
                                    logging.exception("Error while loading a model " 
                                    "(ip=%s, model=%s, error_code=%s)",
                                        client_ip,
                                        model_instance_id,
                                        e
                                    )
                                    if DEBUG:
                                        print(e)
                                    writer.write(
                                        "\r\n"
                                        "ERROR:\r\n"
                                        "Error while loading model.\r\n"
                                        "See retroai.log for the full error details..\r\n"
                                    )
                            finally:
                                if task is not None:
                                    task.cancel()
                                    try:
                                        await task
                                    except asyncio.CancelledError:
                                        pass
                        else:
                            writer.write("\r\nInvalid model number. Please select a listed model.\r\n")
                                    
                    else:
                        writer.write("\r\nInvalid selection.\r\nEnter a model number, N, P, or Q.\r\n")

            await writer.drain()
            return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id

async def info(reader, writer, model, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning, legacy_terminal):   
    lm_endpoint = (
            f"{get_local_machine_ip()}:{LM_PORT}"
            if LM_HOST == "127.0.0.1"
            else f"{LM_HOST}:{LM_PORT}"
            )
    info_lines = (
            "\r\n"
            "+------------------------------------------------------------------------------+\r\n"
            "|                            RetroAI Information                               |\r\n"
            "+------------------------------------------------------------------------------+\r\n"
            + info_row("Version", VERSION)
            + info_row("Author", AUTHOR)
            + info_row("License", "GNU GPL v3")
            + info_row("Github Author", GITHUB_AUTHOR_PROFILE)
            + info_row("Github Project", GITHUB_PROJECT)
            + info_row("Python Version", platform.python_version())
            + info_row("API", api_mode_name())
            + info_row("LM Studio Address", lm_endpoint)
            + info_row("Telnet Address", get_local_telnet_endpoint(writer))
            + info_row("API Key", "CONFIGURED" if LM_API_KEY else "NOT CONFIGURED")
            + info_row("Model", model if model else "NONE LOADED")
            + info_row("Temperature", temperature if temperature is not None else "MODEL DEFAULT")
            + info_row("Max Output Tokens", max_output_tokens if max_output_tokens is not None else "MODEL DEFAULT")
            + info_row("Top-P", "N/A" if not model
                                      else top_p if top_p is not None
                                      else "MODEL DEFAULT"
                                   )
            + info_row(
                "Top-K",
                "N/A"
                if API_MODE == API_MODE_LIST[1]
                else (
                    "N/A" if not model
                    else top_k if top_k is not None
                    else "MODEL DEFAULT"
                )
            )
            + info_row(
                "Min-P",
                "N/A"
                if API_MODE == API_MODE_LIST[1]
                else (
                    "N/A" if not model
                    else min_p if min_p is not None
                    else "MODEL DEFAULT"
                )
            )
            + info_row(
                "Repeat Penalty",
                "N/A"
                if API_MODE == API_MODE_LIST[1]
                else (
                    "N/A" if not model
                    else repeat_penalty if repeat_penalty is not None
                    else "MODEL DEFAULT"
                )
            )
            + info_row("Show Reasoning", "ENABLED" if show_reasoning else "DISABLED")
            + info_row("Legacy Terminal", "ENABLED" if legacy_terminal else "DISABLED")
            + info_row("Debug", "ENABLED" if DEBUG else "DISABLED")
            + "+------------------------------------------------------------------------------+\r\n"
        )


    if legacy_terminal:
        await display_legacy_paged_output(reader, writer, info_lines)
    else:
        writer.write(info_lines)
        await writer.drain()


async def unload(writer, model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id):
     while True:
        if model:
            try:
                use_crlf  = False

                old_model = model
                writer.write("\r\n")
   
                task = asyncio.create_task(model_processing_animation(writer, 'UNLOADING_MODEL', old_model))
       
                
                if model_instance_id:
                    unload_result = await asyncio.to_thread(unload_model,model_instance_id)
                    writer.write("\r\n")
                    
                    if not unload_result:
                        
                        writer.write(
                            f"\r\nFailed to unload current model '{model}'.\r\n"
                        )
                        await writer.drain()
                        return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
                        
                    else:
                        
                        if temperature != 0.7 or max_output_tokens != 4096 or top_p is not None or top_k is not None or min_p is not None or repeat_penalty is not None or previous_response_id is not None:
                            if use_crlf is False:
                                use_crlf = True

                            if temperature is not None:
                                if temperature != 0.7:
                                    temperature = 0.7
                                    writer.write("\r\nTemperature reset to RetroAI default value (0.7).")
                            
                            if max_output_tokens is not None:
                                if max_output_tokens != 4096:
                                    max_output_tokens = 4096
                                    writer.write(
                                        "\r\nMax Output Tokens reset to RetroAI default value (4096).\r\n"
                                    )

                            if top_p is not None:
                                top_p = None
                                writer.write(
                                    "\r\nTop P reset to Model Default value."
                                )
                            
                            if top_k is not None:
                                top_k = None
                                writer.write(
                                    "\r\nTop K reset to Model Default value."
                                )
                            
                            if min_p is not None:
                                min_p = None
                                writer.write(
                                    "\r\nMin P reset to Model Default value."
                                )
                            
                            if repeat_penalty is not None:
                                repeat_penalty = None
                                writer.write(
                                    "\r\nRepeat Penalty reset to Model Default value."
                                )
                            
                            
                            if previous_response_id is not None:
                                previous_response_id = None
                                writer.write("\r\nPrevious Conversation cleared.")
                        
                        model_instance_id = None
                        model = None

                        if use_crlf:
                            writer.write("\r\n")
                            writer.write("\r\n")

                        writer.write(f"Model '{old_model}' unloaded.\r\n")
            finally:
                task.cancel()     
        else:
            writer.write("\r\nNo AI model is currently loaded.\r\n")
        await writer.drain()
        return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id

async def chat(reader, writer, model, model_instance_id, system_prompt, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id, show_reasoning, legacy_terminal, client_ip):

    if not model:
            writer.write(
                "\r\n"
                "No AI model is currently loaded.\r\n"
                "Type MODEL to load an AI model.\r\n"
            )
            await writer.drain()
            return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
    else:
        writer.write(
                "\r\n"
                "Entering AI Chat...\r\n"
                "Type EXIT or QUIT to return to the main menu.\r\n"
        )
        await writer.drain()

    while True:
        stream_queue = asyncio.Queue()
        loop = asyncio.get_running_loop()
        writer.write("\r\nChat> ")
        await writer.drain()
        chat = ""
        
        while True:
            chat_input = await read_char(reader)
            
            if not chat_input:
                return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
            
            # Safely swallow complex ANSI 
            if chat_input == "\x1b":
                next_char = await read_char(reader)
                if next_char == "[":
                    while True:
                        seq_char = await read_char(reader)
                        if seq_char.isalpha() or seq_char == "~":
                            break
                continue

            if legacy_terminal:
                if chat_input == "\n":
                    continue
                                
                if chat_input == "\r":
                    writer.write("\r\n")
                    await writer.drain()
                    break

                if chat_input in ("\x08", "\x7f"):  # Backspace or DEL
                        if chat:
                            old_length = len(chat)
                            chat = chat[:-1]
                            prompt_length = (
                                len("Chat> ") 
                            )
                            await legacy_erase_input_character(
                                writer,
                                old_length,
                                prompt_length
                            )
                        continue
            else:
                # Universal Enter-Key Handling
                if chat_input in ("\r", "\n"):
                    if chat_input == "\n" and not chat:
                        continue 
                    writer.write("\r\n")
                    break
                
                # Redraw-based Backspace Handling
                if chat_input in ("\x08", "\x7f"): 
                    if chat:
                        old_length = len(chat)
                        chat = chat[:-1]
                        prompt_length = "Chat> " 
                        await erase_input_character(writer, old_length, chat, prompt_length)
                    continue

            # Explicitly wrap before writing the character that would
            # otherwise land on the terminal boundary. 
            prompt_str = "Chat> " 
            if ((len(prompt_str) + len(chat)) % TERMINAL_WIDTH == 0 and len(chat) > 0):
                    writer.write("\r\n")
                
            
            
            writer.write(chat_input)   # Echo typed character
            await writer.drain()
            chat += chat_input

        chat = chat.strip()
        try:
            if chat.upper() == "EXIT" or chat.upper() == "QUIT":
                writer.write(
                    "\r\n"
                    "Returning to the main menu...\r\n"
                )
                await writer.drain()
                return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
            
            elif not chat:
                 writer.write("\r\nNothing entered.\r\n")
                 await writer.drain()
                 continue
            else:
                await writer.drain()
                use_crlf  = False
                               
                llm_task = None
                
                status = ""
                thinking = ""
                answer = ""
                
                writer.write(f"\r\nModel: {model}\r\n")   
                try:
                    if DEBUG:
                        print("MODEL:", repr(model))
                        print("MODEL INSTANCE:", repr(model_instance_id))
                        print("PREVIOUS RESPONSE:", repr(previous_response_id))

                    
                    llm_task = asyncio.create_task(
                            asyncio.to_thread(
                                ask_llm,
                                chat,
                                system_prompt,
                                previous_response_id,
                                model_instance_id,
                                temperature,
                                max_output_tokens,
                                top_p, 
                                top_k, 
                                min_p, 
                                repeat_penalty, 
                                show_reasoning,
                                stream_queue,
                                loop,
                                client_ip
                            )
                        )

                    thinking_state = {
                            "line_len": 0,
                            "pending_word": "",
                            "pending_space": False,
                        }
                    
                    answer_state = {
                            "line_len": 0,
                            "pending_word": "",
                            "pending_space": False,
                        }
                    
                    thinking_started = False
                    answer_started = False
                    displayed_page_lines = 0

                    # Read generated chunks
                    while not llm_task.done():
                        try:
                            chunk_type, chunk = await asyncio.wait_for(
                                stream_queue.get(),
                                timeout=0.1
                            )
                            if chunk_type == "thinking":
                                if not thinking_started:
                                    writer.write("\r\nThinking...\r\n")
                                    await writer.drain()
                                    thinking_started = True
                
                                output = stream_write(
                                    chunk,
                                    thinking_state,
                                    LINE_WIDTH,
                                    final=False
                                )
                
                                if output:
                                    writer.write(output)
                                    await writer.drain()
                                    displayed_page_lines += output.count("\r\n")
                                    if displayed_page_lines >= PAGER_LINES:
                                        if not await stream_page_break(reader, writer):
                                            break
                                        displayed_page_lines = 0
                
                            elif chunk_type == "answer":
                
                                if not answer_started:
                                    if thinking_started:
                                        writer.write("\r\n")
                                    writer.write("\r\nAnswer...\r\n")
                                    await writer.drain()
                                    answer_started = True
                
                                output = stream_write(
                                    chunk,
                                    answer_state,
                                    LINE_WIDTH,
                                    final=False
                                )
                
                                if output:
                                    writer.write(output)
                                    await writer.drain()
                                    displayed_page_lines += output.count("\r\n")
                                    if displayed_page_lines >= PAGER_LINES:
                                        if not await stream_page_break(reader, writer):
                                            break
                                        displayed_page_lines = 0
                                    
                        except asyncio.TimeoutError as ase:
                                if DEBUG:
                                    print(ase)
                                continue
                        
                    if API_MODE==API_MODE_LIST[0]:

                        (
                            status,
                            thinking,
                            answer,
                            tokens_per_second,
                            total_output_tokens,
                            input_tokens,
                            time_to_first_token_seconds,
                            previous_response_id
                        ) = await llm_task

                    elif API_MODE==API_MODE_LIST[1]:

                        (
                            status,
                            thinking,
                            answer,
                            total_output_tokens,
                            input_tokens,
                            reasoning_tokens,
                            previous_response_id
                        ) = await llm_task
                        
                    # Flush remaining chunks
                    while not stream_queue.empty():
                        chunk_type, chunk = await stream_queue.get()
                        if chunk_type == "thinking":
                            if not thinking_started:
                                writer.write("\r\nThinking...\r\n")
                                thinking_started = True

                            output = stream_write(
                                chunk,
                                thinking_state,
                                LINE_WIDTH,
                                final=False
                            )
                                
                            if output:
                                writer.write(output)
                                displayed_page_lines += output.count("\r\n")
                                if displayed_page_lines >= PAGER_LINES:
                                    if not await stream_page_break(reader, writer):
                                        break
                                    displayed_page_lines = 0
                    
                        elif chunk_type == "answer":
                            if not answer_started:
                                writer.write("\r\nAnswer...\r\n")
                                answer_started = True
                                
                            output = stream_write(
                                chunk,
                                answer_state,
                                LINE_WIDTH,
                                final=False
                            )

                            if output:
                                writer.write(output)
                                displayed_page_lines += output.count("\r\n")
                                if displayed_page_lines >= PAGER_LINES:
                                    if not await stream_page_break(reader, writer):
                                        break
                                    displayed_page_lines = 0


                    await writer.drain()
                    
                    

                    if DEBUG:
                            print("ASK_LLM RETURNED PREVIOUS RESPONSE:", repr(previous_response_id))
                    if status != "":
                        if DEBUG:
                            print(f"DEBUG STATUS: {status}")
                        if status == "MODEL_INCOMPATIBLE":
                            unload_result = unload_model(model_instance_id)
                            if not unload_result:
                                writer.write(
                                    "\r\nFATAL ERROR:\r\n"
                                    "The selected model is incompatible with RetroAI.\r\n"
                                    "RetroAI failed to unload the model.\r\n"
                                    "This session will now disconnect.\r\n"
                                )
                                await writer.drain()
                                writer.close()
                                await writer.wait_closed()
                                break
                            else:
                                model_instance_id = None
                                model = None
                                writer.write(f"\r\n{answer}")
                                writer.write(f"\r\nStatus : {status}\r\n")

                                if temperature != 0.7 or max_output_tokens != 4096 or top_p is not None or top_k is not None or min_p is not None or repeat_penalty is not None or previous_response_id is not None:
                                    if use_crlf is False:
                                        use_crlf = True

                                    if temperature != 0.7:
                                        temperature = 0.7
                                        writer.write("\r\nTemperature reset to RetroAI default value (0.7).")
                                    
                                    if max_output_tokens != 4096:
                                        max_output_tokens = 4096
                                        writer.write("\r\nMax Output Tokens reset to RetroAI default value (4096).")

                                    if top_p is not None:
                                        top_p = None
                                        writer.write(
                                            "\r\nTop P reset to Model Default value."
                                        )
                                    
                                    if top_k is not None:
                                        top_k = None
                                        writer.write(
                                            "\r\nTop K reset to Model Default value."
                                        )
                                    
                                    if min_p is not None:
                                        min_p = None
                                        writer.write(
                                            "\r\nMin P reset to Model Default value."
                                        )
                                    
                                    if repeat_penalty is not None:
                                        repeat_penalty = None
                                        writer.write(
                                            "\r\nRepeat Penalty reset to Model Default value."
                                        )
                                    
                                    
                                    if previous_response_id is not None:
                                        previous_response_id = None
                                        writer.write("\r\nPrevious Conversation cleared.")

                                if use_crlf:
                                    writer.write("\r\n")
                                    
                                    writer.write("\r\nReturning to the main menu...\r\n")                                    
                                    return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id
                                    
                        elif status == "AUTH_ERROR":
                            writer.write(f"\r\n{answer}")
                            writer.write(f"\r\nStatus : {status}\r\n")

                        elif status == "HTTP_ERROR":
                            writer.write(f"\r\n{answer}")
                            writer.write(f"\r\nStatus : {status}\r\n")

                       
                        elif status == "TIMEOUT":
                            writer.write(f"\r\n{answer}")
                            writer.write(f"\r\nStatus : {status}\r\n")
                        
                        elif status == "OFFLINE":
                            writer.write(f"\r\n{answer}")
                            writer.write(f"\r\nStatus : {status}\r\n")
                            
                        elif status == "ERROR":
                            writer.write(f"\r\n{answer}")
                            writer.write(f"\r\nStatus : {status}\r\n")

                        await writer.drain()
                
                
                    if thinking_started:
                
                        output = stream_write(
                            "",
                            thinking_state,
                            LINE_WIDTH,
                            final=True
                        )
                
                        if output:
                            writer.write(output)
                        

                
                    if answer_started:
                
                        output = stream_write(
                            "",
                            answer_state,
                            LINE_WIDTH,
                            final=True
                        )
                        
                        if output:
                            writer.write(output)
                            writer.write("\r\n")

                    await writer.drain()

                    if not answer:
                        if not answer_started:
                            if thinking_started:
                                writer.write("\r\n")
                        writer.write("\r\nAnswer...\r\n")

                        if thinking:
                            writer.write(
                                "\r\nNo final answer was generated.\r\n"
                                "The model may have used the available output tokens for reasoning.\r\n"
                                "Increase Max Output Tokens and try again.\r\n"
                            )

                        else:
                            writer.write(
                                "\r\nNo final answer was generated.\r\n"
                                "The model reached the output token limit before producing a final answer.\r\n"
                                "Increase Max Output Tokens and try again.\r\n"
                            )

                        await writer.drain()
                                                
                    if API_MODE==API_MODE_LIST[0]:
                        display_response_stats(writer, tokens_per_second, total_output_tokens, input_tokens, time_to_first_token_seconds)
                        
                    elif API_MODE==API_MODE_LIST[1]:
                         display_response_usage(writer, total_output_tokens, input_tokens, reasoning_tokens)
                    
                    await writer.drain()

                finally:
                    if llm_task is not None:
                        llm_task.cancel()
                   
            if DEBUG:
                print("MODEL:", repr(model))
                print("MODEL INSTANCE:", repr(model_instance_id))
                print("PREVIOUS RESPONSE:", repr(previous_response_id))
            await writer.drain()
            continue    

                
        except Exception as e:
            logging.exception(
                "LM Studio Unexcepted internal error "
                "(ip=%s, model=%s, error_code=%s)",
                client_ip,
                model_instance_id,
                e
            )
            if DEBUG:
                print(e)
            writer.write(
                        "\r\n"
                        "ERROR:\r\n"
                        "Unexpected internal error.\r\n"
                        "See retroai.log for the full error details.\r\n"
            )

        await writer.drain()   
        return model, model_instance_id, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, previous_response_id

async def clear(writer):

    writer.write("\r\n" * 50)
    writer.write(build_welcome())
    await writer.drain()



async def reset(writer, temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning, previous_response_id):
        
        if temperature != 0.7 or max_output_tokens != 4096 or top_p is not None or top_k is not None or min_p is not None or repeat_penalty is not None or show_reasoning is False or previous_response_id is not None:

                temperature = 0.7
                max_output_tokens = 4096
                top_p = None
                top_k = None
                min_p = None
                repeat_penalty = None    
                show_reasoning = True
                previous_response_id = None
                writer.write("\r\nGeneration settings reset to defaults.\r\nConversation history cleared.\r\n")

               
        else:
            writer.write("\r\nSettings are already at their defaults.\r\nNo conversation history to clear.\r\n")

        await writer.drain()
        return temperature, max_output_tokens, top_p, top_k, min_p, repeat_penalty, show_reasoning, previous_response_id        

async def display_current_server_date_and_time(writer):

    writer.write("\r\n" + str(datetime.datetime.now()) + "\r\n")
    await writer.drain()

async def display_help(writer):
        
    writer.write(
        "\r\n"
        "RetroAI Commands\r\n"
        "---------------\r\n"
        "LOAD        - Load an AI model; reset settings and history.\r\n"
        "UNLOAD      - Unload model; reset settings and history.\r\n"
        "CHAT        - Enter AI Chat Mode.\r\n"
        "CONFIG      - Configure AI generation settings.\r\n"
        "LEGACY      - Toggle legacy terminal compatibility mode.\r\n"
        "CLEAR       - Clear the terminal screen.\r\n"
        "RESET       - Reset settings and clear conversation history.\r\n"
        "HELP        - Show this help.\r\n"
        "INFO        - Show RetroAI server information.\r\n"
        "NODES       - Show connected Telnet nodes.\r\n"
        "DATETIME    - Show server date and time.\r\n"
        "EXIT/QUIT   - Disconnect from RetroAI.\r\n"
        "\r\n"
    )
        
    await writer.drain()


async def nodes(reader, writer, legacy_terminal):
   
       if not CONNECTED_NODES:
           writer.write(
               "\r\n"
               "+------------------------------------------------------------------------------+\r\n"
               "|                            RetroAI Nodes                                    |\r\n"
               "+------------------------------------------------------------------------------+\r\n"
               "| No clients currently connected.                                             |\r\n"
               "+------------------------------------------------------------------------------+\r\n"
           )
           await writer.drain()
           return
   
       ip_counts = {}
   
       for node in CONNECTED_NODES.values():
           ip = node["client_ip"]

           ip_counts[ip] = ip_counts.get(ip, 0) + 1
   
       lines = []
   
       lines.append(
           "\r\n"
           "+------------------------------------------------------------------------------+\r\n"
           "|                            RetroAI Nodes                                    |\r\n"
           "+------------------------------------------------------------------------------+\r\n"
           "| Remote Address                    Status                                    |\r\n"
           "+------------------------------------------------------------------------------+\r\n"
       )
   
       for node in CONNECTED_NODES.values():
           address = f'{node["client_ip"]}:{node["client_port"]}'
   
           lines.append(
               f'| {address:<34} {"ONLINE":<40}|\r\n'
           )
   
       lines.append(
           "+------------------------------------------------------------------------------+\r\n"
       )
   
       lines.append(
           f"| Total Connections   : {len(CONNECTED_NODES):<54}|\r\n"
       )
   
       lines.append(
           f"| Unique IP Addresses : {len(ip_counts):<53}|\r\n"
       )
   
       lines.append(
           "+------------------------------------------------------------------------------+\r\n"
       )
   
       lines.append("| Connections by IP:                                                          |\r\n")
   
       for ip, count in ip_counts.items():
           lines.append(
               f"|   {ip:<18} : {count} connection(s){'':<40}|\r\n"
           )
   
       lines.append(
           "+------------------------------------------------------------------------------+\r\n"
       )
   
       text = "".join(lines)
   
       if legacy_terminal:
           await display_legacy_paged_output(reader, writer, text)
       else:
           writer.write(text)
           await writer.drain()

async def stream_page_break(reader, writer):
    """Pause displayed streaming output until one key is pressed."""
    writer.write("\r\n-- More -- Press any key to continue --")
    await writer.drain()

    key = await read_char(reader)
    if not key:
        return False

    writer.write("\r" + (" " * 50) + "\r")
    await writer.drain()
    return True

async def display_legacy_paged_output(reader, writer, text):
    lines = text.splitlines(keepends=True)
    index = 0

    while index < len(lines):

        page = lines[index:index + PAGER_LINES]

        writer.write("".join(page))
        await writer.drain()

        index += len(page)

        if index >= len(lines):
            return True

        if not await legacy_page_break(reader, writer):
            return False

    return True

async def legacy_page_break(reader, writer):
    """Legacy pager: wait for a real ENTER key."""

    writer.write(
        "\r\n-- More -- Press ENTER to continue --"
    )
    await writer.drain()

    while True:
        key = await read_char(reader)

        if not key:
            return False

        # Windows 9x Telnet can leave the LF from CRLF
        # after the command that invoked the pager.
        if key == "\n":
            continue

        # Actual ENTER from the user.
        if key == "\r":
            writer.write("\r\n")
            await writer.drain()
            return True

def welcome_line(text=""):
    text = text[:77]
    return f"| {text:<77}|\r\n"

def allocate_node_id():
    node_id = 1
    
    while node_id in CONNECTED_NODES:
         node_id += 1
    
    return node_id

def build_welcome():
    current_nodes = len(CONNECTED_NODES)
    return (
        "+"
        + "-" * LINE_WIDTH
        + "+\r\n"
        + f"|{TITLE:^{LINE_WIDTH}}|\r\n"
        + "+"
        + "-" * LINE_WIDTH
        + "+\r\n"
        + welcome_line(
            f"Node: {current_nodes:<5}                                   BBS: ONLINE"
        )
        + welcome_line("Welcome to RetroAI Local BBS!")
        + welcome_line("Type HELP for commands.")
        + welcome_line("Type INFO for server information.")
        + welcome_line()
        + welcome_line("Powered by LM Studio | Python | telnetlib3")
        + "+"
        + "-" * LINE_WIDTH
        + "+\r\n"
    )

def api_mode_name():
    if API_MODE == API_MODE_LIST[0]:
        return "LM Studio API"
    elif API_MODE == API_MODE_LIST[1]:
        return "OpenAI-compatible API"
    else:
        return "Unknown API"

async def shell(reader, writer):

    node_id = allocate_node_id()
    
    peer = writer.get_extra_info("peername")

    client_ip = "UNKNOWN"
    client_port = 0

    if peer:
        client_ip = peer[0]
        client_port = peer[1]

    CONNECTED_NODES[node_id] = {
        "node_id": node_id,
        "client_ip": client_ip,
        "client_port": client_port,
        "reader": reader,
        "writer": writer,
    }

    if DEBUG:
        print(
            f"[NODE] CONNECTED "
            f"Node={node_id} "
            f"IP={client_ip} "
            f"Port={client_port}"
        )

    if not ALLOW_UNLIMITED_USERS and len(CONNECTED_NODES) > MAX_USERS:
        writer.write(
            "\r\nRetroAI server is full.\r\n"
            f"Maximum users: {MAX_USERS}.\r\n"
            "Connection refused.\r\n"
        )
        await writer.drain()
        CONNECTED_NODES.pop(node_id, None)   
        writer.close()
        await writer.wait_closed()
        return
    
    MODEL = None
    MODEL_INSTANCE_ID = None
    PREVIOUS_RESPONSE_ID = None

    #Default Config
    TEMPERATURE = 0.7
    MAX_OUTPUT_TOKENS = 4096
    TOP_P = None
    TOP_K = None
    MIN_P = None
    REPEAT_PENALTY = None
    SHOW_REASONING = True    

    LEGACY_TERMINAL = False
    
    SYSTEM_PROMPT = """You are a modern AI assistant communicating through a text-based RetroAI terminal.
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
                - Only answer the user's question."""
    
    writer.write("\r\n")
    writer.write(build_welcome())

    try:
        while True:
    
                writer.write("\r\nRetroAI> ")   

                await writer.drain()

                cmd = ""

                while True:
                    ch = await read_char(reader)

                  

                    if not ch:
                        if DEBUG:
                            print("Client program closed the connection.")
                        return

                    
                    # Safely swallow complex ANSI 
                    if ch == "\x1b":
                        next_char = await read_char(reader)
                        if next_char == "[":
                            while True:
                                seq_char = await read_char(reader)
                                if seq_char.isalpha() or seq_char == "~":
                                    break
                        continue

                   

                    if LEGACY_TERMINAL:
                        if ch == "\n":
                            continue
                                        
                        if ch == "\r":
                            writer.write("\r\n")
                            await writer.drain()
                            break

                        if ch in ("\x08", "\x7f"):  # Backspace or DEL
                                if cmd:
                                    old_length = len(cmd)
                                    cmd = cmd[:-1]
                                    prompt_length = (
                                        len("RetroAI> ")
                                    )
                                    await legacy_erase_input_character(
                                        writer,
                                        old_length,
                                        prompt_length
                                    )
                                continue
                 
                 
                    else:
                        # Universal Enter-Key Handling
                        if ch in ("\r", "\n"):
                            if ch == "\n" and not cmd:
                                continue 
                            writer.write("\r\n")
                            break

                        # Redraw-based Backspace Handling
                        if ch in ("\x08", "\x7f"): 
                            if cmd:
                                old_length = len(cmd)
                                cmd = cmd[:-1]
                                prompt_length = "RetroAI> "
                                await erase_input_character(writer, old_length, cmd, prompt_length)
                            continue


                    # Explicitly wrap before writing the character that would
                    # otherwise land on the terminal boundary. 
                    prompt_str = "RetroAI> "
                    if ((len(prompt_str) + len(cmd)) % TERMINAL_WIDTH == 0 and len(cmd) > 0):
                            writer.write("\r\n")
                        
                    
                    
                    writer.write(ch)   # Echo typed character
                    await writer.drain()
                    cmd += ch

                cmd = cmd.strip()   
               
            
                if not cmd:
                    continue
                    
                elif cmd.upper() == "EXIT" or cmd.upper() == "QUIT":
                    writer.write("\r\nGoodbye!\r\n")
                    break
                
                elif cmd.upper() == "HELP":
                    await display_help(writer)
                    continue

                elif cmd.upper() == "CONFIG":
                    TEMPERATURE, MAX_OUTPUT_TOKENS, TOP_P, TOP_K, MIN_P, REPEAT_PENALTY, SHOW_REASONING = await config_menu(
                        reader,
                        writer,
                        MODEL,
                        MODEL_INSTANCE_ID,
                        TEMPERATURE,
                        MAX_OUTPUT_TOKENS,
                        TOP_P,
                        TOP_K,
                        MIN_P,
                        REPEAT_PENALTY,
                        SHOW_REASONING,
                        LEGACY_TERMINAL
                    )
                    continue
                
                elif cmd.upper() == "LEGACY":
                    LEGACY_TERMINAL = not LEGACY_TERMINAL                    
                    writer.write(
                        "\r\n"
                        f"Legacy Terminal : {'ENABLED' if LEGACY_TERMINAL else 'DISABLED'}\r\n"
                    )
                    await writer.drain()
                    continue    

                elif cmd.upper() == "INFO":
                    await info(reader, writer, MODEL, TEMPERATURE, MAX_OUTPUT_TOKENS, TOP_P, TOP_K, MIN_P, REPEAT_PENALTY, SHOW_REASONING, LEGACY_TERMINAL)
                    continue

                elif cmd.upper() == "LOAD":
                    MODEL, MODEL_INSTANCE_ID, TEMPERATURE, MAX_OUTPUT_TOKENS, TOP_P, TOP_K, MIN_P, REPEAT_PENALTY, PREVIOUS_RESPONSE_ID = await select_an_ai_model(
                            reader,
                            writer,
                            LEGACY_TERMINAL,
                            MODEL,
                            MODEL_INSTANCE_ID,
                            TEMPERATURE,
                            MAX_OUTPUT_TOKENS,
                            TOP_P, 
                            TOP_K, 
                            MIN_P, 
                            REPEAT_PENALTY,
                            PREVIOUS_RESPONSE_ID,
                            client_ip
                    )
                    continue
                    
            
                elif cmd.upper() == "DATETIME":
                    await display_current_server_date_and_time(writer)
                    continue

                elif cmd.upper() == "UNLOAD":
                    MODEL, MODEL_INSTANCE_ID, TEMPERATURE, MAX_OUTPUT_TOKENS, TOP_P, TOP_K, MIN_P, REPEAT_PENALTY,PREVIOUS_RESPONSE_ID = await unload(
                        writer,
                        MODEL,
                        MODEL_INSTANCE_ID,
                        TEMPERATURE,
                        MAX_OUTPUT_TOKENS,
                        TOP_P, 
                        TOP_K, 
                        MIN_P, 
                        REPEAT_PENALTY,
                        PREVIOUS_RESPONSE_ID
                    )
                    continue
                    
                elif cmd.upper() == "CHAT":
                    MODEL, MODEL_INSTANCE_ID, TEMPERATURE, MAX_OUTPUT_TOKENS, TOP_P, TOP_K, MIN_P, REPEAT_PENALTY, PREVIOUS_RESPONSE_ID = await chat(
                        reader,
                        writer,
                        MODEL,
                        MODEL_INSTANCE_ID,
                        SYSTEM_PROMPT,
                        TEMPERATURE,
                        MAX_OUTPUT_TOKENS,
                        TOP_P, 
                        TOP_K, 
                        MIN_P,
                        REPEAT_PENALTY,
                        PREVIOUS_RESPONSE_ID,
                        SHOW_REASONING,
                        LEGACY_TERMINAL,
                        client_ip

                    ) 
                    
                    continue
                    
                elif cmd.upper() == "NODES":
                    await nodes(reader, writer, LEGACY_TERMINAL)
                    continue

                elif cmd.upper() == "CLEAR":
                    await clear(writer)        
                    continue

                elif cmd.upper() == "RESET":
                    TEMPERATURE, MAX_OUTPUT_TOKENS, TOP_P, TOP_K, MIN_P, REPEAT_PENALTY, SHOW_REASONING, PREVIOUS_RESPONSE_ID = await reset(
                        writer,
                        TEMPERATURE,
                        MAX_OUTPUT_TOKENS,
                        TOP_P, 
                        TOP_K, 
                        MIN_P,
                        REPEAT_PENALTY,
                        SHOW_REASONING,
                        PREVIOUS_RESPONSE_ID

                    ) 
                    continue

                else:
                    writer.write("\r\nInvalid command.\r\nType HELP for a list of available commands.\r\n")
                    await writer.drain()
                    continue
    
    except asyncio.CancelledError:
        logging.exception(
             "Client connection cancelled (ip=%s)",
             client_ip
        )
        CONNECTED_NODES.pop(node_id, None)

        if DEBUG:
            print(f"[NODE {node_id}] CANCELLED")
        raise
    
    except Exception as e:
        logging.exception(
               "Client unknown error (ip=%s)",
               client_ip
        )
        CONNECTED_NODES.pop(node_id, None)

        if DEBUG:
            print(
                f"[NODE {node_id}] ERROR: "
                f"{type(e).__name__}: {e}"
            )
    finally:
        if MODEL_INSTANCE_ID:
              try:
                  await asyncio.to_thread(
                      unload_model,
                      MODEL_INSTANCE_ID
                  )
              except Exception:
                  logging.exception("Failed to unload model on disconnect")

        CONNECTED_NODES.pop(node_id, None)
        if DEBUG:
            print(
                f"[NODE] DISCONNECTED "
                f"Node={node_id} "
                f"{client_ip}:{client_port}"
            )

        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass



class FixHelpFormatter(argparse.RawDescriptionHelpFormatter):
    def __init__(self, prog):
        super().__init__(
            prog,
            indent_increment=2,
            max_help_position=32,
            width=80
        )


async def main():

    global LM_HOST, LM_PORT, TELNET_PORT, API_MODE, LM_API_KEY, ALLOW_UNLIMITED_USERS, DEBUG           

    parser = argparse.ArgumentParser(
        usage="server.py [OPTIONS]",
        description="RetroAI Local BBS with LM Studio over Telnet.",
        formatter_class=FixHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python server.py\n"
            "  python server.py --debug\n"
            "  python server.py --lm-host 192.168.1.50\n"
            "  python server.py --lm-host 192.168.1.50 --lm-port 1234\n"
            "  python server.py --api-mode openai_compatible_api\n"
            "  python server.py --encoding utf-8\n"
            "  python server.py --lm-host 192.168.1.50 --api-key YOUR_API_KEY\n"
            "  python server.py --allow-unlimited-users\n"
            "  python server.py --api-mode openai_compatible_api \\\n"
            "      --allow-unlimited-users\n"
            "  python server.py --encoding utf-8 \\\n"
            "      --allow-unlimited-users\n"
            "  python server.py --lm-host 192.168.1.50 \\\n"
            "      --lm-port 1234 --telnet-port 2323 \\\n"
            "      --api-mode openai_compatible_api \\\n"
            "      --encoding utf-8 \\\n"
            "      --api-key YOUR_API_KEY\n"
        )
    )

  
    parser.add_argument(
            "--debug",
            action="store_true",
            help="Debug output and raw JSON."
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
        "--telnet-port",
        type=int,
        default=DEFAULT_TELNET_PORT,
        help="Telnet port (default: 23)"

    )

    parser.add_argument(
        "--api-mode",
        choices=API_MODE_LIST,
        default=API_MODE_LIST[0],
        metavar="MODE",
        help="API mode (default: lmstudio_api)"
    )


    parser.add_argument(
        "--api-key",
        default="",
        help="Optional LM Studio API key."
    )

    parser.add_argument(
        "--allow-unlimited-users",
        action="store_true",
        help="Allow unlimited Telnet users (default: maximum 10)"
    )

    parser.add_argument(
        "--encoding",
        choices=["ascii", "utf-8"],
        default="ascii",
        metavar="encoding",
        help="Text encoding (default: ascii)"
    )
 
    
    args = parser.parse_args()

    parts = args.lm_host.split(".")

    if len(parts) != 4:
        parser.error("--lm-host must be a valid IPv4 address")
    
    for part in parts:
        try:
            value = int(part)
        except ValueError:
            parser.error("--lm-host must be a valid IPv4 address")
    
        if value < 0 or value > 255:
            parser.error("--lm-host must be a valid IPv4 address")

    DEBUG = args.debug
    LM_HOST = args.lm_host
    LM_PORT = args.lm_port
    TELNET_PORT = args.telnet_port
    API_MODE = args.api_mode
    LM_API_KEY = args.api_key
    ALLOW_UNLIMITED_USERS = args.allow_unlimited_users
    encoding = args.encoding 



    if not (1 <= args.lm_port <= 65535):
        parser.error("--lm-port must be between 1 and 65535")

    if not (1 <= args.telnet_port <= 65535):
        parser.error("--telnet-port must be between 1 and 65535")
    

    configure_lm_server(args.lm_host, args.lm_port, args.api_key)

    try:
           
        server = await telnetlib3.create_server(
            host="0.0.0.0",
            port=TELNET_PORT,
            shell=shell,
            timeout=False,
            encoding=encoding,
            encoding_errors="ignore",
            
        )
    
    except OSError as e:
        if e.errno in (errno.EADDRINUSE, 10048): #Non Linux OS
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
        if e.errno == errno.EACCES: #Linux
            print()
            print("ERROR: Unable to start the RetroAI Telnet server.")
            print(f"Permission denied for port {TELNET_PORT}.")
            print("On Linux, ports below 1024 need special permission.")
            print()
            print("Choose a higher port with --telnet-port, for example:")
            print("  python server.py --telnet-port 2323")
            print()
            print("RetroAI stopped.")
            return
        raise
    
    print(f"\nRetroAI v{VERSION}")
    print(f"Author: {AUTHOR}")
    print(f"{COPYRIGHT_YEAR_AUTHOR}")
    print("Licensed under the GNU General Public License v3")
    
    print(f"\nGitHub Author Profile : {GITHUB_AUTHOR_PROFILE}")
    print(f"GitHub Project        : {GITHUB_PROJECT}")
    
    print(f"\nRetroAI Telnet Server: 0.0.0.0:{TELNET_PORT}")
    
    if LM_HOST == "127.0.0.1":
        display_lm_host = "0.0.0.0"
    else:
        display_lm_host = LM_HOST
    
    print(f"LM Studio API Server: {display_lm_host}:{LM_PORT}")
    print(
        f"\nLM Studio API Key: "
        f"{'Configured' if LM_API_KEY else 'Not Configured (Optional)'}"
    )
    
    print(
        "\nNetwork Note:"
        "\nIf LM Studio is on another computer, make sure its Local Server "
        "accepts LAN connections and the firewall allows the LM Studio API port."
        "\nAlso make sure the firewall allows the RetroAI Telnet port."
        "\n\nIf LM Studio requires an API key, provide the matching key with --api-key."
    )
    
    print(f"\nRetroAI Telnet Server: RUNNING")
    if API_MODE == API_MODE_LIST[0]:
        print("API Mode: LM Studio API")
    elif API_MODE == API_MODE_LIST[1]:
        print("API Mode: OpenAI-compatible API")

    print(f"Encoding: {encoding}")
    
    if ALLOW_UNLIMITED_USERS:
        print("User Limit: Unlimited users")
    else:
        print(f"User Limit: Maximum {MAX_USERS} users")
    
    print("API Key Authentication: Optional")
    if DEBUG:
        print("\nDebug: Enabled")
    
    print("Never expose the API key in shared command histories or logs.")
  
    await server.wait_closed()



if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nRetroAI stopped.")

