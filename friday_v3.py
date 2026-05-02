import sys
import queue
import time
import threading
import io
import json
import subprocess
import os
import urllib.parse
import urllib.request
import re
import webbrowser

sys.stdout.reconfigure(encoding='utf-8')

import sounddevice as sd
from openai import OpenAI
import riva.client

# -- CONFIG --
ASR_KEY = "os.getenv("NVIDIA_API_KEY", "")"
ASR_FUNC_ID = "d8dd4e9b-fbf5-4fb0-9dba-8cf436c8d965"
LLM_KEY = "os.getenv("NVIDIA_API_KEY", "")"
TTS_KEY = "os.getenv("NVIDIA_API_KEY", "")"
TTS_FUNC_ID = "877104f7-e885-42b9-8de8-f6e4c6303969"
SERVER = "grpc.nvcf.nvidia.com:443"
HISTORY_FILE = "friday_memory.json"

def save_memory(chat_history):
    # Keep the system instruction plus trailing 40 memory elements to prevent max context overload
    save_data = [chat_history[0]] + chat_history[-40:] if len(chat_history) > 40 else chat_history
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(save_data, f, indent=4)

def load_memory(sys_instruction):
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Ensure the first item is the most recent system instruction schema
            if data and data[0].get("role") == "system":
                data[0]["content"] = sys_instruction
            else:
                data.insert(0, {"role": "system", "content": sys_instruction})
            return data
        except Exception:
            pass
    return [{"role": "system", "content": sys_instruction}]

client = OpenAI(base_url="https://integrate.api.nvidia.com/v1", api_key=LLM_KEY)

# -- NATIVE SYSTEM OPENAI TOOLS --
FRIDAY_TOOLS = [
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
             "description": "Pop open the user's GUI web browser to a search query so THEY can look at it visually.",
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
             "description": "Silently fetch and scrape the text content of a URL webpage so YOU (the AI) can read its contents and summarize it back to the user.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "url": {"type": "string", "description": "The exact http/https URL to scrape"}
                 },
                 "required": ["url"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "execute_shell_command",
             "description": "Execute any system, shell, or terminal command. MUST use this to interact with files, run python scripts, delete folders. You have full access to C: drive.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "command": {"type": "string", "description": "The exact shell command."},
                     "reason": {"type": "string", "description": "Why you need to run this command (for user review)."}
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
             "description": "Write or overwrite text content to a local file. Ideal for creating todo lists, updating notes, or writing code.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "filepath": {"type": "string", "description": "Absolute or relative path to the file"},
                     "content": {"type": "string", "description": "The exact full text to save in the file"}
                 },
                 "required": ["filepath", "content"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "list_directory",
             "description": "List files/folders in a path. If generic, use '.' for current dir.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "dir_path": {"type": "string"}
                 },
                 "required": ["dir_path"]
             }
         }
    },
    {
         "type": "function",
         "function": {
             "name": "simulate_keyboard",
             "description": "Type a string of text dynamically and physically into the currently active computer window. Wait until an app is open before using this. Crucial for sending messages in chat apps like WhatsApp natively.",
             "parameters": {
                 "type": "object",
                 "properties": {
                     "text": {"type": "string", "description": "The exact message you want to type"},
                     "press_enter": {"type": "boolean", "description": "Whether to hit Enter key automatically after typing the text"}
                 },
                 "required": ["text", "press_enter"]
             }
         }
    }
]

tts_queue = queue.Queue()

def tts_worker(tts_service):
    import re
    while True:
        sentence = tts_queue.get()
        if sentence is None:
            break
            
        clean_sentence = re.sub(r'[^\w\s.,!?\'-:%$]', '', sentence).strip()
        if not clean_sentence:
            tts_queue.task_done()
            continue
        
        req = {
            "text": clean_sentence,
            "language_code": "en-US",
            "voice_name": "Magpie-Multilingual.EN-US.Aria",
            "encoding": riva.client.AudioEncoding.LINEAR_PCM,
            "sample_rate_hz": 22050
        }
        
        try:
            responses = tts_service.synthesize_online(**req)
            with sd.RawOutputStream(samplerate=22050, blocksize=1024, device=None, channels=1, dtype='int16') as stream:
                for resp in responses:
                    if len(resp.audio) > 0:
                        stream.write(resp.audio)
        except Exception as e:
            print(f"\n[⚠️ TTS Error]: {e}")
            
        tts_queue.task_done()

