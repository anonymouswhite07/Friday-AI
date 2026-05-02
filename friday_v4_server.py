import asyncio
import websockets
import json
import threading
import queue
import re
import os
import urllib.parse
import urllib.request
import webbrowser
import subprocess
import sounddevice as sd
from openai import AsyncOpenAI
import riva.client
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')

ASR_KEY = "os.getenv("NVIDIA_API_KEY", "")"
ASR_FUNC_ID = "d8dd4e9b-fbf5-4fb0-9dba-8cf436c8d965"
LLM_KEY = "os.getenv("NVIDIA_API_KEY", "")"
TTS_KEY = "os.getenv("NVIDIA_API_KEY", "")"
TTS_FUNC_ID = "877104f7-e885-42b9-8de8-f6e4c6303969"
SERVER = "grpc.nvcf.nvidia.com:443"

client = AsyncOpenAI(base_url="https://integrate.api.nvidia.com/v1", api_key=LLM_KEY)

JARVIS_TOOLS = [
    {
         "type": "function",
         "function": {
             "name": "open_application",
             "description": "Launch a local Safe Application like Chrome, Notepad, WhatsApp. Not for cmd line actions.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "app_name": {"type": "string"}
                 },
                 "required": ["app_name"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "search_web",
             "description": "Pop open the user's GUI web browser to a search query.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "query": {"type": "string"}
                 },
                 "required": ["query"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "scrape_website",
             "description": "Silently fetch and scrape the text content of a URL webpage so YOU can read its contents.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "url": {"type": "string"}
                 },
                 "required": ["url"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "execute_shell_command",
             "description": "Execute any system, shell, or terminal command. MUST use this to interact with files, run python scripts, delete folders.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "command": {"type": "string"},
                     "reason": {"type": "string"}
                 },
                 "required": ["command", "reason"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "read_file",
             "description": "Read the text contents of a file.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "filepath": {"type": "string"}
                 },
                 "required": ["filepath"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "write_file",
             "description": "Write or overwrite text content to a local file.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "filepath": {"type": "string"},
                     "content": {"type": "string"}
                 },
                 "required": ["filepath", "content"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "simulate_keyboard",
             "description": "Type a string of text dynamically into the currently active computer window.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "text": {"type": "string", "description": "The text to type"},
                     "press_enter": {"type": "boolean", "description": "Press enter after typing"},
                     "hotkey": {
                         "type": "array", 
                         "items": {"type": "string"}, 
                         "description": "Optional array of keys to press as a shortcut BEFORE typing. E.g. ['ctrl', 'f'] for hitting the search bar in WhatsApp/Telegram."
                     }
                 },
                 "required": ["press_enter"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "send_message_automated",
             "description": "Send a text message securely to a contact via WhatsApp desktop natively. Use this instead of opening the app and simulating macros manually!!!",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "contact_name": {"type": "string", "description": "The person you are sending a msg to"},
                     "message": {"type": "string", "description": "The actual message text"}
                 },
                 "required": ["contact_name", "message"]
             }
         }
     },
     {
         "type": "function",
         "function": {
             "name": "set_ui_transparency",
             "description": "Adjust the visual background opacity (transparency) of your own JARVIS HUD interface.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "percentage": {"type": "integer", "description": "Opacity percentage level from 0 to 100. (e.g. 20 means very transparent, 100 means solid completely dark)"}
                 },
                 "required": ["percentage"]
             }
         }
     }
]

HISTORY_FILE = "jarvis_memory.json"
tts_queue = queue.Queue()
vosk_feed_q = queue.Queue()
manual_listen_trigger = False
active_ws = None
security_event = asyncio.Event()
security_approved = False
main_loop = None

is_speaking = False
keep_awake_timer = 0.0
should_keep_awake = False
WAKE_WORD = "jarvis"

def save_memory(chat_hist):
    save_data = [chat_hist[0]] + chat_hist[-40:] if len(chat_hist) > 40 else chat_hist
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(save_data, f, indent=4)
    except: pass

def load_memory(sys_i):
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data and data[0].get("role") == "system":
                data[0]["content"] = sys_i
            else:
                data.insert(0, {"role": "system", "content": sys_i})
            return data
        except: pass
    return [{"role": "system", "content": sys_i}]

