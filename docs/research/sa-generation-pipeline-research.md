# Research: Automated Situation Analysis Generation Pipeline

**Date:** 22 April 2026
**Goal:** Replace manual ChatGPT copy-paste with a local Python pipeline using the OpenAI API to produce long-form, web-grounded situation analysis reports.

---

## Problem Statement

Currently the workflow is:
1. Prepare template + LLM prompt manually
2. Paste into ChatGPT UI
3. Copy output, clean artifacts, insert maps via `improve_report.py`

**Issues:** No reproducibility, no version control on LLM interactions, manual web search, copy-paste artifacts, ChatGPT context window limitations, no ability to chain steps.

---

## Approach Options (Ranked by Fit)

### Option A: Responses API + Web Search Tool (RECOMMENDED)

**What it is:** OpenAI's new Responses API (`client.responses.create()`) replaces Chat Completions. It natively supports built-in tools including `web_search`, making the model an agentic web researcher within a single API call.

**Why it fits:**
- Model can autonomously search the web for ReliefWeb reports, local media, government sources
- Domain filtering lets us restrict to trusted sources (reliefweb.int, gov.fm, abc.net.au, rnz.co.nz, etc.)
- Inline citations returned automatically (URLs, titles, positions)
- Reasoning effort knob (`none` → `xhigh`) controls depth vs. speed
- Supports `previous_response_id` for chaining multi-turn conversations
- 128K output tokens, 1M context window (gpt-5.4)
- Structured Outputs via `text.format` for enforcing JSON schema if needed
- **No RAG infrastructure needed** — web search IS the retrieval

**Key API details:**
```python
from openai import OpenAI
client = OpenAI()

response = client.responses.create(
    model="gpt-5.4",  # or gpt-5.4-mini for cost savings
    reasoning={"effort": "high"},
    tools=[
        {
            "type": "web_search",
            "filters": {
                "allowed_domains": [
                    "reliefweb.int",
                    "gov.fm",
                    "abc.net.au",
                    "rnz.co.nz",
                    "pacificislandtimes.com",
                    "mvariety.com",
                    "guampdn.com",
                    "islandsbusiness.com",
                    "iom.int",
                    "unocha.org"
                ]
            }
        }
    ],
    input=[
        {"role": "developer", "content": "<system prompt with template + severity data>"},
        {"role": "user", "content": "<LLM prompt with all instructions>"}
    ],
    max_output_tokens=65000,
)

print(response.output_text)  # Full situation analysis with inline citations
```

**Models & Pricing (as of April 2026):**

| Model | Input | Output | Context | Max Output | Best For |
|---|---|---|---|---|---|
| `gpt-5.4` | $2.50/MTok | $15/MTok | 1M | 128K | Best quality, complex reasoning |
| `gpt-5.4-mini` | $0.75/MTok | $4.50/MTok | 400K | 128K | Good balance cost/quality |
| `gpt-5.4-nano` | $0.20/MTok | $1.25/MTok | 400K | 128K | Cheapest, simple tasks |

**Estimated cost per SA generation:** ~$0.50–$2.00 with gpt-5.4-mini (prompt ~15K tokens + output ~30K tokens + reasoning tokens).

**Pros:**
- Single API call can produce the entire report
- Web search built-in — no separate search API needed
- Citations automatic — no artifact cleanup
- Reasoning models for better analytical quality
- Streaming support for progress visibility
- Stateful: chain responses with `previous_response_id`

**Cons:**
- Web search capped at 128K context window
- Domain filtering limited to 100 domains
- Can't guarantee specific URLs will be found

---

### Option B: Deep Research API

**What it is:** Specialized models (`o3-deep-research`, `o4-mini-deep-research`) that conduct autonomous multi-step research — browsing hundreds of sources, analyzing data, producing comprehensive reports.

**Why it's interesting:**
- Purpose-built for exactly this use case (research + long-form report)
- Can browse 100+ pages autonomously
- Supports web search + file search (vector stores) + code interpreter
- Ideal for "find everything about Typhoon Sinlaku in Chuuk" type queries

