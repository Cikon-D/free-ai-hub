# Free AI Hub

A tiny **local-first** chat and OpenAI-compatible gateway for legitimate free AI tiers.

- Chat UI at `http://127.0.0.1:8790/`
- OpenAI-compatible API at `http://127.0.0.1:8790/v1`
- **Free models only:** paid model IDs are refused in code.
- **Keys stay on your PC:** read from `%USERPROFILE%\.secrets\ai\*.key` or environment variables by the local Python server. They never reach the browser, logs or this repository.
- Zero third-party Python dependencies (standard library only).

> Built and tested on Windows 11, 30 December 2026.

📚 Deep dive with current limits, sources and myth-busting: **[FREE_AI_RESEARCH.md](FREE_AI_RESEARCH.md)**

![Free AI Hub screenshot](screenshot.png)

## Quick start

Double-click `start-free-ai-hub.cmd`, or:

```powershell
python free_ai_hub.py serve
```

The browser opens `http://127.0.0.1:8790/`. Press **Ctrl+C** in the console to stop it.

Other commands:

```powershell
python free_ai_hub.py status
python free_ai_hub.py ask "Explain what you can do" --provider pollinations
```

## Providers

| Provider | Key needed | What is free | Notes |
| --- | --- | --- | --- |
| **Ollama (local)** | No | Every model you have pulled | Runs entirely on this PC. Nothing leaves the machine. |
| **Pollinations Classic** | No | `openai-fast` (Nemotron 3.5 Lightning) | Free anonymous endpoint; Pollinations allows 1 reply per 45 seconds. The hub enforces that gap and tells you when to retry. |
| **OpenRouter** | `openrouter.key` | The current `:free` models (GLM-5.3, Nemotron 3.5, Gemma 4, …) | Only IDs ending in `:free` are accepted. Limits: 20 req/min, 50/day; 1,000/day after $10 lifetime credit. |
| **OrcaRouter** | `orcarouter.key` | `deepseek/deepseek-v4.1-flash-1214-free`, `z-ai/glm-5.3-flash-free`, `orcarouter/free` | OrcaRouter requires an established GitHub account or a paid purchase for its free pool. A new GitHub account may not qualify yet. |

No API key? Pollinations and a local Ollama model work immediately.

## Keys

The server looks for these files, or the equivalent environment variables:

| File in `%USERPROFILE%\.secrets\ai\` | Environment variable |
| --- | --- |
| `openrouter.key` | `OPENROUTER_API_KEY` |
| `orcarouter.key` | `ORCAROUTER_API_KEY` |

Never commit keys, paste them into chat, or store them in a public sheet. Keep the `.secrets` folder private and exclude it from backups you share.

### OpenRouter key

1. Sign in at <https://openrouter.ai/workspaces/default/keys> and choose **New key**.
2. Name it `Agency OS Free`; set a tiny custom credit limit (for example `$0.01`) and **No expiration**.
3. OpenRouter sends an email verification code. Enter it and copy the new `sk-or-...` key.
4. Save it as `%USERPROFILE%\.secrets\ai\openrouter.key`.
5. Reload the hub. The free `:free` models appear.

OpenRouter does not reveal previously created keys again; only create a new one if you no longer have the old value.

## Safety and cost controls

- Binds to `127.0.0.1` only (not reachable from other devices).
- Refuses OpenRouter models that do not end in `:free` and any OrcaRouter model not on the free allowlist.
- Never supplies fallback chains that could spill into paid models.
- Client-side history stays in the browser tab; the server does not save prompts.
- Hub-enforced cooldowns: Pollinations 45 s, OpenRouter 3 s, OrcaRouter 6 s. Short waits are queued; long gaps return a clear message so you can switch to a local Ollama model.
- Network/provider errors are shown as messages; secrets are never returned in responses.

## OpenAI-compatible API

Point any local OpenAI-compatible client at `http://127.0.0.1:8790/v1` and use a model alias from `/v1/models`, for example:

```text
pollinations/openai-fast
ollama/qwen3.5:4b
openrouter/z-ai/glm-5.3:free
orcarouter/deepseek/deepseek-v4.1-flash-1214-free
```

Example:

```powershell
curl http://127.0.0.1:8790/v1/chat/completions `
  -H "Content-Type: application/json" `
  -d '{"model":"pollinations/openai-fast","messages":[{"role":"user","content":"Say hello"}],"stream":false}'
```

Streaming is not implemented; send `stream: false`.

## Free AI reality check (checked 30 December 2026)

- **Claude API:** no free tier and no self-serve trial credits. Prepay from $5. Claude Pro/Max web plans are separate from API access. Some paid Claude plans include API credits; Free does not.
- **OpenAI API:** no free token allowance. The rate-limit docs list a `Free` usage tier for allowed countries, but that is a **$100/month spending ceiling**, not credit, and the current GPT-6 models are not supported on it. Free access to ChatGPT is through its web app and limited Codex features, not the API.
- **GitHub Models:** retired on 30 July 2026 (playground, catalog, inference API and BYOK all gone). Any guide promising free GPT/Claude via GitHub Models is obsolete. GitHub Copilot Free still exists for interactive IDE/CLI use, but it is not an API and auto-selects models.
- **OpenRouter free models:** real and usable, but the `:free` pool contains third-party/open models, not Claude or GPT.
- **OrcaRouter:** a legitimate OpenAI-compatible router with two free open models; its promo credit offers (Claude/GPT deposit matches) were waitlist/unavailable when checked.
- **Free aggregators such as FreeLLMAPI or free-claude-code:** open-source local routing tools, not free Claude. Some rely on consumer-session OAuth or leaked keys — avoid those; they violate provider terms and risk account bans.

**Bottom line:** use free open models here, use Claude/ChatGPT/Gemini web free tiers for their flagship models, and only pay for API credits if you need those models programmatically.

## Files

- `free_ai_hub.py` — server, providers, rate limits, OpenAI-compatible API
- `ui.html` — local chat interface
- `start-free-ai-hub.cmd` — Windows launcher

## License

MIT. Use it, fork it, improve it.
