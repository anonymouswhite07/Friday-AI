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
from dotenv import load_dotenv

load_dotenv()

ASR_KEY = os.getenv("ASR_KEY", "")
ASR_FUNC_ID = "d8dd4e9b-fbf5-4fb0-9dba-8cf436c8d965"
LLM_KEY = os.getenv("LLM_KEY", "")
TTS_KEY = os.getenv("TTS_KEY", "")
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
     },
     {
         "type": "function",
         "function": {
             "name": "delegate_coder_agent",
             "description": "Summon the 405B Heavyweight Coder Agent to write complex scripts, fix code, or solve difficult programming problems. It writes code directly based on your prompt.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "coding_task": {"type": "string", "description": "The exact full request for the coder agent"}
                 },
                 "required": ["coding_task"]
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
is_awaiting_security_approval = False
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
    
    while not os.path.exists("vosk-model-en-us-0.22-lgraph"): time.sleep(1)
    
    model = vosk.Model("vosk-model-en-us-0.22-lgraph")
    
    # Use a grammar-restricted recognizer with confidence "buckets".
    # This highly restricts Vosk to only a few known phonetic paths, drastically improving wake word 
    # Accuracy for "jarvis" while mapping background noises to [unk] or other bucket words.
    grammar = '["jarvis", "garbage", "harvest", "service", "nervous", "siri", "alexa", "computer", "hey", "hello", "stop", "the", "a", "[unk]"]'
    wake_rec = vosk.KaldiRecognizer(model, 16000, grammar)
    
    # Security confirmation recognizer (extremely restricted for high accuracy)
    security_grammar = '["yes", "no", "proceed", "authorize", "grant", "execute", "deny", "stop", "cancel", "don\'t", "abort", "go ahead", "[unk]"]'
    security_rec = vosk.KaldiRecognizer(model, 16000, security_grammar)
    
    # Separate recognizer for payload (command after wake word)
    payload_rec = vosk.KaldiRecognizer(model, 16000)
    
    is_listening_to_payload = False
    payload_buffer = b""
    silence_frames = 0
    last_partial = ""
    last_partial_change_time = 0
    
    # Pre-buffer: keeps last ~2s of audio so we capture command spoken right after "Jarvis"
    from collections import deque
    pre_buffer = deque(maxlen=20)
    
    print(f"[WAKE] Engine loaded. Listening for '{WAKE_WORD}'...")
    
    while True:
        data = vosk_feed_q.get()
        if data is None: break
        
        # Apply strict software gain (3x) because default laptop array mics or distant headsets
        # often record at <5% amplitude which Vosk completely fails to transcribe correctly.
        import struct
        samples = struct.unpack(f"<{len(data)//2}h", data)
        boosted = [max(-32768, min(32767, int(s * 3.0))) for s in samples]
        data = struct.pack(f"<{len(boosted)}h", *boosted)
        
        # ECHO CANCELLATION — mute mic while JARVIS speaks
        if is_speaking:
            wake_rec.Reset()
            payload_rec.Reset()
            if 'security_rec' in locals(): security_rec.Reset()
            silence_frames = 0
            pre_buffer.clear()
            last_partial = ""
            last_partial_change_time = 0
            continue
            
        if manual_listen_trigger:
            is_listening_to_payload = True
            payload_buffer = b""
            silence_frames = 0
            manual_listen_trigger = False
            pre_buffer.clear()
            last_partial = ""
            last_partial_change_time = time.time()
            if main_loop:
                asyncio.run_coroutine_threadsafe(send_ws('state', 'LISTENING'), main_loop)
                asyncio.run_coroutine_threadsafe(send_ws('log', 'Manual Target Armed.'), main_loop)
            wake_rec.Reset()
            payload_rec.Reset()
            if 'security_rec' in locals(): security_rec.Reset()
        
        # --- VOICE SECURITY AUTHORIZATION ---
        global is_awaiting_security_approval, security_approved, security_event
        if is_awaiting_security_approval:
            if security_rec.AcceptWaveform(data):
                res = json.loads(security_rec.Result())
                text = res.get("text", "").lower().strip()
                
                approve_words = ["yes", "proceed", "authorize", "grant", "execute", "go ahead"]
                deny_words = ["no", "deny", "stop", "cancel", "don't", "abort"]
                
                if any(w in text for w in approve_words):
                    print(f"[SECURITY] Voice Authorization GRANTED: '{text}'")
                    security_approved = True
                    is_awaiting_security_approval = False
                    security_event.set()
                    if main_loop: asyncio.run_coroutine_threadsafe(send_ws('log', f"Voice Authorization GRANTED: {text} 🟢"), main_loop)
                    security_rec.Reset()
                    continue
                elif any(w in text for w in deny_words):
                    print(f"[SECURITY] Voice Authorization DENIED: '{text}'")
                    security_approved = False
                    is_awaiting_security_approval = False
                    security_event.set()
                    if main_loop: asyncio.run_coroutine_threadsafe(send_ws('log', f"Voice Authorization DENIED: {text} 🔴"), main_loop)
                    security_rec.Reset()
                    continue

        if not is_listening_to_payload:
            pre_buffer.append(data)
            
            # Feed audio to recognizer
            if wake_rec.AcceptWaveform(data):
                # Complete result — check for wake word
                res = json.loads(wake_rec.Result())
                text = res.get("text", "").lower().strip()
                if text:
                    print(f"[WAKE] Heard: '{text}'")
                
                if WAKE_WORD in text.split():
                    print(f"[WAKE] >>> TRIGGERED on complete result!")
                    is_listening_to_payload = True
                    payload_buffer = b"".join(pre_buffer)
                    pre_buffer.clear()
                    silence_frames = 0
                    keep_awake_timer = 0.0
                    last_partial = ""
                    last_partial_change_time = time.time()
                    payload_rec.Reset()
                    if main_loop:
                        asyncio.run_coroutine_threadsafe(send_ws('state', 'LISTENING'), main_loop)
                        asyncio.run_coroutine_threadsafe(send_ws('log', 'WAKE WORD DETECTED 🟢'), main_loop)
                else:
                    last_partial = ""  # Reset partial tracker after complete result
            else:
                # Partial result — instant mid-sentence detection (Siri-style)
                partial = json.loads(wake_rec.PartialResult())
                p_text = partial.get("partial", "").lower().strip()
                
                if p_text and p_text != last_partial:
                    last_partial = p_text
                    
                    # Strict word-boundary check: "jarvis" must be an exact standalone word
                    if WAKE_WORD in p_text.split():
                        print(f"[WAKE] >>> TRIGGERED on partial: '{p_text}'")
                        is_listening_to_payload = True
                        payload_buffer = b"".join(pre_buffer)
                        pre_buffer.clear()
                        silence_frames = 0
                        keep_awake_timer = 0.0
                        last_partial = ""
                        last_partial_change_time = time.time()
                        payload_rec.Reset()
                        if main_loop:
                            asyncio.run_coroutine_threadsafe(send_ws('state', 'LISTENING'), main_loop)
                            asyncio.run_coroutine_threadsafe(send_ws('log', 'WAKE WORD DETECTED 🟢'), main_loop)
                        wake_rec.Reset()
                    
                    # Organic conversation — no wake word needed if JARVIS asked a question
                    elif keep_awake_timer and time.time() < keep_awake_timer and len(p_text) > 2:
                        print(f"[WAKE] >>> Conversation continued: '{p_text}'")
                        is_listening_to_payload = True
                        payload_buffer = b"".join(pre_buffer)
                        pre_buffer.clear()
                        silence_frames = 0
                        keep_awake_timer = 0.0
                        last_partial = ""
                        last_partial_change_time = time.time()
                        payload_rec.Reset()
                        if main_loop:
                            asyncio.run_coroutine_threadsafe(send_ws('state', 'LISTENING'), main_loop)
                            asyncio.run_coroutine_threadsafe(send_ws('log', 'CONVERSATION CONTINUED 🟢'), main_loop)
                        wake_rec.Reset()
        else:
            # --- PAYLOAD CAPTURE ---
            payload_buffer += data
            
            # Use dynamic VAD rather than long Kaldi trailing silence buffer
            payload_rec.AcceptWaveform(data)
            partial = json.loads(payload_rec.PartialResult())
            p_text = partial.get("partial", "").strip()
            
            # If they just said the wake word and stopped, give them max 3.5s to start the payload
            # If they started the payload, cut off 1.2s after they stop speaking.
            current_time = time.time()
            
            if p_text != last_partial:
                last_partial = p_text
                last_partial_change_time = current_time
            
            timeout_threshold = 1.2 if len(last_partial) > 0 else 3.5
            
            if current_time - last_partial_change_time > timeout_threshold:
                is_listening_to_payload = False
                last_partial = ""
                last_partial_change_time = 0
                wake_rec.Reset()
                if main_loop:
                    asyncio.run_coroutine_threadsafe(send_ws('state', 'THINKING'), main_loop)
                    asyncio.run_coroutine_threadsafe(process_payload(payload_buffer), main_loop)
                payload_buffer = b""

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
        
        global is_awaiting_security_approval
        is_awaiting_security_approval = True
        
        # Voice Prompt
        tts_queue.put(f"Sir, authorization required for terminal execution. {reason}. Shall I proceed?")
        
        await send_ws('log', f"SECURITY INTERCEPT TRIGGERED FOR CMD: {cmd}")
        await send_ws('security_request', '', {"id": "sec-run-1", "command": cmd, "purpose": reason})
        
        # Wait for either UI OR Voice to complete the event
        await send_ws('state', 'IDLE')
        await security_event.wait()
        
        is_awaiting_security_approval = False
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
        
    elif name == "delegate_coder_agent":
        task = args.get('coding_task', '')
        await send_ws('log', f"Summoning 405B Coder Agent for: {task[:50]}...")
        try:
            resp = await client.chat.completions.create(
                model="meta/llama-3.1-405b-instruct",
                messages=[
                    {"role": "system", "content": "You are a senior developer. Respond ONLY with raw text/code covering the exact solution. Be extremely thorough."},
                    {"role": "user", "content": task}
                ],
                max_tokens=2048
            )
            code_res = resp.choices[0].message.content
            return f"Coder Agent completed the task with output:\n{code_res[:2000]}..."
        except Exception as e:
            return f"Coder Agent failed: {e}"
        
    return "Unknown tool."

async def agent_cycle():
    global chat_history
    await send_ws('state', 'THINKING')
    
    while True:
        try:
            completion = await client.chat.completions.create(
                model="meta/llama-3.3-70b-instruct",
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

def pynput_worker():
    try:
        from pynput import keyboard
        def on_press(key):
            global manual_listen_trigger
            if key in [keyboard.Key.media_play_pause, keyboard.Key.media_next, keyboard.Key.media_previous]:
                manual_listen_trigger = True
                print(f"\n[Hardware Button] {key} intercepted. Waking up JARVIS...")
        with keyboard.Listener(on_press=on_press) as listener:
            listener.join()
    except ImportError:
        print("pynput not installed. Hardware earphone buttons won't work.")
    except Exception as e:
        print(f"pynput error: {e}")

async def main():
    global main_loop
    main_loop = asyncio.get_running_loop()
    threading.Thread(target=tts_worker, daemon=True).start()
    threading.Thread(target=vosk_wake_worker, daemon=True).start()
    threading.Thread(target=pynput_worker, daemon=True).start()
    async with websockets.serve(handler, "127.0.0.1", 8765):
        print("JARVIS V5 Server Listening on ws://127.0.0.1:8765")
        await asyncio.Future()

if __name__ == "__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
