# JARVIS - Advanced Multi-Agent AI System

JARVIS (Just A Rather Very Intelligent System) is a powerful, fully autonomous voice-activated AI orchestrator designed to operate as a local PC assistant and developer swarm. 

Powered by **Vosk Neural Wake Engine**, **NVIDIA NIM APIs**, and an advanced **Llama-3 Multi-Agent architecture**, JARVIS bridges the gap between simple voice interactions and complex autonomous software engineering tasks.

![JARVIS Architecture Overview](https://img.youtube.com/vi/mMY9swqe3BI/maxresdefault.jpg)

## 🔥 Core Features Implemented

### 1. Hands-Free Neural Wake Word Engine
- Utilizing a low-latency offline Kaldi recognizer via **Vosk**, JARVIS constantly listens for the trigger word. 
- **Dynamic Endpointing**: Instantly stops recording the moment you finish your sentence (no long trailing delays).
- **Audio Gain Override**: Digitally amplifies standard PC microphone inputs by 300% to catch quiet commands seamlessly.

### 2. Multi-Agent Swarm Architecture
JARVIS isn't just one model; he is a distributed orchestration of experts.
- **The Orchestrator (Llama-3.3 70B)**: JARVIS's main conversational brain runs blazingly fast on 70B parameters, handling daily logic, web searches, and rapid vocal feedback.
- **The Heavyweight Coder (Llama-3.1 405B)**: When JARVIS detects complex coding requests, he silently summons a dedicated background agent running a frontier-class 405B model strictly trained for senior-level programming tasks.

### 3. Voice Security Authorization
For sensitive terminal operations (deleting files, moving directories), JARVIS will physically intercept the command, verbally ask you for authorization, and wait for your audible confirmation (e.g. "Proceed", "Go Ahead", "Deny") before executing it.

### 4. Pynput Hardware Override
Clicking the physical Media Play/Pause button on your Bluetooth headset natively triggers JARVIS to instantly wake up, overriding the need to say the wake word.

---

## 🛠️ Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/anonymouswhite07/Friday-AI.git
   cd Friday-AI
   ```

2. **Install Requirements:**
   ```bash
   pip install -r requirements.txt
   pip install pynput python-dotenv websockets sounddevice vosk
   ```

3. **Configure API Keys:**
   Copy the example environment file and insert your NVIDIA API keys:
   ```bash
   cp .env.example .env
   ```

4. **Launch the Engine:**
   ```bash
   python jarvis_v5_server.py
   ```

## 🧠 Architecture Flow

```text
User Speech (Mic) ──► Vosk Offline Wake Engine (Kaldi)
                           │
                           ▼
          Llama-3.3 70B Orchestrator (NVIDIA NIM) ◄──────► Tool Executor
                           │                              ├─ Open PC Application
                           ▼                              ├─ Run Terminal Script
          TTS Synthesizer (NVIDIA Riva)                   ├─ [DELEGATE] 405B Coder Agent
                           │
                           ▼
                   Voice Output to Speaker
```

## 🤝 Contributions
Feel free to fork the repository and expand JARVIS's internal tool schema! We plan to add Vision (Screen Analysis) and Vector RAG Memory in the next iteration.
