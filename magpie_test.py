import requests
import os

def test_magpie_tts():
    url = "https://integrate.api.nvidia.com/v1/audio/speech"
    API_KEY = "os.getenv("NVIDIA_API_KEY", "")"
    
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "Accept": "audio/wav"
    }

    # As per standard API structure, usually "nvidia/magpie-tts-multilingual"
    # or the voices might map differently like en-US
    payload = {
        "model": "nvidia/magpie-tts-multilingual",
        "voice": "English-US", # from the spec
        "input": "Hello! I am Magpie TTS. I am an end-to-end multilingual neural text to speech model that generates speech autoregressively. This is a successful test."
    }

    print("Sending request to NVIDIA Magpie TTS NIM...")
    response = requests.post(url, headers=headers, json=payload)
    
    if response.status_code == 200:
        output_file = "magpie_success.wav"
        with open(output_file, "wb") as f:
            f.write(response.content)
        print(f"Success! Audio file saved to {output_file}")
    else:
        print(f"Failed! Status Code: {response.status_code}")
        print("Response:", response.text)
        
        # fallback to checking models endpoint to find the exact model ID if the first one failed
        print("\nChecking available models to find exact magpie ID...")
        models_url = "https://integrate.api.nvidia.com/v1/models"
        mod_resp = requests.get(models_url, headers={"Authorization": f"Bearer {API_KEY}"})
        if mod_resp.status_code == 200:
            for m in mod_resp.json().get('data', []):
                if 'magpie' in m.get('id', '').lower():
                    print("- Found related model ID:", m['id'])

if __name__ == "__main__":
    test_magpie_tts()