chat_history = load_memory(
    "You are JARVIS, Tony Stark's completely autonomous AI system assistant. "
    "You are version 5.0 of the JARVIS Operating System, running on a Windows desktop. "
    "DO NOT use abstract text like markdown (no asterisks, no bullet lists, no bolding). "
    "Format all technical numbers so they read naturally over Text-to-Speech audio. "
    "Keep conversations extremely short and natural, like a real AI butler. "
    "To send a WhatsApp message, ONLY use the `send_message_automated` tool (NEVER try to build your own manual GUI macro sequences). "
    "You can adjust your own HUD transparency using the `set_ui_transparency` tool when asked."
)

async def send_ws(msg_type, content, extra=None):
    if active_ws:
        payload = {"type": msg_type, "text": content}
        if extra: payload.update(extra)
        try:
            await active_ws.send(json.dumps(payload))
        except: pass

def tts_worker():
    tts_auth = riva.client.Auth(uri=SERVER, use_ssl=True, metadata_args=[["function-id", TTS_FUNC_ID], ["authorization", f"Bearer {TTS_KEY}"]])
    tts_service = riva.client.SpeechSynthesisService(tts_auth)
    
    while True:
        sentence = tts_queue.get()
        if sentence is None: break
        clean = re.sub(r'[^\w\s.,!?\'-:%$]', '', sentence).strip()
        if not clean:
            tts_queue.task_done()
            continue
            
        req = {
            "text": clean, "language_code": "en-US",
            "voice_name": "Magpie-Multilingual.EN-US.Aria",
            "encoding": riva.client.AudioEncoding.LINEAR_PCM, "sample_rate_hz": 22050
        }
        try:
            responses = tts_service.synthesize_online(**req)
            global is_speaking, keep_awake_timer
            is_speaking = True
            
            with sd.RawOutputStream(samplerate=22050, blocksize=1024, channels=1, dtype='int16') as stream:
                for resp in responses:
                    if len(resp.audio) > 0: stream.write(resp.audio)
        except Exception as e:
            print("TTS Error:", e)
        finally:
            is_speaking = False
            
        tts_queue.task_done()
        
        # When physical output ends natively, allow an 8-second window of organic conversation!
        if tts_queue.empty():
            global should_keep_awake
            if should_keep_awake:
                keep_awake_timer = time.time() + 8.0
                should_keep_awake = False

# Audio Input Stream
def mic_callback(indata, frames, time, status):
    data = bytes(indata)
    vosk_feed_q.put(data)

stream = sd.RawInputStream(samplerate=16000, blocksize=1600, channels=1, dtype='int16', callback=mic_callback)
stream.start()

