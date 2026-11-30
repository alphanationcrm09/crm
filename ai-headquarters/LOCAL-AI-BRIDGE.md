# Local AI bridge setup (Windows)

The private Alpha Nation AI HQ dashboard connects to Ollama on the owner's Windows PC through a loopback-only bridge. Ollama and the bridge are not exposed to the internet or the local network.

## Prerequisites

- Windows 10/11, 64-bit
- Python 3.10 or newer
- Ollama running locally
- Model `qwen2.5:3b` installed

Verify Ollama in PowerShell:

```powershell
ollama --version
ollama list
```

## Start the bridge

1. Download the `ai-headquarters` folder from the private development branch or use the project working copy.
2. Open PowerShell in that folder.
3. Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-AlphaNationAI.ps1
```

The launcher checks Python, the Ollama API and the required model. It creates a cryptographically random 256-bit bearer token in `%LOCALAPPDATA%\AlphaNationAI\bridge-token.txt`, restricts the token file to the current Windows user and SYSTEM, opens the token in Notepad, and starts the bridge.

4. Copy the token from Notepad into the **Local AI runtime → Private access token** field in the private AI HQ dashboard.
5. Select **Connect local AI**.
6. If Chrome asks whether the dashboard may access local network devices, allow that permission for this dashboard.
7. Keep the PowerShell window running while using the local AI. Press Ctrl+C in that window to stop it.

Do not send the token in chat, email, screenshots or source control. Do not share the token file. Use **Disconnect** in the dashboard before closing the bridge.

## Network and security controls

- Ollama listens at `127.0.0.1:11434`.
- The bridge binds only to `127.0.0.1:8765`.
- The browser origin must exactly match `https://alpha-nation-ai-hq.aalphanation.workers.dev`.
- Every API request requires the private bearer token.
- CORS handles the browser's local-network preflight only for the exact dashboard origin.
- The model host setting accepts only plain HTTP loopback addresses.
- No router port-forwarding, LAN binding, public tunnel, reverse proxy or remote Ollama access is supported.
- Keep Cloudflare Access enabled for the dashboard.

## Exposed endpoints

- `GET /health` — configured model and installation status.
- `GET /agents` — eight role profiles, runtime type and execution-disabled status.
- `POST /plan` — return the built-in validated CEO roadmap, or generate a department plan using local Ollama.

There are no endpoints for customer records, CRM writes, calls, SMS, email, payments, policy binding, commission changes or production deployment.

## Verify

The dashboard should report **Connected · local model verified · planning only**. Submit a harmless task such as:

`Prepare a checklist to improve website page speed.`

The dashboard should display a plan and an explicit planning-only notice. This confirms local model connectivity; it does not certify the entire business system or production deployment.

## Limitations

- The AI CEO uses a built-in validated 30-day operating playbook; seven specialist roles share one local Ollama model.
- The computer, Ollama and bridge must remain on while local AI is in use.
- The task queue is browser-local and is not a shared cloud task registry.
- All business, customer, compliance and financial actions remain human-approved.
- Never send customer-level or sensitive insurance data to this local model.
