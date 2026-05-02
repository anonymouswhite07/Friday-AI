"""Test Vosk False Positive rejection"""
import vosk, json, sounddevice as sd, queue, time, struct

vosk.SetLogLevel(-1)
model = vosk.Model("vosk-model-en-us-0.22-lgraph")

# The 'bucket' strategy: give it similar phonemes/words to misclassify into, protecting "jarvis"
buckets = '["jarvis", "garbage", "harvest", "service", "nervous", "siri", "alexa", "computer", "hey", "hello", "stop", "the", "a", "[unk]"]'
rec = vosk.KaldiRecognizer(model, 16000, buckets)

q = queue.Queue()
GAIN = 3.0

def cb(indata, frames, t, status):
    q.put(bytes(indata))

print("Testing False Positives: Make background noise, cough, type... DO NOT SAY JARVIS (5 seconds)")
stream = sd.RawInputStream(samplerate=16000, blocksize=1600, channels=1, dtype="int16", callback=cb, device=1)
stream.start()

end = time.time() + 5
fps = 0

while time.time() < end:
    if not q.empty():
        data = q.get()
        samples = struct.unpack(f"<{len(data)//2}h", data)
        boosted = [max(-32768, min(32767, int(s * GAIN))) for s in samples]
        data = struct.pack(f"<{len(boosted)}h", *boosted)
        
        if rec.AcceptWaveform(data):
            res = json.loads(rec.Result())
            t = res.get("text", "")
            if "jarvis" in t: fps += 1
            print(f"Final: {t}")
        else:
            p = json.loads(rec.PartialResult())
            pt = p.get("partial", "")
            if "jarvis" in pt: 
                fps += 1
                print(f"Partial FP: {pt}")

stream.stop()
print(f"Total False Positives for 'jarvis': {fps}")