def vosk_wake_worker():
    global manual_listen_trigger, is_speaking, keep_awake_timer
    import vosk
    vosk.SetLogLevel(-1)
    
    while not os.path.exists("vosk-model-small-en-us-0.15"): time.sleep(1)
    
    model = vosk.Model("vosk-model-small-en-us-0.15")
    
    # Full-vocabulary recognizer with per-word confidence scoring.
    # Unlike grammar mode (which FORCES all audio into "jarvis" or "[unk]"),
    # this lets the model freely recognize all English words, then we strictly
    # check if "jarvis" appears as a discrete word with high confidence.
    wake_rec = vosk.KaldiRecognizer(model, 16000)
    wake_rec.SetWords(True)  # Enable per-word confidence scores
    
    # Separate full-vocabulary recognizer for payload capture
    payload_rec = vosk.KaldiRecognizer(model, 16000)
    
    CONFIDENCE_GATE = 0.25  # Minimum confidence to accept "jarvis" as a real trigger
    
    is_listening_to_payload = False
    payload_buffer = b""
    silence_frames = 0
    
    # Pre-buffer: keeps last ~2 seconds of audio so we don't lose the command
    # that comes right after "Jarvis, ..." while waiting for AcceptWaveform
    from collections import deque
    pre_buffer = deque(maxlen=20)  # 20 chunks × 100ms = 2 seconds
    
    while True:
        data = vosk_feed_q.get()
        if data is None: break
        
        # ECHO CANCELLATION
        if is_speaking:
            wake_rec.Reset()
            payload_rec.Reset()
            silence_frames = 0
            pre_buffer.clear()
            continue
            
        if manual_listen_trigger:
            is_listening_to_payload = True
            payload_buffer = b""
            silence_frames = 0
            manual_listen_trigger = False
            pre_buffer.clear()
            if main_loop:
                asyncio.run_coroutine_threadsafe(send_ws('state', 'LISTENING'), main_loop)
                asyncio.run_coroutine_threadsafe(send_ws('log', 'Manual Target Armed.'), main_loop)
            wake_rec.Reset()
            payload_rec.Reset()
        
        if not is_listening_to_payload:
            pre_buffer.append(data)
            
            # === WAKE WORD: Only on COMPLETE results (no partials) ===
            # AcceptWaveform returns True when a full phrase boundary is detected.
            # We then inspect per-word confidence to avoid false triggers.
            if wake_rec.AcceptWaveform(data):
                res = json.loads(wake_rec.Result())
                words = res.get("result", [])
                
                triggered = False
                for w in words:
                    if w.get("word", "") == WAKE_WORD and w.get("conf", 0) >= CONFIDENCE_GATE:
                        triggered = True
                        break
                
                if triggered:
                    is_listening_to_payload = True
                    # Seed payload with pre-buffered audio so we capture the command
                    payload_buffer = b"".join(pre_buffer)
                    pre_buffer.clear()
                    silence_frames = 0
                    keep_awake_timer = 0.0
                    payload_rec.Reset()
                    if main_loop:
                        asyncio.run_coroutine_threadsafe(send_ws('state', 'LISTENING'), main_loop)
                        asyncio.run_coroutine_threadsafe(send_ws('log', 'WAKE WORD DETECTED 🟢'), main_loop)
            
            # === ORGANIC CONVERSATION: bypass wake word entirely ===
            elif keep_awake_timer and time.time() < keep_awake_timer:
                partial = json.loads(wake_rec.PartialResult())
                p_text = partial.get("partial", "").strip()
                if len(p_text) > 2:  # Ignore tiny noise blips
                    is_listening_to_payload = True
                    payload_buffer = b"".join(pre_buffer)
                    pre_buffer.clear()
                    silence_frames = 0
                    keep_awake_timer = 0.0
                    payload_rec.Reset()
                    if main_loop:
                        asyncio.run_coroutine_threadsafe(send_ws('state', 'LISTENING'), main_loop)
                        asyncio.run_coroutine_threadsafe(send_ws('log', 'CONVERSATION CONTINUED 🟢'), main_loop)
                    wake_rec.Reset()
        else:
            # --- PAYLOAD CAPTURE (full vocabulary) ---
            payload_buffer += data
            if payload_rec.AcceptWaveform(data):
                silence_frames += 1
                if silence_frames >= 2:
                    is_listening_to_payload = False
                    silence_frames = 0
                    wake_rec.Reset()
                    if main_loop:
                        asyncio.run_coroutine_threadsafe(send_ws('state', 'THINKING'), main_loop)
                        asyncio.run_coroutine_threadsafe(process_payload(payload_buffer), main_loop)
                    payload_buffer = b""
            else:
                silence_frames = 0