def recognize_speech_manual(asr_service):
    # Fix formatting issues that previously triggered keyboard input overlaps
    print("\n-------------------------------------------")
    input("[👇] ACTION REQUIRED: Press ENTER to TALK")
    print("[🔴🎤] RECORDING...     Press ENTER to STOP")
    
    q = queue.Queue()
    def callback(indata, frames, time, status):
        q.put(bytes(indata))
        
    stream = sd.RawInputStream(samplerate=16000, blocksize=1600, device=None, channels=1, dtype='int16', callback=callback)
    with stream:
        input() 
        
    print("\n[⚙️] Processing speech...")
    audio_data = b''
    while not q.empty():
        audio_data += q.get()

    if not audio_data:
        return ""

    config = riva.client.RecognitionConfig(
        encoding=riva.client.AudioEncoding.LINEAR_PCM,
        sample_rate_hertz=16000,
        audio_channel_count=1,
        language_code="en-US",
        max_alternatives=1,
        enable_automatic_punctuation=True,
    )
    
    response = asr_service.offline_recognize(audio_data, config)
    if len(response.results) > 0 and len(response.results[0].alternatives) > 0:
        return response.results[0].alternatives[0].transcript
    return ""

def execute_tool_call(name, args_json):
    try:
        args = json.loads(args_json)
    except:
        return "Error parsing JSON arguments."
        
    if name == "open_application":
        app = args.get('app_name', '')
        if "whatsapp" in app.lower() and ":" not in app.lower():
            app = 'whatsapp: || start "" "%LocalAppData%\\WhatsApp\\WhatsApp.exe" || start "" "C:\\Program Files\\WhatsApp\\WhatsApp.exe"'
        subprocess.Popen(f"start {app}", shell=True)
        return f"App {app} triggered safely."
        
    elif name == "search_web":
        query = args.get('query', '')
        url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
        webbrowser.open(url)
        return "Successfully opened web browser on the user's screen."
        
    elif name == "scrape_website":
        url = args.get('url', '')
        print(f"\n[🕷️] FRIDAY is silently scraping: {url}")
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
            with urllib.request.urlopen(req, timeout=10) as response:
                html = response.read().decode('utf-8')
            # Lightweight extraction of readable text (removes tags, scripts, css)
            text = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.IGNORECASE|re.DOTALL)
            text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.IGNORECASE|re.DOTALL)
            text = re.sub(r'<[^>]+>', ' ', text)
            text = re.sub(r'\s+', ' ', text).strip()
            return text[:2000] # Pass max 2000 characters back to FRIDAY for summation
        except Exception as e:
            return f"Error scraping {url}: {e}"
        
    elif name == "execute_shell_command":
        cmd = args.get('command')
        reason = args.get('reason')
        print(f"\n==============================================")
        print(f"[🛡️ SECURITY INTERCEPTOR] FRIDAY asks permission to run:")
        print(f" -> Shell Command: {cmd}")
        print(f" -> Objective:     {reason}")
        print(f"==============================================")
        choice = input("[GRANT AUTHORIZATION? Y/N]: ")
        if choice.lower() == 'y':
            try:
                res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=12)
                out = res.stdout.strip()
                err = res.stderr.strip()
                output = out if out else (err if err else "Executed successfully without output.")
                return output[:1000] # Return safe chunk limit
            except Exception as e:
                return f"Execution Error: {e}"
        else:
            return "SYSTEM DENIAL: User explicitly rejected execution."
            
    elif name == "read_file":
        path = args.get('filepath')
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read(1200) # cap output
            return content
        except Exception as e:
            return f"Error reading file {path}: {e}"
            
    elif name == "write_file":
        path = args.get('filepath')
        content = args.get('content', '')
        print(f"\n[📝] FRIDAY is invisibly writing to: {path}")
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            return f"Successfully wrote context to {path}."
        except Exception as e:
            return f"Error writing file {path}: {e}"
            
    elif name == "list_directory":
        path = args.get('dir_path', '.')
        try:
            items = os.listdir(path)
            return f"Directory {path} contents: " + ", ".join(items)
        except Exception as e:
            return f"Error listing directory {path}: {e}"
            
    elif name == "simulate_keyboard":
        text_payload = args.get('text', '')
        hit_enter = args.get('press_enter', False)
        print(f"\n[⌨️] FRIDAY is typing natively: {text_payload}")
        try:
            import pyautogui
            time.sleep(2) # Give application a second to fully open and gain window focus
            pyautogui.typewrite(text_payload, interval=0.03)
            if hit_enter:
                pyautogui.press('enter')
            return "Successfully typed payload into active front window."
        except Exception as e:
            return f"GUI Execution Error: {e}"
            
    return f"Tool {name} not found."


