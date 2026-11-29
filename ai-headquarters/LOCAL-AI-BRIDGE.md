# Local AI bridge setup (Windows)

The dashboard is hosted privately on Cloudflare. Ollama runs on your laptop. This bridge joins them without exposing Ollama to the public internet.

## One-time setup
1. Install Python 3.10+ if it is not already installed.
2. Install Ollama from https://ollama.com/download.
3. Open PowerShell and run: `ollama pull qwen2.5:3b`
4. Generate a private token: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
5. In the `ai-headquarters` folder, start the bridge: `python local_bridge.py --token PASTE_YOUR_GENERATED_TOKEN`
6. Keep that PowerShell window open. In the private AI HQ dashboard, paste the same token into Local AI runtime and select Connect local AI.

The bridge binds to `127.0.0.1:8765` only, checks the exact dashboard origin, and requires the private bearer token. Do not use port forwarding, a public tunnel, or expose port 8765 to your network.

## Verify
- Dashboard status should show the configured model as ready.
- Submit a harmless request such as “Prepare a checklist to improve website page speed”.
- The dashboard should display a plan. It must not send calls, messages, payments, policy changes, or database writes.
- If the bridge reports that the model is missing, run `ollama pull qwen2.5:3b` and retry.

## Limitations
- The laptop and bridge window must stay on while using AI features.
- The first model response can take time on integrated graphics.
- The local model is shared by all eight department profiles; these are not eight separately hosted models.
- The bridge is planning-only and has no business-system write credentials.
- Cloudflare Access must remain enabled.