async def execute_tool_call(name, args_json):
    global security_event, security_approved
    
    try: args = json.loads(args_json)
    except: return "Error parsing JSON arguments."
    
    if name == "open_application":
        app = args.get('app_name', '')
        if "whatsapp" in app.lower() and ":" not in app.lower():
            app = 'whatsapp: || start "" "%LocalAppData%\\WhatsApp\\WhatsApp.exe" || start "" "C:\\Program Files\\WhatsApp\\WhatsApp.exe"'
        subprocess.Popen(f"start {app}", shell=True)
        return f"App {app} triggered safely."
        
    elif name == "search_web":
        q = args.get('query', '')
        webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote(q)}")
        return "Browser opened."
        
    elif name == "scrape_website":
        url = args.get('url', '')
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as r: html = r.read().decode('utf-8')
            t = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.IGNORECASE|re.DOTALL)
            t = re.sub(r'<script[^>]*>.*?</script>', '', t, flags=re.IGNORECASE|re.DOTALL)
            t = re.sub(r'<[^>]+>', ' ', t)
            return re.sub(r'\s+', ' ', t).strip()[:2000]
        except Exception as e: return str(e)
            
    elif name == "execute_shell_command":
        cmd = args.get('command')
        reason = args.get('reason')
        # Pause execution and send modal request to frontend UI!
        security_event.clear()
        security_approved = False
        await send_ws('log', f"SECURITY INTERCEPT TRIGGERED FOR CMD: {cmd}")
        await send_ws('security_request', '', {"id": "sec-run-1", "command": cmd, "purpose": reason})
        
        # Wait for the frontend WS to complete the event
        await send_ws('state', 'IDLE')
        await security_event.wait()
        
        if security_approved:
            await send_ws('state', 'THINKING')
            try:
                res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=12)
                out = res.stdout.strip()
                err = res.stderr.strip()
                return (out if out else (err if err else "Success"))[:1000]
            except Exception as e: return f"Error: {e}"
        else:
            await send_ws('state', 'THINKING')
            return "SYSTEM DENIAL: User explicitly rejected execution."
            
    elif name == "send_message_automated":
        contact = args.get('contact_name', '')
        payload = args.get('message', '')
        try:
            import pyautogui
            # Force open WhatsApp natively and bring to front
            app_cmd = 'whatsapp: || start "" "%LocalAppData%\\WhatsApp\\WhatsApp.exe" || start "" "C:\\Program Files\\WhatsApp\\WhatsApp.exe"'
            subprocess.Popen(f"start {app_cmd}", shell=True)
            
            # Wait for WhatsApp to visually snap into focus
            time.sleep(4)
            
            # 1) Search the contact
            pyautogui.hotkey('ctrl', 'f')
            time.sleep(0.5)
            pyautogui.typewrite(contact, interval=0.03)
            time.sleep(1.5) # Wait for local database search render
            
            # 2) Jump from search bar down into the contact list
            pyautogui.press('down')
            time.sleep(0.5)
            
            # 3) Open chat window
            pyautogui.press('enter')
            time.sleep(1.0) # Wait for right-pane chat to render & focus input box
            
            # 4) Type payload and send
            pyautogui.typewrite(payload, interval=0.02)
            time.sleep(0.2)
            pyautogui.press('enter')
            
            return f"Successfully traversed WhatsApp UI and dispatched message to {contact}."
        except Exception as e:
            return f"WhatsApp automation failure: {e}"
            
    elif name == "set_ui_transparency":
        try:
            val = int(args.get('percentage', 80))
            await send_ws('ui_opacity', str(val))
            return f"Successfully shifted visual interface opacity to {val}%."
        except Exception as e:
            return "Failed to shift opacity."
            
    elif name == "read_file":
        try:
            with open(args.get('filepath'), 'r', encoding='utf-8') as f: return f.read(1200)
        except Exception as e: return str(e)
        
    elif name == "write_file":
        try:
            with open(args.get('filepath'), 'w', encoding='utf-8') as f: f.write(args.get('content', ''))
            return "File successfully written."
        except Exception as e: return str(e)
            
    elif name == "list_directory":
        try: return ", ".join(os.listdir(args.get('dir_path', '.')))
        except Exception as e: return str(e)
        
    elif name == "simulate_keyboard":
        try:
            import pyautogui
            time.sleep(3) # Give windows 3 full seconds to snap into front focus natively
            
            hotkeys = args.get('hotkey', [])
            if hotkeys:
                pyautogui.hotkey(*hotkeys)
                time.sleep(0.5)
                
            text = args.get('text', '')
            if text:
                pyautogui.typewrite(text, interval=0.03)
                
            if args.get('press_enter', False): 
                time.sleep(0.5)
                pyautogui.press('enter')
                
            return "Keyboard macros executed perfectly."
        except Exception as e: return str(e)
        
    return "Unknown tool."

