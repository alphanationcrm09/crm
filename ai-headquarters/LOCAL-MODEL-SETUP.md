# Local AI model setup

This adapter connects only to Ollama on the same computer. It does not use a paid API or send prompts to a hosted model provider.

## 1. Install Ollama

Install Ollama from https://ollama.com/download for your operating system. Keep Ollama running locally.

## 2. Download a model

Open a terminal and run:

```sh
ollama pull qwen2.5:3b
```

This model download requires disk space and an internet connection. Model performance depends on your computer's RAM and processor. If the computer cannot run it smoothly, use a smaller compatible model and set `ALPHA_OLLAMA_MODEL` to its exact installed name.

## 3. Check the connection

From the `ai-headquarters` directory:

```sh
python model_client.py check
```

The result reports whether the configured model is installed. The default endpoint is `http://127.0.0.1:11434`.

## 4. Use the Python adapter

```python
from model_client import build_plan
plan = build_plan('Review the website SEO and prepare a prioritized improvement plan')
print(plan)
```

Optional environment settings:

```sh
ALPHA_OLLAMA_HOST=http://127.0.0.1:11434
ALPHA_OLLAMA_MODEL=qwen2.5:3b
```

## Safety and current limits

- This is a local model adapter, not an always-on cloud agent.
- It only produces a proposed plan. It cannot execute the plan.
- The adapter rejects non-local Ollama hosts in this milestone.
- Model output is validated before it is returned.
- Do not paste customer personal information, credentials, policy records or payment data into model prompts.
- Keep outbound communication, payments, policy decisions, CRM writes and production deployments under separate human approval.
- Running Ollama requires a compatible computer and electricity. The model is unavailable while that computer is off.