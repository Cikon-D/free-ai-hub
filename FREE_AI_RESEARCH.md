# Free AI API research — 30 December 2026

This is the evidence behind Free AI Hub. The short version: **there is no legitimate free Claude API, and no free OpenAI GPT API allowance.** There are real free tiers for open models, plus a few free web/IDE products. Anything promising free Claude Opus/GPT-5 keys through a hosted proxy, leaked keys or a consumer-session bridge is either not what it claims or violates provider terms.

## What is genuinely free

| Provider | What is free | Claude / GPT? | Card? | Limits and catches |
| --- | --- | --- | --- | --- |
| **Ollama (local)** | Any model you pull onto your PC | No (open models such as Qwen, Llama, Gemma) | No | Uses your CPU/RAM/GPU; no per-token bill. This is what Free AI Hub uses by default. |
| **Pollinations Classic** | `openai-fast` (backend observed: Nemotron 3.5 Lightning) | No | No | Free anonymous endpoint; observed **1 reply per 45 seconds**. Legacy endpoint, could change. |
| **OpenRouter** | 14 `:free` models (GLM-5.3, Nemotron 3.5, Gemma 4, …) | No | No | 20 req/min; 50/day; 1,000/day after **$10 lifetime credits**. More accounts/keys do not reset limits. |
| **OrcaRouter** | `deepseek/deepseek-v4.1-flash-1214-free`, `z-ai/glm-5.3-flash-free`, `orcarouter/free` | No | No | 10 RPM / 50 per day; free pool needs an **established GitHub account** or paid purchase. New accounts may not qualify. Promo deposits for Claude/GPT were waitlist-only when checked. |
| **Google AI Studio / Gemini API** | Gemini free tier (per-model limits in AI Studio) | No | No | Free-tier content is used to improve Google products; daily limits vary by model. No free access to paid frontier tiers. |
| **Groq** | Open-weight models (`openai/gpt-oss-120b`/`20b`, Qwen) | No proprietary GPT/Claude | No | Free-plan limits per model, e.g. around 10 RPM / 100 RPD / 200K tokens per day. |
| **Cohere** | Trial key: Command, North Mini Code, etc. | No | No | About 20 req/min, 1,000 API calls/month. |
| **NVIDIA NIM** | Prototype access to Nemotron, DeepSeek, Qwen, gpt-oss | No | No | Up to around 40 RPM on many models; prototype only, endpoints rotate. |
| **Cloudflare Workers AI** | ~10,000 Neurons/day | No | No | Small daily compute budget; some models need Workers Paid. |

## What is not free (despite what videos say)

| Claim | Reality |
| --- | --- |
| “Free Claude API” | Anthropic has **no free API tier** and no self-serve trial credits; API is prepaid from about $5. Claude Pro/Max web plans do not include API credits. Paid Max/Ultra/Team plans get separate monthly API credits. |
| “Free GPT API” / “free OpenAI API key” | OpenAI does not give free API tokens. The API rate-limit docs list a `Free` usage tier for allowed countries, but that is a **$100/month spending ceiling**, not credit; current GPT-6 model pages do not support the Free tier. ChatGPT Free includes limited Codex features and web chat, not API access. |
| “Free Claude/GPT via GitHub Models” | **GitHub Models was retired on 30 July 2026** — playground, model catalog, inference API and BYOK are gone. GitHub Copilot Free still exists for interactive IDE/CLI use, but it is not an API and auto-selects models. |
| “Claude Code on 7.4B free tokens” / “free-claude-code” / “FreeLLMAPI” | These are local routing projects. They send Claude-named requests to free open models (or, in risky variants, try to wrap consumer subscriptions). The “Claude” label is cosmetic; some use consumer OAuth and risk account bans. Avoid the latter. |
| Shared-key repos / free GPT-5.5 proxies | Stolen or pooled API keys. Using them violates provider terms and can get accounts banned. Never use them. |
| OpenAI API because “your ChatGPT plan includes credits” | Only eligible paid OpenAI plans (e.g. Pro/Business) get monthly API credits; Free and Plus do not. |
| Cash prizes or student discounts that require fake eligibility | Fraud; not used here. GitHub Student Developer Pack only applies to genuinely enrolled, verified students. |

## Legitimate free “pro-feeling” tools (not APIs)

- **ChatGPT Free** — web chat and limited Codex CLI/IDE access; plan-dependent limits.
- **Claude Free** — web chat; no API.
- **Gemini web** — free; Gemini API has a separate free tier at AI Studio.
- **GitHub Copilot Free** — limited completions/chat and agent mode; auto-selected models only, not an API.
- **Google Antigravity / Orca ADE** — free agent orchestration shells that use your own model accounts or keys; they do not make Claude/GPT free.

## How Free AI Hub applies this

1. **Ollama** runs local models privately; no key, no rate limit.
2. **Pollinations** adds one free cloud model with no key; the hub enforces its 45-second gap.
3. **OpenRouter `:free`** unlocks when a key is saved as `%USERPROFILE%\.secrets\ai\openrouter.key`; paid model IDs are rejected by the hub.
4. **OrcaRouter free** unlocks when a key is saved as `%USERPROFILE%\.secrets\ai\orcarouter.key` **and** the account is eligible; paid IDs are rejected.
5. The hub never creates fallback chains to paid models. It cannot spend money on your behalf.

## Sources checked

- OpenRouter limits: <https://openrouter.ai/docs/api_reference/limits>
- OpenRouter live model list: <https://openrouter.ai/api/v1/models> (checked 30 Dec 2026: 491 models, 14 `:free`)
- OrcaRouter free models: <https://docs.orcarouter.ai/routing/free-models> · offers: <https://www.orcarouter.ai/offers>
- GitHub Models retirement: <https://blog.github.com/changelog/2026-07-30-github-models-is-now-retired/>
- GitHub Copilot plans: <https://docs.github.com/en/copilot/get-started/plans>
- OpenAI rate limits / usage tiers: <https://developers.openai.com/api/docs/guides/rate-limits>
- OpenAI supported countries (Tunisia is listed): <https://help.openai.com/en/articles/5347006-openai-api-supported-countries-and-territories>
- Anthropic API credits for subscribers: <https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers>
- Google AI Studio keys and pricing: <https://aistudio.google.com/apikey> · <https://aistudio.google.com/docs/pricing>
- Pollinations quick start: <https://gen.pollinations.ai/docs/tag/quick-start>
- Groq rate limits: <https://console.groq.com/docs/rate-limits>
- Orca ADE (free orchestration, bring your own accounts): <https://github.com/stablyai/orca>

Limits change. Re-check provider pricing/limits pages before relying on a number.