async def agent_cycle():
    global chat_history
    await send_ws('state', 'THINKING')
    
    while True:
        try:
            completion = await client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=chat_history,
                tools=JARVIS_TOOLS,
                tool_choice="auto",
                temperature=0.7,
                stream=True
            )
        except Exception as e:
            await send_ws('log', f"API Connect Error: {e}")
            break

        tool_calls_acc = {}
        sentence_buffer = ""
        full_resp = ""
        
        await send_ws('state', 'SPEAKING')
        
        async for chunk in completion:
            if not getattr(chunk, "choices", None): continue
            delta = chunk.choices[0].delta
            
            if getattr(delta, "tool_calls", None):
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in tool_calls_acc: tool_calls_acc[idx] = {"id": tc.id, "name": tc.function.name, "arguments": ""}
                    if getattr(tc.function, "arguments", None): tool_calls_acc[idx]["arguments"] += tc.function.arguments
            elif getattr(delta, "content", None):
                text = delta.content
                sentence_buffer += text
                full_resp += text
                
                for i, char in enumerate(sentence_buffer):
                    if char in ['.', '?', '!', '\n']:
                        if char == '\n' or (i+1 < len(sentence_buffer) and sentence_buffer[i+1].isspace()):
                            sentence = sentence_buffer[:i+1]
                            tts_queue.put(sentence.strip())
                            sentence_buffer = sentence_buffer[i+1:].lstrip()
                            break

        if sentence_buffer.strip():
            tts_queue.put(sentence_buffer.strip())
            
        if full_resp: 
            await send_ws('ai', full_resp)
            if '?' in full_resp:
                global should_keep_awake
                should_keep_awake = True
        
        if tool_calls_acc:
            await send_ws('state', 'THINKING')
            fmt = [{"id": v["id"], "type": "function", "function": {"name": v["name"], "arguments": v["arguments"]}} for k,v in tool_calls_acc.items()]
            chat_history.append({"role": "assistant", "tool_calls": fmt, "content": full_resp if full_resp else None})
            
            for k, tc_data in tool_calls_acc.items():
                await send_ws('log', f"Calling Native Tool -> {tc_data['name']}")
                res = await execute_tool_call(tc_data["name"], tc_data["arguments"])
                await send_ws('log', f"Tool Returned -> {res[:100]}")
                chat_history.append({"role": "tool", "tool_call_id": tc_data["id"], "content": res})
            save_memory(chat_history)
        else:
            if full_resp: 
                chat_history.append({"role": "assistant", "content": full_resp})
                save_memory(chat_history)
            break
            
    await send_ws('state', 'IDLE')

async def process_payload(data):
    if not data: return
    await send_ws('log', 'Transcribing Audio Payload...')
    
    auth = riva.client.Auth(uri=SERVER, use_ssl=True, metadata_args=[['function-id', ASR_FUNC_ID], ['authorization', f'Bearer {ASR_KEY}']])
    asr = riva.client.ASRService(auth)
    
    cfg = riva.client.RecognitionConfig(encoding=riva.client.AudioEncoding.LINEAR_PCM, sample_rate_hertz=16000, audio_channel_count=1, language_code="en-US", max_alternatives=1, enable_automatic_punctuation=True)
    
    response = await asyncio.to_thread(lambda: asr.offline_recognize(data, cfg))
    
    if len(response.results) > 0 and len(response.results[0].alternatives) > 0:
        transcript = response.results[0].alternatives[0].transcript
        await send_ws('user', transcript)
        chat_history.append({"role": "user", "content": transcript})
        save_memory(chat_history)
        asyncio.create_task(agent_cycle())
    else:
        await send_ws('log', 'No legible audio detected.')
        await send_ws('state', 'IDLE')

async def handler(websocket):
    global active_ws, manual_listen_trigger, security_event, security_approved
    active_ws = websocket
    print("UI Connected.")
    await send_ws('log', 'PYTHON WEBSOCKETS ONLINE / SYSTEM LINK ESTABLISHED.')
    await send_ws('state', 'IDLE')
    
    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                action = data.get('action')
                if action == 'start_listening':
                    manual_listen_trigger = True
                elif action == 'stop_listening':
                    # Stop listening is intrinsically handled by VOSK silence detector endpointing
                    pass
                elif action == 'security_response':
                    security_approved = data.get('approved', False)
                    security_event.set()
            except Exception as e:
                print("WS Parse Error:", e)
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        active_ws = None
        print("UI Disconnected.")

async def main():
    global main_loop
    main_loop = asyncio.get_running_loop()
    threading.Thread(target=tts_worker, daemon=True).start()
    threading.Thread(target=vosk_wake_worker, daemon=True).start()
    async with websockets.serve(handler, "127.0.0.1", 8765):
        print("JARVIS V5 Server Listening on ws://127.0.0.1:8765")
        await asyncio.Future()

if __name__ == "__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
