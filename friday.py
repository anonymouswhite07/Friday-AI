import sys
import queue
import wave
import io
import time
import _thread
import numpy as np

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

def recognize_speech(duration=5, fs=16000):
    print(f"\n[🎤] Recording for {duration} seconds... Speak now!")
    recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='int16')
    sd.wait()
    print("[🎤] Recording finished. Analyzing...")
    
    with wave.open("temp_asr.wav", 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(fs)
        wf.writeframes(recording.tobytes())
    
    auth = riva.client.Auth(
        uri=SERVER,
        use_ssl=True,
        metadata_args=[['function-id', ASR_FUNC_ID], ['authorization', f'Bearer {ASR_KEY}']]
    )
    asr_service = riva.client.ASRService(auth)
    config = riva.client.RecognitionConfig(
        encoding=riva.client.AudioEncoding.LINEAR_PCM,
        sample_rate_hertz=fs,
        audio_channel_count=1,
        language_code="en-US",
        max_alternatives=1,
        enable_automatic_punctuation=True,
    )
    
    with io.open("temp_asr.wav", 'rb') as fh:
        data = fh.read()
    
    response = asr_service.offline_recognize(data, config)
    if len(response.results) > 0 and len(response.results[0].alternatives) > 0:
        return response.results[0].alternatives[0].transcript
    return ""


def get_llm_response(prompt):
    print(f"[🧠] Thinking...")
    client = OpenAI(
      base_url = "https://integrate.api.nvidia.com/v1",
      api_key = LLM_KEY
    )
    completion = client.chat.completions.create(
      model="openai/gpt-oss-120b",
      messages=[
          {"role": "system", "content": "You are an intelligent, helpful voice assistant named FRIDAY. Always provide a concise, direct answer in 1 or 2 short sentences. Never use emojis or markdown since the text will be spoken out loud."},
          {"role": "user", "content": prompt}
      ],
      temperature=0.7,
      top_p=1,
      max_tokens=256,
      stream=True
    )

    full_response = ""
    print("[🤖] Response: ", end="", flush=True)
    for chunk in completion:
        if not getattr(chunk, "choices", None):
            continue
        if chunk.choices and getattr(chunk.choices[0].delta, "content", None) is not None:
            text = chunk.choices[0].delta.content
            print(text, end="", flush=True)
            full_response += text
    print("\n")
    return full_response


def speak_text(text):
    if not text.strip():
        return
    print("[🔊] Generating voice...")
    auth = riva.client.Auth(
        use_ssl=True,
        uri=SERVER,
        metadata_args=[["function-id", TTS_FUNC_ID], ["authorization", f"Bearer {TTS_KEY}"]]
    )
    tts_service = riva.client.SpeechSynthesisService(auth)
    req = {
        "text": text,
        "language_code": "en-US",
        "voice_name": "Magpie-Multilingual.EN-US.Aria",
        "encoding": riva.client.AudioEncoding.LINEAR_PCM,
        "sample_rate_hz": 22050
    }
    responses = tts_service.synthesize_online(**req)
    
    audio_frames = b''
    for resp in responses:
        audio_frames += resp.audio

    print("[🔊] Playing audio...")
    stream = sd.RawOutputStream(
        samplerate=22050,
        blocksize=1024,
        device=None,
        channels=1,
        dtype='int16'
    )
    with stream:
        stream.write(audio_frames)


def main():
    print("=======================================")
    print("      INTELLIGENT VOICE ASSISTANT      ")
    print("=======================================")
    while True:
        try:
            print("\n>>> Press ENTER to ask a question (It will record for 5 seconds)")
            print(">>> Or press Ctrl+C to exit.")
            input()
            
            question = recognize_speech(5)
            if not question.strip():
                print("[⚠️] Sorry, didn't catch that. Please try speaking a little louder.")
                continue
            
            print(f"\n[🗣️ You asked]: {question}")
            answer = get_llm_response(question)
            speak_text(answer)

        except KeyboardInterrupt:
            print("\n[👋] Goodbye!")
            break
        except Exception as e:
            print(f"\n[❌] An error occurred: {e}")

if __name__ == "__main__":
    main()