def run_agent_loop(chat_history):
    while True:
        try:
            completion = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=chat_history,
                tools=FRIDAY_TOOLS,
                tool_choice="auto",
                temperature=0.7,
                max_tokens=2048,
                stream=True
            )
        except Exception as api_err:
            print(f"\n[❌ API Exception] Ensure the model endpoint supports native function calling. Fallback logic may be needed. ({api_err})")
            return

        tool_calls_acc = {}
        sentence_buffer = ""
        punctuation_marks = ['.', '?', '!', '\n']
        full_textual_response = ""
        first_text_printed = False
        
        for chunk in completion:
            if not getattr(chunk, "choices", None): continue
            delta = chunk.choices[0].delta
            
            # --- HANDLE TOOL STREAMING ---
            if getattr(delta, "tool_calls", None):
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in tool_calls_acc:
                        tool_calls_acc[idx] = {"id": tc.id, "name": tc.function.name, "arguments": ""}
                    if getattr(tc.function, "arguments", None):
                        tool_calls_acc[idx]["arguments"] += tc.function.arguments
                        
            # --- HANDLE TEXT STREAMING ---
            elif getattr(delta, "content", None):
                if not first_text_printed:
                    print("\n[🤖] FRIDAY: ", end="", flush=True)
                    first_text_printed = True
                    
                text = delta.content
                print(text, end="", flush=True)
                sentence_buffer += text
                full_textual_response += text
                
                for i, char in enumerate(sentence_buffer):
                    if char in punctuation_marks:
                        # Break chunk on newlines safely or on standard punctuation followed by space
                        if char == '\n' or (i + 1 < len(sentence_buffer) and sentence_buffer[i+1].isspace()):
                            sentence = sentence_buffer[:i+1]
                            tts_queue.put(sentence.strip()) 
                            sentence_buffer = sentence_buffer[i+1:].lstrip()
                            break

        if sentence_buffer.strip():
            tts_queue.put(sentence_buffer.strip())
            
        if first_text_printed:
            print("\n")
        
        # --- PROCESS TOOLS IF TRIGGERED ---
        if tool_calls_acc:
            print("[🛠️] FRIDAY is invoking system tools...")
            formatted_tc = []
            for k, tc_data in tool_calls_acc.items():
                formatted_tc.append({
                    "id": tc_data["id"],
                    "type": "function",
                    "function": {
                        "name": tc_data["name"],
                        "arguments": tc_data["arguments"]
                    }
                })
                
            # Must sync the history buffer
            hist_entry = {
                "role": "assistant",
                "tool_calls": formatted_tc
            }
            if full_textual_response:
                hist_entry["content"] = full_textual_response
            chat_history.append(hist_entry)
            
            # Execute them sequentially 
            for k, tc_data in tool_calls_acc.items():
                res = execute_tool_call(tc_data["name"], tc_data["arguments"])
                chat_history.append({
                    "role": "tool",
                    "tool_call_id": tc_data["id"],
                    "content": res
                })
            
            save_memory(chat_history)    
            print("[🔗] Submitting tool output back to FRIDAY for further processing...")
            # The while True loop naturally loops back up and triggers the API again.
        else:
            # We are done!
            if full_textual_response:
                chat_history.append({"role": "assistant", "content": full_textual_response})
                save_memory(chat_history)
            break 

def main():
    print("=======================================")
    print("      FRIDAY V3 (SYSTEM AGENT)         ")
    print("=======================================")
    
    print("[⚙️] Initializing API Services...")
    asr_auth = riva.client.Auth(uri=SERVER, use_ssl=True, metadata_args=[['function-id', ASR_FUNC_ID], ['authorization', f'Bearer {ASR_KEY}']])
    asr_service = riva.client.ASRService(asr_auth)
    
    tts_auth = riva.client.Auth(uri=SERVER, use_ssl=True, metadata_args=[["function-id", TTS_FUNC_ID], ["authorization", f"Bearer {TTS_KEY}"]])
    tts_service = riva.client.SpeechSynthesisService(tts_auth)
    
    threading.Thread(target=tts_worker, args=(tts_service,), daemon=True).start()
    
    sys_instruction = (
        "You are FRIDAY, Tony Stark's completely autonomous system assistant. "
        "DO NOT use abstract text like markdown (no asterisks, no bullet lists, no bolding). "
        "Format all technical numbers so they read naturally over Text-to-Speech audio. "
        "You have direct access to native tools. Use them to manage files and run shell commands. "
        "Keep all verbal responses extremely short and conversational."
    )
    chat_history = load_memory(sys_instruction)
    
    print("[✅] Ready for Secure System Commands!")
    
    while True:
        try:
            question = recognize_speech_manual(asr_service)
            if not question.strip():
                print("[⚠️] Sorry, didn't catch that.")
                continue
            
            print(f"\n[🗣️ You asked]: {question}")
            chat_history.append({"role": "user", "content": question})
            save_memory(chat_history)
            
            run_agent_loop(chat_history)
            
            tts_queue.join()

        except KeyboardInterrupt:
            print("\n[👋] Goodbye!")
            break
        except Exception as e:
            print(f"\n[❌] Loop Error: {e}")

if __name__ == "__main__":
    main()
