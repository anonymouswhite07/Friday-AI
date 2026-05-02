"""Test VAD behavior of Kaldi recognizer"""
import vosk, sounddevice as sd, queue, time, struct

vosk.SetLogLevel(-1)
model = vosk.Model("vosk-model-en-us-0.22-lgraph")
rec = vosk.KaldiRecognizer(model, 16000)

q = queue.Queue()

def cb(indata, frames, t, status):
    samples = struct.unpack(f"<{len(indata)//2}h", indata)
    boosted = [max(-32768, min(32767, int(s * 3.0))) for s in samples]
    outdata = struct.pack(f"<{len(boosted)}h", *boosted)
    q.put(outdata)

print("\n--- Testing Kaldi AcceptWaveform ---")
print("Speak a short sentence, then be SILENT.")

stream = sd.RawInputStream(samplerate=16000, blocksize=1600, channels=1, dtype="int16", callback=cb, device=1)
stream.start()

end = time.time() + 8

true_count = 0
last_true_time = 0

while time.time() < end:
    if not q.empty():
        data = q.get()
        if rec.AcceptWaveform(data):
            print(f"[{(time.time()-end+8):.2f}s] AcceptWaveform TRUE")
            true_count += 1
            last_true_time = time.time()
        else:
            # Only print if we just came from a True state
            if last_true_time != 0 and (time.time() - last_true_time) < 0.2:
                print(f"[{(time.time()-end+8):.2f}s] AcceptWaveform FALSE")

stream.stop()
print(f"Total True events: {true_count}")
