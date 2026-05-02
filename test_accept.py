"""Test how AcceptWaveform behaves during silence"""
import vosk, sounddevice as sd, queue, time

vosk.SetLogLevel(-1)
model = vosk.Model("vosk-model-en-us-0.22-lgraph")
rec = vosk.KaldiRecognizer(model, 16000)

q = queue.Queue()

def cb(indata, frames, t, status):
    q.put(bytes(indata))

print("Recording 10 seconds. Speak for 3 seconds, then stay totally silent.")
stream = sd.RawInputStream(samplerate=16000, blocksize=1600, channels=1, dtype="int16", callback=cb, device=1)
stream.start()

end = time.time() + 10
chunk_idx = 0
true_count = 0

while time.time() < end:
    if not q.empty():
        data = q.get()
        chunk_idx += 1
        
        is_complete = rec.AcceptWaveform(data)
        if is_complete:
            print(f"[{chunk_idx * 0.1:.1f}s] AcceptWaveform returned TRUE")
            true_count += 1

stream.stop()
print(f"Total TRUEs: {true_count}")
