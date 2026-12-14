# VivaBuddy — Complete Live Deployment & Merry Shipmas Submission Guide

## Step 1: Tumhe Kya Chahiye (Accounts & Keys)
1. **Nebius Token Factory API Key:**
   - Sign in at `https://tokenfactory.nebius.com/`
   - Check active open models (default in code is `thinkingmachines/Inkling-2-Small`; you can change `NEBIUS_MODEL` in `.env` to any open model active in your project).
   - Create an API key -> paste into `.env` as `NEBIUS_API_KEY`.
2. **GitHub Public Repo:**
   - Create a **PUBLIC** repo named `vivabuddy` on `github.com/mkmushab` (Nebius requires a public GitHub repo!).
   - Push all files from this folder (double-check `.env` is NOT pushed!).
3. **Agentverse Account:**
   - Sign in at `https://agentverse.ai/` with the same account linked to ASI:One.

## Step 2: Deploy Web App Live (Free on Render)
1. Go to `https://render.com` -> **New Web Service** -> connect `github.com/mkmushab/vivabuddy`.
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `uvicorn server:app --host 0.0.0.0 --port $PORT`
4. Add Environment Variables:
   - `NEBIUS_API_KEY` = your Nebius key
   - `NEBIUS_BASE_URL` = `https://api.tokenfactory.nebius.com/v1/`
   - `NEBIUS_MODEL` = `thinkingmachines/Inkling-2-Small` (or your chosen Token Factory model ID)
5. Deploy -> copy your live URL (e.g., `https://vivabuddy.onrender.com`).

## Step 3: Make Fetch.ai Agent Live on ASI:One
1. Set `PUBLIC_APP_URL=https://vivabuddy.onrender.com` in `.env`.
2. Run `python agent.py` (locally for testing, or as a Background Worker on Render/Railway so it stays live 24/7!).
3. Terminal will print your **Agentverse address (`agent1q...`)** and **Inspector link**.
4. Open Inspector link -> Click **Connect** -> select **Mailbox**.
5. Open **Agent Profile** on Agentverse -> set name `VivaBuddy`, handle `@vivabuddy`, description -> click **Chat with Agent** to open your **direct ASI:One link**.
6. Test this exact prompt in ASI:One and verify it finishes in **under 20 seconds**:
   `Viva me on OS Deadlocks — strict mode`
7. Save these 3 things for Fetch.ai submission:
   - Direct ASI:One link
   - Agentverse address (`agent1q...`)
   - Example prompt above

## Step 4: Shelled AI Power-Up ($700 Cash Proof)
1. Open Shelled AI and give it this exact single-feature prompt:
   > "Build a standalone, responsive VivaBuddy Shareable Scorecard & Weak-Spot Viewer web page (HTML/CSS/JS) that takes a JSON viva evaluation (readiness_score, verdict_badge, biggest_bluff, topic_breakdown bars, 5 examiner_traps with collapsible model answers, and a live Nebius model + response-time badge) and lets students copy a share link or download the scorecard."
2. Run what Shelled builds, verify it works, and **take a screenshot of the Shelled session showing both what it built and ran** (NOT just the finished app!).
3. Save the Shelled preview/code link + fill out the private 3-line Shelled feedback form on Merry Shipmas.

## Step 5: Nebius Proof Checklist
- Public GitHub repo URL (`github.com/mkmushab/vivabuddy`) showing `engine.py` with `https://api.tokenfactory.nebius.com/v1/` and `NEBIUS_MODEL`.
- Confirm Token Factory dashboard recorded your token usage after running a real viva.
- Live model name + response time (`Model: ... · 1.8s`) is already shown automatically in both ASI:One replies and the web app!
