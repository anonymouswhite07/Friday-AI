# JARVIS - Advanced Autonomous Multi-Agent System

**JARVIS** (Just A Rather Very Intelligent System) is a highly sophisticated, fully autonomous voice-activated orchestrator designed to operate as a local PC assistant, a system-level automation agent, and a senior-level developer swarm.

Built from the ground up to eliminate the latency and mechanical feel of standard voice assistants, JARVIS utilizes offline neural wake-word detection, blazing-fast NVIDIA NIM inference, and a dynamic multi-agent architecture. This allows him to maintain rapid conversational flow while delegating mathematically intensive programming tasks to a heavyweight engineering sub-agent in the background.

---

## 🧠 Core Architecture & Features

### 1. Multi-Agent Swarm Logic
JARVIS is not a single, monolithic language model. He is a swarm of intelligent agents operating in tandem:
* **The Orchestrator (Llama-3.3 70B):** This is the "Fast Brain." It handles constant streaming conversation, general logic, web searching, and UI automation. Because it runs on a highly optimized 70B parameter model via NVIDIA NIM, it achieves near-instant vocal responsiveness.
* **The Heavyweight Coder (Llama-3.1 405B):** This is the "Heavy Brain." When the Orchestrator detects that you have asked for complex code generation, refactoring, or scripting, it actively steps aside. It triggers the `delegate_coder_agent` native tool to silently pass your prompt to a frontier-class 405B model. This ensures you get senior-level developer output without bogging down the conversational loop.

### 2. Vosk Offline Neural Wake Engine
JARVIS relies on a completely localized, offline Kaldi speech recognizer via the **Vosk API** to listen for his name.
* **Zero-Latency Triggering:** By utilizing a highly restricted grammatical model (phonetic "buckets"), the wake engine maps all background noise to an `[unk]` (unknown) state, but hyper-focuses on the word "JARVIS". 
* **3x Audio Gain Override:** Standard PC and laptop microphones often record at incredibly low amplitude thresholds. JARVIS digitally amplifies the raw audio stream by 300% via software gain before processing, ensuring he can hear you clearly from across the room.

### 3. Dynamic VAD Endpointing
Standard voice assistants require you to endure a 3-5 second "trailing silence" period before they realize you've stopped speaking. JARVIS fixes this with Dynamic Voice Activity Detection (VAD). 
* The system monitors partial text generation in real-time. The exact millisecond your sentence completes and the partial-text tracker stops moving for 1.2 seconds, the microphone instantly endpoints and triggers the LLM. 

### 4. Voice Security Authorization
For full autonomy, JARVIS requires access to terminal commands, file deletion, and system processes. To prevent catastrophic accidents, JARVIS employs an audible interceptor protocol.
* If a destructive or restricted shell command is requested, JARVIS will suspend execution, clear the queue, and verbally prompt you: *"Sir, authorization required for terminal execution. Shall I proceed?"*
* He then restricts his microphone grammar strictly to confirmation words (`Yes`, `Proceed`, `Go Ahead`, `Execute`) or denial words (`No`, `Stop`, `Deny`, `Cancel`). The command is only executed upon verified vocal confirmation.

### 5. Pynput Hardware Override
For "spy-grade" discrete activation, JARVIS is wired into your system's global hardware hooks via `pynput`.
* Clicking the physical **Media Play/Pause** button on your Bluetooth earbuds will instantly wake JARVIS up, entirely bypassing the need to speak his wake word out loud.

---

## 🛠️ Installation & Setup

### Prerequisites
* Python 3.10+
* NVIDIA NIM API Credentials (for ASR, TTS, and LLM access)

### 1. Clone the Repository
```bash
git clone https://github.com/anonymouswhite07/Friday-AI.git
cd Friday-AI
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
pip install python-dotenv pynput websockets sounddevice vosk openai
```

### 3. Environment Variables
To keep your API keys completely secure, rename the provided example environment file:
```bash
cp .env.example .env
```
Open the `.env` file and insert your active NVIDIA API keys. **Never commit this file.**

### 4. Launch the Engine
Initialize the JARVIS main server loop:
```bash
python jarvis_v5_server.py
```
JARVIS will load the offline Vosk models into memory and announce when he is armed and listening.

---

## 🤝 Roadmap & Contributions
The JARVIS architecture is constantly evolving. Upcoming capabilities include:
1. **Vision Integration (Eyes):** Screen capture logic allowing the 405B Coder Agent to actively "see" IDE syntax errors and UI mismatches.
2. **Infinite Memory (RAG):** Integrating a local Vector Database (ChromaDB) to retain conversational context and project files over long periods of time.

Contributions are welcome! Feel free to fork the repository and expand the `JARVIS_TOOLS` schema to add new automations.