**Key API details:**
```python
response = client.responses.create(
    model="o3-deep-research",  # or o4-mini-deep-research
    background=True,  # recommended — runs for minutes
    tools=[
        {"type": "web_search_preview"},
        {"type": "code_interpreter", "container": {"type": "auto"}}
    ],
    input="<detailed research prompt>",
    max_tool_calls=50,  # control cost/depth
)
```

**Best practices:**
- Use `background=True` — deep research takes 5–30 minutes
- Use webhooks to get notified when done
- Pre-process prompt with a fast model (gpt-4.1) for clarification/enrichment
- `max_tool_calls` controls cost and latency

**Pros:**
- Highest quality research output
- Browses hundreds of sources autonomously
- Can use code interpreter for data analysis (IDA data!)
- Perfect for the "triangulate across sources" requirement

**Cons:**
- Takes 5–30 minutes per run
- Higher cost (deep research models premium pricing)
- Background mode incompatible with ZDR
- Less control over intermediate steps
- Can't easily enforce template structure

---

### Option C: Multi-Step Pipeline (Chained Responses API)

**What it is:** Break the SA generation into discrete steps, each a separate API call chained via `previous_response_id`.

**Proposed pipeline:**

```
Step 1: Web Research (Responses API + web_search)
  → Search ReliefWeb, local media, government sources
  → Output: structured data extraction (JSON)

Step 2: IDA Data Analysis (Responses API + file input)
  → Ingest IDA CSV data
  → Output: municipality-level damage summary

Step 3: Section-by-Section Drafting (Responses API)
  → For each template section, generate content
  → Input: research data + template section + severity data
  → Output: completed section text

Step 4: Assembly & Quality Check (Responses API)
  → Combine all sections
  → Verify severity ratings unchanged
  → Check all citations present
  → Output: final markdown document

Step 5: Post-Processing (Local Python)
  → Convert markdown → docx via python-docx
  → Insert maps from output/maps/
  → Apply formatting via improve_report.py
  → Export final .docx + .pdf
```

**Pros:**
- Most control over each step
- Can validate severity data between steps
- Can retry individual steps on failure
- Cheaper per step (smaller context)
- Can mix models (cheap model for extraction, expensive for analysis)

**Cons:**
- More complex to implement
- More API calls = more latency
- Need to manage state between steps
- Risk of losing context across steps

---

### Option D: OpenAI Agents SDK

**What it is:** Python SDK for building multi-agent workflows with orchestration, tool calling, handoffs, and guardrails.

```python
from agents import Agent, Runner

research_agent = Agent(
    name="Researcher",
    model="gpt-5.4",
    instructions="Search for humanitarian data on Typhoon Sinlaku in Chuuk...",
    tools=[web_search_tool]
)

writer_agent = Agent(
    name="Writer",
    model="gpt-5.4",
    instructions="Draft situation analysis sections using provided data...",
    tools=[]
)

orchestrator = Agent(
    name="Coordinator",
    model="gpt-5.4-mini",
    instructions="Coordinate research and writing for the SA report...",
    handoffs=[research_agent, writer_agent]
)

result = Runner.run_sync(orchestrator, input="Generate Chuuk SA report...")
```

**Pros:**
- Clean separation of concerns (research vs. writing vs. QA)
- Built-in orchestration and handoffs
- Guardrails for validation (e.g., severity unchanged check)
- Tracing and observability built-in

**Cons:**
- Most complex to build
- Overhead for a single-report workflow
- Agent coordination adds latency
- Overkill unless generating many reports

---

## Recommendation

### Start With: **Option A (Responses API + Web Search)** → Evolve to **Option C (Multi-Step Pipeline)**

**Phase 1 — Minimum Viable Pipeline (1 script):**

Create `scripts/generate_sa.py`:
1. Read template markdown + LLM prompt markdown
2. Send to Responses API with `web_search` tool enabled
3. Receive full situation analysis with citations
4. Save as markdown
5. Convert to docx using existing `improve_report.py`

```
python scripts/generate_sa.py \
  --event sinlaku-chuuk \
  --template docs/cyclone-sinlaku-Chuuk/Chuuk_Situation_Analysis_Template.md \
  --prompt docs/cyclone-sinlaku-Chuuk/LLM_Prompt_Chuuk_SA.md \
  --model gpt-5.4-mini \
  --reasoning-effort high \
  --output output/sinlaku-fsm/text/chuuk_sa_draft.md
```

