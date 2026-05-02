import sys
import queue
import time
import threading
import io

# Ensure stdout uses utf-8 to avoid Windows console crash with emojis
sys.stdout.reconfigure(encoding='utf-8')

import sounddevice as sd
from openai import OpenAI
import riva.client

# -- CONFIGURATION --
ASR_KEY = "os.getenv("NVIDIA_API_KEY", "")"
ASR_FUNC_ID = "d8dd4e9b-fbf5-4fb0-9dba-8cf436c8d965"

LLM_KEY = "os.getenv("NVIDIA_API_KEY", "")"

TTS_KEY = "os.getenv("NVIDIA_API_KEY", "")"
TTS_FUNC_ID = "877104f7-e885-42b9-8de8-f6e4c6303969"
SERVER = "grpc.nvcf.nvidia.com:443"

# Thread queues
tts_queue = queue.Queue()

def tts_worker(tts_service):
    import re
    """Background worker that continuously pulls sentences and synthesizes them"""
    while True:
        sentence = tts_queue.get()
        if sentence is None:
            break
            
        # Scrub emojis and unsupported characters from the sentence before sending to TTS
        clean_sentence = re.sub(r'[^\w\s.,!?\'-]', '', sentence).strip()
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
            # synthesize_online streams frames directly from NVIDIA server as they are made
            responses = tts_service.synthesize_online(**req)
            
            # Start a raw SD stream to immediately start playing frames using a Context Manager to ensure cleanup!
            with sd.RawOutputStream(
                samplerate=22050,
                blocksize=1024,
                device=None,
                channels=1,
                dtype='int16'
            ) as stream:
                for resp in responses:
                    if len(resp.audio) > 0:
                        stream.write(resp.audio)
        except Exception as e:
            print(f"\n[⚠️ TTS Error on '{clean_sentence}']: {e}")
            
        tts_queue.task_done()


def recognize_speech_manual(asr_service):
    """Allows precise recording start/stop to drop recording padding wait"""
    input("\n[👇] Press ENTER to START recording...")
    print("[🔴🎤] RECORDING... Press ENTER again to STOP.")
    
    q = queue.Queue()
    def callback(indata, frames, time, status):
        q.put(bytes(indata))
        
    stream = sd.RawInputStream(samplerate=16000, blocksize=1600, device=None, channels=1, dtype='int16', callback=callback)
    with stream:
        input() 
        
    print("[⚙️] Processing speech...")
    audio_data = b''
    while not q.empty():
        audio_data += q.get()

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


