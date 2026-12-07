# Townlight and TownCompute: future integration ideas

Status: ideas only, written December 6, 2026. Not approved. Do not build until the current Townlight work is finished and Scott approves.

## The two systems

**Townlight** is the city's work system: staff, meetings, records, 311, parks and the public resident website.

- Staff AI today: each city host runs its own local model (Gemma 4 12B, `desktop/runtime/gemma4-model.json`) through an Ollama-style service on `127.0.0.1:15434` (`desktop/runtime/python-services/townlight_runtime/services.py`, `OLLAMA_BASE_URL`, `TOWNLIGHT_CORE_LLM_PROVIDER=ollama`). Staff use it for drafts in Records and Meetings.
- Townlight Core has AI providers for Ollama, OpenAI and Anthropic (`townlight_core/llm/providers/`). The OpenAI provider (`openai.py`) takes an API key but no custom base address, so it cannot point at another OpenAI-style service yet.
- The resident website (`portal/`) has no AI.

**TownCompute** ([forkcommons/towncompute](https://github.com/forkcommons/towncompute)) is a community AI service an organization runs on its own computers.

- A member chat page, a staff dashboard, monthly allowances, usage receipts and backup providers.
- Local machines (LUCID) answer first; paid backup providers answer only when the local machines cannot. A local-only mode keeps every chat on the machine.
- Apps call `/v1/chat/completions` (OpenAI style) with a `tc_` bearer key, or a signed-in session.

## F1: Townlight staff AI uses TownCompute

The first one to do (the smallest change, with the most value).

- Townlight staff AI calls the city's TownCompute instead of a model on each city host.
- The city gets one AI service for all departments: bigger models, shared machines, one place to see use and cost.
- Each Townlight department gets its own `tc_` key, so TownCompute's allowances and receipts show AI use per department.
- Townlight's own local model stays as the fallback. If TownCompute is down or not set up, nothing changes for staff (an upgrade changes nothing).
- Likely change: let Core's OpenAI-style provider take a base address and key; add a setting that picks "local model" or "TownCompute"; record which one answered.

## F2: Residents get AI through TownCompute

- The Townlight resident website stays plain web pages, with no AI inside it.
- It adds an "Ask the city AI" link to TownCompute's member chat page.
- Townlight keeps the city's records. TownCompute runs the AI and carries the heavy graphics card load. The two jobs stay apart.

## F3: The city AI answers from approved public content

- Townlight already publishes approved public items (meetings, agendas, news, open data), each with a receipt and a version.
- TownCompute could use only that approved public content to answer residents, and link to the source.
- The AI answers from official, approved city facts. It never sees staff drafts or private records.

## F4: One sign-in for staff

- Staff sign in once and use both systems.
- This is larger work. Neither project has shared sign-in today.

## Before any of this starts

- Finish the current Townlight work (Phase 2 and its end steps).
- Scott approves which idea to start.
- Check TownCompute's state again at that time. This note reflects its README and architecture document on December 6, 2026.
