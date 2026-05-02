"""Test Vosk on EACH available input device to find which one works."""
import vosk, json, sounddevice as sd, queue, time, struct

vosk.SetLogLevel(-1)
model = vosk.Model("vosk-model-en-us-0.22-lgraph")

# List all input devices
devices = sd.query_devices()
input_devices = []
for i, d in enumerate(devices):
    if d["max_input_channels"] > 0 and "MME" in d["hostapi_name"] if hasattr(d, "hostapi_name") else True:
        input_devices.append((i, d["name"], d["max_input_channels"]))

# Filter to just the MME ones (most reliable on Windows)
print("=== Available Input Devices ===")
for idx, name, ch in input_devices:
    marker = " <-- DEFAULT" if idx == sd.default.device[0] else ""
    print(f"  [{idx}] {name} ({ch}ch){marker}")

# Test device 1 (AMD built-in) and device 2 (Kraken headset)
test_devices = [1, 2]

for dev_id in test_devices:
    print(f"\n--- Testing device {dev_id}: {sd.query_devices(dev_id)['name']} ---")
    print("Speak 'JARVIS' clearly now... (5 seconds)")
    
    rec = vosk.KaldiRecognizer(model, 16000)
    q = queue.Queue()
    
    def make_cb(qq):
        def cb(indata, frames, t, status):
            qq.put(bytes(indata))
        return cb
    
    try:
        stream = sd.RawInputStream(
            samplerate=16000, blocksize=1600, channels=1, 
            dtype="int16", callback=make_cb(q), device=dev_id
        )
        stream.start()
    except Exception as e:
        print(f"  FAILED to open device: {e}")
        continue
    
    end = time.time() + 5
    max_amp = 0
    partials_seen = []
    finals_seen = []
    
    while time.time() < end:
        if not q.empty():
            data = q.get()
            samples = struct.unpack(f"<{len(data)//2}h", data)
            amp = max(abs(s) for s in samples)
            if amp > max_amp:
                max_amp = amp
            
            if rec.AcceptWaveform(data):
                res = json.loads(rec.Result())
                t = res.get("text", "")
                if t:
                    finals_seen.append(t)
            else:
                p = json.loads(rec.PartialResult())
                pt = p.get("partial", "")
                if pt and pt not in partials_seen:
                    partials_seen.append(pt)
    
    stream.stop()
    final = json.loads(rec.FinalResult())
    ft = final.get("text", "")
    if ft:
        finals_seen.append(ft)
    
    print(f"  Max amplitude: {max_amp}/32768 ({max_amp*100//32768}%)")
    print(f"  Partials: {partials_seen}")
    print(f"  Finals:   {finals_seen}")
    
    found_jarvis = any("jarvis" in x.lower() for x in partials_seen + finals_seen)
    print(f"  'jarvis' detected: {'YES !!!' if found_jarvis else 'NO'}")

print("\n=== DONE ===")