def get_llm_response_stream(prompt):
    print(f"[🧠] Thinking...")
    client = OpenAI(
      base_url = "https://integrate.api.nvidia.com/v1",
      api_key = LLM_KEY
    )
    
    sys_prompt = (
        "You are FRIDAY. Provide highly conversational, punchy replies (valuing extreme brevity, maximum 1 or 2 small sentences). "
        "RULES FOR SYSTEM ACTIONS: "
        "1. If the user asks you to look something up or search the web, you MUST start your response with: [SEARCH: <their exact search query>] "
        "2. If the user asks you to launch a specific app, start your response with: [CMD: start <app_name>] (For example: [CMD: start whatsapp:] or [CMD: start notepad]). "
        "IMPORTANT: Do NOT use 'start chrome' unless they specifically ask for Chrome. "
        "CRITICAL PRIORITY: If the user explicitly asks to 'Open Chrome and search for X', treat it ONLY as a search action and output [SEARCH: X]. "
        "Never output both tags. After the bracketed tag, immediately provide a brief spoken confirmation."
    )
    
    completion = client.chat.completions.create(
      model="openai/gpt-oss-120b",
      messages=[
          {"role": "system", "content": sys_prompt},
          {"role": "user", "content": prompt}
      ],
      temperature=0.7,
      top_p=1,
      max_tokens=2048,
      stream=True
    )

    print("[🤖] Response: ", end="", flush=True)
    sentence_buffer = ""
    punctuation_marks = ['.', '?', '!']
    import re
    
    first_content_found = False

    for chunk in completion:
        if not getattr(chunk, "choices", None):
            continue
            
        # Optional: Print subtle activity for reasoning models so user knows it's working
        reasoning = getattr(chunk.choices[0].delta, "reasoning_content", None)
        if reasoning and not first_content_found:
            print(".", end="", flush=True)
            
        if getattr(chunk.choices[0].delta, "content", None) is not None:
            if not first_content_found:
                print("\n[🗣️] ", end="", flush=True)
                first_content_found = True
                
            text = chunk.choices[0].delta.content
            print(text, end="", flush=True)
            sentence_buffer += text
            
            # -- COMMAND & SEARCH PARSER --
            if "[CMD:" in sentence_buffer or "[SEARCH:" in sentence_buffer:
                if "]" in sentence_buffer:
                    match_cmd = re.search(r'\[CMD:(.*?)\]', sentence_buffer)
                    match_search = re.search(r'\[SEARCH:(.*?)\]', sentence_buffer)
                    
                    if match_cmd:
                        cmd = match_cmd.group(1).strip()
                        
                        # Fix for AI dropping colons or handling different WhatsApp install paths
                        if "whatsapp" in cmd.lower() and ":" not in cmd.lower():
                            cmd = 'start whatsapp: || start "" "%LocalAppData%\\WhatsApp\\WhatsApp.exe" || start "" "C:\\Program Files\\WhatsApp\\WhatsApp.exe"'
                            
                        print(f"\n[💻] Executing system command: {cmd}")
                        import subprocess
                        subprocess.Popen(cmd, shell=True)
                        sentence_buffer = sentence_buffer[:match_cmd.start()] + sentence_buffer[match_cmd.end():]
                        
                    elif match_search:
                        query = match_search.group(1).strip()
                        print(f"\n[🌐] Searching the web for: {query}")
                        import urllib.parse
                        import webbrowser
                        url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
                        webbrowser.open(url)
                        sentence_buffer = sentence_buffer[:match_search.start()] + sentence_buffer[match_search.end():]
                else:
                    # Still waiting for the closing bracket to arrive in the stream
                    continue 
            
            # -- SENTENCE CHUNKER --
            for i, char in enumerate(sentence_buffer):
                if char in punctuation_marks:
                    # check if it's followed by a space or it's the end of the current buffer chunk
                    if i + 1 < len(sentence_buffer) and sentence_buffer[i+1].isspace():
                        sentence = sentence_buffer[:i+1]
                        tts_queue.put(sentence.strip()) 
                        sentence_buffer = sentence_buffer[i+1:].lstrip()
                        break

    if sentence_buffer.strip():
        # Clean up any lingering unfinished command brackets just in case
        clean_final = re.sub(r'\[CMD:.*?\]?', '', sentence_buffer).strip()
        if clean_final:
            tts_queue.put(clean_final)
        
    print()


def main():
    print("=======================================")
    print("  FAST FRIDAY VOICE ASSISTANT V2       ")
    print("=======================================")
    
    print("[⚙️] Initializing Riva Services...")
    asr_auth = riva.client.Auth(uri=SERVER, use_ssl=True, metadata_args=[['function-id', ASR_FUNC_ID], ['authorization', f'Bearer {ASR_KEY}']])
    asr_service = riva.client.ASRService(asr_auth)
    
    tts_auth = riva.client.Auth(uri=SERVER, use_ssl=True, metadata_args=[["function-id", TTS_FUNC_ID], ["authorization", f"Bearer {TTS_KEY}"]])
    tts_service = riva.client.SpeechSynthesisService(tts_auth)
    
    # Start background thread for TTS
    threading.Thread(target=tts_worker, args=(tts_service,), daemon=True).start()
    
    print("[✅] Ready!")
    
    while True:
        try:
            question = recognize_speech_manual(asr_service)
            if not question.strip():
                print("[⚠️] Sorry, didn't catch that. Please speak clearly.")
                continue
            
            print(f"\n[🗣️ You asked]: {question}")
            
            # Begin streaming LLM -> Sentence Chunker -> Streaming TTS queue
            get_llm_response_stream(question)
            
            # Keep prompt blocked until she finishes speaking
            tts_queue.join() 

        except KeyboardInterrupt:
            print("\n[👋] Goodbye!")
            break
        except Exception as e:
            print(f"\n[❌] An error occurred: {e}")

if __name__ == "__main__":
    main()
