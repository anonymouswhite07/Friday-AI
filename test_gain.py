"""Test Vosk with software gain applied"""
import vosk, json, sounddevice as sd, queue, time, struct

vosk.SetLogLevel(-1)
model = vosk.Model("vosk-model-en-us-0.22-lgraph")
rec = vosk.KaldiRecognizer(model, 16000)

device_id = None # default
q = queue.Queue()

# Apply 5x gain
GAIN = 5.0

def cb(indata, frames, t, status):
    # unpack, multiply, repack
    samples = struct.unpack(f"<{len(indata)//2}h", indata)
    # Multiply by gain and clamp to max int16 value
    boosted = [max(-32768, min(32767, int(s * GAIN))) for s in samples]
    outdata = struct.pack(f"<{len(boosted)}h", *boosted)
    q.put(outdata)

print("Speak 'JARVIS' clearly now... (with 5x software gain) (5 seconds)")
try:
    stream = sd.RawInputStream(
        samplerate=16000, blocksize=1600, channels=1, 
        dtype="int16", callback=cb, device=device_id
    )
    stream.start()
except Exception as e:
    print(f"FAILED to open device: {e}")
    exit()

end = time.time() + 5
max_amp = 0
partials_seen = []
finals_seen = []

while time.time() < end:
    if not q.empty():
        data = q.get()
        samples = struct.unpack(f"<{len(data)//2}h", data)
        amp = max(abs(s) for s in samples)
        if amp > max_amp: max_amp = amp
        
        if rec.AcceptWaveform(data):
            res = json.loads(rec.Result())
            t = res.get("text", "")
            if t: finals_seen.append(t)
        else:
            p = json.loads(rec.PartialResult())
            pt = p.get("partial", "")
            if pt and pt not in partials_seen: partials_seen.append(pt)

stream.stop()
final = json.loads(rec.FinalResult())
ft = final.get("text", "")
if ft: finals_seen.append(ft)

print(f"  Max amplitude (boosted): {max_amp}/32768 ({max_amp*100//32768}%)")
print(f"  Partials: {partials_seen}")
print(f"  Finals:   {finals_seen}")
found_jarvis = any("jarvis" in x.lower() for x in partials_seen + finals_seen)
print(f"  'jarvis' detected: {'YES !!!' if found_jarvis else 'NO'}")
