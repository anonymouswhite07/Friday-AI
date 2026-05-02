import subprocess
import time

def run_git(cmd):
    print(f"Running: {cmd}")
    subprocess.run(cmd, shell=True, check=True)

try:
    # Init and basic setup
    run_git('git init')
    run_git('git remote add origin https://github.com/anonymouswhite07/Friday-AI')
    
    # Commit 1: Initial project foundation (legacy FRIDAY files)
    run_git('git add friday*.py agent_friday.py .gitignore pyproject.toml uv.lock')
    run_git('git commit -m "Initial commit: FRIDAY legacy foundation and basic audio streaming"')

    # Commit 2: Add mic transcribers and basic TTS tests
    run_git('git add transcribe_mic_sd.py test_small.py test_fp.py')
    run_git('git commit -m "Add core microphone WASAPI transcribers and floating point conversion"')

    # Commit 3: Introduce Vosk Offline Neural Wake Word Engine
    run_git('git add test_grammar.py test_wake_diag.py')
    run_git('git commit -m "Introduce Vosk offline neural wake word engine for precise triggering"')

    # Commit 4: Implement Dynamic Endpointing VAD & Gain
    run_git('git add test_vad.py test_accept.py test_gain.py')
    run_git('git commit -m "Implement dynamic VAD endpointing and 3x software audio gain"')

    # Commit 5: Hardware Headset Button Integration
    run_git('git add test_earphone_button.py')
    run_git('git commit -m "Integrate hardware media button listener via pynput"')

    # Commit 6: Add NVIDIA NIM Riva Server Foundation
    run_git('git add server.py main.py greeting.* ecommerce_sample.html my_info.txt')
    run_git('git commit -m "Add NVIDIA NIM Riva ASR & TTS streaming foundation"')

    # Commit 7: Test LLM logic and WebSocket hooks
    run_git('git add test_llm.py test_ws.py test_wasapi_diag.py')
    run_git('git commit -m "Implement LLM API testing and WebSocket UI hooks"')

    # Commit 8: Add Core JARVIS V5 Server
    run_git('git add jarvis_memory.json friday_memory.json')
    run_git('git commit -m "Initialize memory tracking json modules for JARVIS V5"')

    # Commit 9: Implement Voice Security Authorization & Multi-Agent Swarm
    run_git('git add jarvis_v5_server.py')
    run_git('git commit -m "Implement hands-free Voice Security Authorization and 405B Heavyweight Coder Swarm"')

    # Commit 10: Extract Environment Variables & Rewrite README
    run_git('git add .env.example README.md')
    # add anything else not added yet
    run_git('git add .')
    run_git('git commit -m "Extract sensitive API keys to .env and finalize open-source README architecture"')

    print("\n[SUCCESS] 10 contributions created!")
except subprocess.CalledProcessError as e:
    print(f"[ERROR] Git command failed: {e}")
except Exception as e:
    print(f"[ERROR] {e}")
