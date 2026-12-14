# VivaBuddy — Adaptive Voice & Text AI Viva Examiner

Built for **Merry Shipmas 2026** (Fetch.ai Main Challenge + Nebius Token Factory + Shelled AI Power-Ups).

VivaBuddy helps college students ace vivas and exams: paste your notes or project README, face a 5-question adaptive AI examiner that catches bluffs and cross-questions weak spots in under 20 seconds, and receive a shareable weak-spot scorecard with 5 examiner trap questions.

## Architecture & Hackathon Integrations

- **Fetch.ai (`ASI:One` + Agentverse):** `agent.py` implements `AgentChatProtocol` (`uagents_core.contrib.protocols.chat`) so students can hire VivaBuddy directly in ASI:One with stateful multi-turn cross-questioning and sub-10s replies.
- **Nebius Token Factory (Open Model):** `engine.py` calls Nebius Token Factory (`https://api.tokenfactory.nebius.com/v1/`) using the OpenAI-compatible SDK (`NEBIUS_MODEL`, default `thinkingmachines/Inkling-2-Small`) and surfaces the **live model ID and exact response time** on every turn and scorecard.
- **Shelled AI (Power-Up Feature):** Companion Shareable Viva Scorecard UI & weak-spot viewer.

## Quickstart (Local)

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Add your NEBIUS_API_KEY and AGENT_SEED in .env
```

### 1. Run the Web App & Shareable Scorecard Server
```bash
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```
Open `http://localhost:8000`.

### 2. Run the Fetch.ai ASI:One Agent
```bash
python agent.py
```
Copy the Inspector URL printed in the terminal -> Connect -> **Mailbox** -> open **Agentverse Dashboard** -> click **Chat with Agent** to get your direct **ASI:One** link!

## Example Request to Try in ASI:One
```text
Viva me on Operating Systems Deadlocks (Mutual Exclusion, Hold and Wait, No Preemption, Circular Wait, Banker's Algorithm) — strict mode
```

## Security Note
Never commit `.env` or your `NEBIUS_API_KEY` to GitHub. `.env` is excluded via `.gitignore`.