**Phase 2 — Enhanced Pipeline:**
- Add IDA data ingestion (CSV → structured summary)
- Add severity validation step (verify output doesn't change severity)
- Add section-by-section generation for longer reports
- Add deep research mode for comprehensive sourcing

**Phase 3 — Multi-Event Support:**
- Config-driven: `config/events.json` defines event parameters
- Batch generation across events
- Automated map insertion
- Quality scoring / comparison

---

## Implementation Sketch — Phase 1

```python
"""generate_sa.py — Generate a Situation Analysis using OpenAI Responses API."""

import argparse
import json
from pathlib import Path
from openai import OpenAI

def generate_sa(template_path, prompt_path, model, reasoning_effort, output_path,
                allowed_domains=None):
    client = OpenAI()
    
    template = Path(template_path).read_text(encoding="utf-8")
    prompt = Path(prompt_path).read_text(encoding="utf-8")
    
    # Default humanitarian source domains
    if allowed_domains is None:
        allowed_domains = [
            "reliefweb.int", "gov.fm", "abc.net.au", "rnz.co.nz",
            "pacificislandtimes.com", "mvariety.com", "guampdn.com",
            "islandsbusiness.com", "iom.int", "unocha.org", "unicef.org",
            "who.int", "ifrc.org", "fema.gov", "kaselehliepress.com"
        ]
    
    tools = [
        {
            "type": "web_search",
            "filters": {"allowed_domains": allowed_domains}
        }
    ]
    
    response = client.responses.create(
        model=model,
        reasoning={"effort": reasoning_effort, "summary": "auto"},
        tools=tools,
        input=[
            {
                "role": "developer",
                "content": (
                    "You are a humanitarian information analyst. "
                    "Use the following template structure EXACTLY. "
                    "DO NOT modify any pre-filled severity data.\n\n"
                    f"## TEMPLATE:\n\n{template}"
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        max_output_tokens=65000,
    )
    
    # Save output
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(response.output_text, encoding="utf-8")
    
    # Save metadata
    meta = {
        "model": response.model,
        "status": response.status,
        "usage": {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "total_tokens": response.usage.total_tokens,
        },
        "response_id": response.id,
    }
    meta_path = output.with_suffix(".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    
    print(f"SA generated: {output_path}")
    print(f"Tokens: {meta['usage']['input_tokens']} in / {meta['usage']['output_tokens']} out")
    print(f"Status: {response.status}")
    
    return response

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate Situation Analysis")
    parser.add_argument("--template", required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--model", default="gpt-5.4-mini")
    parser.add_argument("--reasoning-effort", default="high",
                        choices=["none", "minimal", "low", "medium", "high", "xhigh"])
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    
    generate_sa(args.template, args.prompt, args.model, args.reasoning_effort, args.output)
```

---

## Dependencies to Add

```
# Add to requirements.txt
openai>=1.60
```

---

## Key Technical Decisions

| Decision | Choice | Rationale |
|---|---|---|
| API | Responses API (not Chat Completions) | Better reasoning, built-in web search, stateful chaining |
| Web search | Built-in `web_search` tool | No separate search API; model decides when/what to search |
| Model | `gpt-5.4-mini` default, `gpt-5.4` for final | Cost vs quality tradeoff |
| Reasoning | `high` effort | Complex analytical task needs deeper reasoning |
| RAG | NOT needed | Web search tool replaces RAG for live sources; template/severity passed as context |
| Output format | Markdown → docx | Existing `improve_report.py` handles docx conversion |
| Severity protection | Developer role message + post-validation | Ensures LLM doesn't alter severity ratings |

---

---

## Alternative Provider Analysis

### Anthropic Claude API

**Models (as of April 2026):**

| Model | Input | Output | Context | Max Output | Key Features |
|---|---|---|---|---|---|
| Claude Opus 4.7 | $5/MTok | $25/MTok | 1M | 128K | Best reasoning, adaptive thinking only |
| Claude Opus 4.6 | $5/MTok | $25/MTok | 1M | 128K | Fast mode available (6x premium) |
| Claude Sonnet 4.6 | $3/MTok | $15/MTok | 1M | 64K | Extended + adaptive thinking |
| Claude Haiku 4.5 | $1/MTok | $5/MTok | 200K | 64K | Cheapest, high-volume tasks |

**Web Search Tool:** Claude has a built-in server-side `web_search_20260209` tool and a `web_fetch_20260209` tool. Web search costs **$10 per 1,000 searches** (plus standard token costs). Web fetch is free (token costs only). Usage tracked via `server_tool_use.web_search_requests` in response.

**Extended/Adaptive Thinking:** Opus 4.7 uses adaptive thinking (`thinking: {type: "adaptive"}`), where the model dynamically decides how much reasoning to apply. Budget can be set via `budget_tokens`. Thinking tokens are billed but output is summarized. Supports interleaved thinking with tool calls.

**Prompt Caching:** Reduces cost for repeated context. Cache reads cost 10% of standard input price. 5-minute cache (1.25x write) and 1-hour cache (2x write) options.

**Batch API:** 50% discount on both input and output tokens for async processing.

**For SA generation:**
```python
import anthropic

client = anthropic.Anthropic()
response = client.messages.create(
    model="claude-sonnet-4-6-20260514",
    max_tokens=64000,
    thinking={"type": "adaptive"},
    tools=[{"type": "web_search_20260209"}],
    messages=[
        {"role": "user", "content": "<template + prompt>"}
    ]
)
```

**Pros:**
- 1M context window handles very long templates + research
- Web search + web fetch built-in (similar to OpenAI's approach)
- Adaptive thinking auto-scales reasoning depth
- Prompt caching saves money on repeated template contexts
- Available on AWS Bedrock, Google Vertex AI, Microsoft Foundry

**Cons:**
- No domain filtering on web search (unlike OpenAI's `allowed_domains`)
- Web search more expensive ($10/1K searches vs OpenAI included in token cost)
- No equivalent to OpenAI's Deep Research mode
- No `previous_response_id`-style stateful chaining (must manage context manually)
- Claude Managed Agents is new — less mature than OpenAI Agents SDK

---

### Google Gemini API + Deep Research Agent

**Models (as of April 2026):**

| Model | Input | Output | Context | Grounding Cost | Best For |
|---|---|---|---|---|---|
| Gemini 3.1 Pro Preview | $2/MTok | $12/MTok | — | $14/1K searches | Most capable, agentic |
| Gemini 3 Flash Preview | $0.50/MTok | $3/MTok | — | $14/1K searches | Fast + intelligent |
| Gemini 2.5 Pro | $1.25/MTok | $10/MTok | — | $35/1K prompts | Complex reasoning |
| Gemini 2.5 Flash | $0.30/MTok | $2.50/MTok | 1M | $35/1K prompts | Best price-performance |
| Gemini 2.5 Flash-Lite | $0.10/MTok | $0.40/MTok | — | $35/1K prompts | Budget option |

**Grounding with Google Search:** Gemini models support "Grounding with Google Search" as a built-in tool. Gemini 3 models: 5,000 free prompts/month, then $14/1K search queries. Gemini 2.5 models: 1,500 free RPD, then $35/1K grounded prompts. Each grounded prompt may trigger multiple Google Search queries.

**Deep Research Agent (KEY DIFFERENTIATOR):**

The Gemini Deep Research Agent is a purpose-built research agent accessible via the Interactions API. Two versions:

- `deep-research-preview-04-2026`: Speed-optimized, ~$1–$3 per task
- `deep-research-max-preview-04-2026`: Max comprehensiveness, ~$3–$7 per task

**Features:**
- Autonomous multi-step: Plan → Search → Read → Iterate → Output
- Collaborative planning: review/refine research plan before execution
- Visualization: agent generates charts/graphs (`visualization: "auto"`)
- Tools: Google Search, URL Context, Code Execution, MCP servers, File Search
- Streaming with thought summaries and reconnection support
- Multimodal inputs: images, PDFs, documents
- Follow-up questions via `previous_interaction_id`
- Steerability: format instructions in prompt (sections, tables, tone)
- Max research time: 60 minutes (most complete in ~20 min)

```python
from google import genai

client = genai.Client()

interaction = client.interactions.create(
    input="Research the humanitarian impact of Typhoon Sinlaku on Chuuk State, FSM. "
          "Format as a situation analysis with sections: Overview, Impact, Needs, Response.",
    agent="deep-research-preview-04-2026",
    agent_config={
        "type": "deep-research",
        "thinking_summaries": "auto",
        "visualization": "auto",
        "collaborative_planning": True,
    },
    background=True,
)

# Poll for results
while True:
    result = client.interactions.get(interaction.id)
    if result.status == "completed":
        print(result.outputs[-1].text)
        break
    time.sleep(10)
```

**Pros:**
- Deep Research Agent is most directly comparable to our use case
- Collaborative planning allows reviewing research direction before execution
- Visualization can generate charts for data (IDA analysis)
- MCP server support for connecting to custom data sources
- File Search for ingesting local documents alongside web research
- Google Search grounding provides high-quality web results
- Gemini 3 models have free tier for development/testing
- OpenAI-compatible API available for easier migration

**Cons:**
- Deep Research is async-only (background=True required), takes minutes
- No structured output support in Deep Research Agent
- Beta status — features and schemas may change
- Deep Research pricing is per-task, variable and less predictable
- No domain filtering (Google Search results are unfiltered)
- Less control over intermediate steps than OpenAI Responses API

---

### DeepSeek API

**Models (as of April 2026):**

| Model | Input (Cache Miss) | Input (Cache Hit) | Output | Context | Max Output |
|---|---|---|---|---|---|
| deepseek-chat (V3.2 non-thinking) | $0.28/MTok | $0.028/MTok | $0.42/MTok | 128K | 8K |
| deepseek-reasoner (V3.2 thinking) | $0.28/MTok | $0.028/MTok | $0.42/MTok | 128K | 64K |

**Key characteristics:**
- **OpenAI-compatible API** — uses the same SDK with a different base_url
- **10–60x cheaper** than OpenAI/Claude/Gemini for token costs
- Supports JSON output, tool calls (chat model), chat prefix completion
- Reasoning model outputs Chain-of-Thought (`reasoning_content`) separately
- Built-in caching (cache hits are 10x cheaper)
- **No built-in web search tool** — must use external search APIs
- **No domain filtering** capability
- **No deep research mode**
- Function calling supported in `deepseek-chat` but NOT in `deepseek-reasoner`

```python
from openai import OpenAI

client = OpenAI(
    api_key="<DeepSeek API Key>",
    base_url="https://api.deepseek.com"
)

response = client.chat.completions.create(
    model="deepseek-reasoner",  # or deepseek-chat
    messages=[
        {"role": "user", "content": "<template + prompt>"}
    ]
)

# Access reasoning chain
reasoning = response.choices[0].message.reasoning_content
answer = response.choices[0].message.content
```

**For SA generation:** DeepSeek could be useful as a **secondary/drafting model** due to extremely low cost, but its lack of web search means it can't do web-grounded research autonomously. Would need to be paired with a separate search step (e.g., pre-fetch data with Brave/Tavily, then pass to DeepSeek for synthesis).

**Pros:**
- Extremely cheap (10–60x less than alternatives)
- OpenAI SDK compatible — near-zero migration effort
- Strong reasoning capabilities (V3.2)
- Aggressive caching reduces repeat costs

**Cons:**
- **No web search tool** — cannot do grounded research autonomously
- 8K max output for chat model (too short for full SA reports)
- 64K max output for reasoner (adequate but no web search)
- No domain filtering capability
- Service reliability concerns (China-based, occasional outages)
- No deep research or agent features
- Function calling not available in reasoning mode

---

### Other Notable Options

**Perplexity API:**
- Purpose-built for search-augmented generation
- Sonar Pro model ($3/MTok input, $15/MTok output) with built-in web search
- Sonar Deep Research for multi-step research ($5/MTok input, $25/MTok output, ~$5/query)
- Excellent for research tasks but limited output control
- No domain filtering; limited template adherence capability
- Best used as a research-phase tool feeding into a drafting model

**Qwen (Alibaba):**
- OpenAI-compatible API, very low cost
- Strong multilingual capabilities
- No built-in web search tool
- Similar limitations to DeepSeek for autonomous research

**Mistral:**
- European alternative, competitive pricing
- Le Chat has web search but API web search support is limited
- Good for text generation but not purpose-built for research workflows

---

## GitHub Ecosystem Analysis

### Key Open-Source Projects (April 2026)

#### 1. u14app/deep-research ⭐ 4,600+
**URL:** https://github.com/u14app/deep-research

Multi-LLM deep research web app that generates comprehensive reports using iterative web search and AI analysis.

- **Architecture:** "Thinking" model (plans research) + "Task" model (executes searches/reads)
- **LLM Support:** Gemini, OpenAI, Anthropic, DeepSeek, Grok, Mistral, Ollama (local)
- **Search Support:** Searxng, Tavily, Firecrawl, Exa, Bocha, Brave
- **Output:** Markdown reports with citations, generated in ~2 minutes
- **Features:** SSE API, MCP server, multi-language support
- **Tech Stack:** Next.js 15, TypeScript
- **Relevance:** Demonstrates the "thinking + task" model split pattern for research. Recommends Gemini as default for best results. Shows that the multi-provider approach works well in practice.

#### 2. jkudish/librarium ⭐ 118
**URL:** https://github.com/jkudish/librarium

Multi-provider deep research CLI that fans out queries to 18 providers in parallel across 3 tiers.

- **Tier 1 (Deep Research):** Perplexity Sonar Deep, OpenAI Deep o3/o4-mini, Gemini Deep
- **Tier 2 (AI-Grounded Search):** Perplexity Sonar Pro, Brave AI, Exa, You.com, Kagi
- **Tier 3 (Raw Search):** Brave, Jina, SearchAPI, SerpAPI, Tavily, Firecrawl
- **Modes:** sync, async, mixed; provider fallback; custom providers
- **Relevance:** Shows the value of combining multiple search sources for comprehensive coverage. The tiered approach (deep → grounded → raw) is a useful pattern.

#### 3. Dicklesworthstone/guide_to_openai_response_api_and_agents_sdk
**URL:** https://github.com/Dicklesworthstone/guide_to_openai_response_api_and_agents_sdk

Comprehensive guide covering the entire OpenAI Responses API and Agents SDK. Key insights:
- Responses API is successor to both Chat Completions and Assistants API
- Assistants API sunset target: **mid-2026** — migration is time-sensitive
- `previous_response_id` enables stateful chaining without managing context
- `web_search_preview` tool type for built-in web search
- Agents SDK supports: handoffs, guardrails, function tools, agents-as-tools, deterministic flows, LLM-as-judge patterns
- MCP integration for connecting to external tool servers
- Detailed streaming SSE event documentation

---

## Provider Comparison Matrix

| Feature | OpenAI Responses API | Gemini Deep Research | Claude API | DeepSeek |
|---|---|---|---|---|
| **Built-in Web Search** | ✅ `web_search` tool | ✅ Google Search grounding | ✅ `web_search_20260209` | ❌ None |
| **Domain Filtering** | ✅ Up to 100 domains | ❌ No | ❌ No | ❌ N/A |
| **Deep Research Mode** | ✅ o3/o4-mini-deep-research | ✅ Deep Research Agent | ❌ No equivalent | ❌ No |
| **Reasoning/Thinking** | ✅ Reasoning effort knob | ✅ Thinking budgets | ✅ Extended/adaptive thinking | ✅ Chain-of-thought |
| **Max Output Tokens** | 128K | Variable (report-length) | 128K (Opus) / 64K (Sonnet) | 8K (chat) / 64K (reasoner) |
| **Context Window** | 1M (gpt-5.4) | Managed by agent | 1M (Opus/Sonnet) | 128K |
| **Stateful Chaining** | ✅ `previous_response_id` | ✅ `previous_interaction_id` | ❌ Manual context | ❌ Manual context |
| **Streaming** | ✅ SSE events | ✅ With thought summaries | ✅ SSE events | ✅ SSE events |
| **Structured Output** | ✅ JSON schema | ❌ Not in Deep Research | ✅ Tool use schemas | ✅ JSON output |
| **Collaborative Planning** | ❌ No | ✅ Review/refine plan | ❌ No | ❌ No |
| **MCP Support** | ✅ Via Agents SDK | ✅ Native in Deep Research | ✅ Via Managed Agents | ❌ No |
| **File/Document Input** | ✅ File search, uploads | ✅ Multimodal + File Search | ✅ Document input | ✅ Standard input |
| **Visualization** | ❌ Not built-in | ✅ Chart/graph generation | ❌ Not built-in | ❌ Not built-in |
| **OpenAI SDK Compatible** | ✅ Native | ✅ Compatibility endpoint | ❌ Own SDK | ✅ Compatible |
| **Est. Cost per SA** | $0.50–$2 (Responses) / $5–$15 (Deep) | $1–$7 (Deep Research) | $1–$5 (with search) | $0.05–$0.20 (no search) |
| **Latency** | Seconds (Responses) / 5–30min (Deep) | Minutes (Deep Research) | Seconds (standard) | Seconds |
| **Batch API** | ✅ 50% discount | ✅ Available | ✅ 50% discount | ❌ No |

---

## Updated Recommendation

### Primary: **Option A (OpenAI Responses API + Web Search)** — unchanged

The original recommendation holds. The OpenAI Responses API with `web_search` tool remains the best fit because:
1. **Domain filtering** is critical for humanitarian sourcing (restrict to reliefweb.int, gov.fm, etc.)
2. **Single API call** simplicity aligns with "simple, not over-engineered" goal
3. **Structured output** support ensures template adherence
4. **`previous_response_id`** enables clean multi-turn chaining without managing context
5. Best developer experience with mature SDK and documentation

### Secondary consideration: **Gemini Deep Research Agent**

For events requiring comprehensive research across many sources, the Gemini Deep Research Agent is worth evaluating as an **alternative or supplement**:
- Collaborative planning allows reviewing research strategy before execution
- Better for "find everything about X" exploratory research
- Visualization for data-heavy analyses
- More cost-effective for deep research tasks ($1–$7 vs $5–$15 for OpenAI deep research)
- However: no domain filtering, no structured output, async-only, beta status

### DeepSeek as cost-optimization layer

For budget optimization on non-research tasks (e.g., reformatting, summarizing pre-gathered data, generating boilerplate sections), DeepSeek at $0.28/MTok input is 10x cheaper than alternatives. Could be used in a multi-step pipeline where:
1. OpenAI Responses API does web research (web_search tool)
2. DeepSeek does cost-effective drafting from gathered data

### Not recommended for primary use:
- **Claude:** Good model quality but web search is expensive ($10/1K searches) and lacks domain filtering. Consider if already invested in Anthropic ecosystem.
- **Perplexity:** Excellent research but limited output control. Better as a pre-research step than primary generator.
- **Multi-provider approach** (librarium-style): Interesting for maximum coverage but adds complexity. Only worth it if single-provider web search proves insufficient for Pacific Island sources.

---

## References

- OpenAI Responses API: https://developers.openai.com/api/docs/guides/migrate-to-responses
- OpenAI Reasoning Models: https://developers.openai.com/api/docs/guides/reasoning
- OpenAI Web Search Tool: https://developers.openai.com/api/docs/guides/tools-web-search
- OpenAI Deep Research: https://developers.openai.com/api/docs/guides/deep-research
- OpenAI Agents SDK: https://developers.openai.com/api/docs/guides/agents
- OpenAI Models: https://developers.openai.com/api/docs/models
- Anthropic Claude API: https://platform.claude.com/docs/en/home
- Anthropic Pricing: https://platform.claude.com/docs/en/about-claude/pricing
- Claude Extended Thinking: https://platform.claude.com/docs/en/docs/build-with-claude/extended-thinking
- Google Gemini API: https://ai.google.dev/gemini-api/docs
- Gemini Deep Research Agent: https://ai.google.dev/gemini-api/docs/deep-research
- Gemini Pricing: https://ai.google.dev/gemini-api/docs/pricing
- DeepSeek API: https://api-docs.deepseek.com/
- DeepSeek Pricing: https://api-docs.deepseek.com/quick_start/pricing
- GitHub u14app/deep-research: https://github.com/u14app/deep-research
- GitHub jkudish/librarium: https://github.com/jkudish/librarium
- GitHub Dicklesworthstone guide: https://github.com/Dicklesworthstone/guide_to_openai_response_api_and_agents_sdk
