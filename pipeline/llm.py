"""The one place the pipeline talks to an LLM: Claude or a local Ollama model.

Choose with LLM_PROVIDER in .env: "ollama" (free, local) or "anthropic" (Claude).
Every answer is saved to data/llm_cache/, so asking the same thing twice
costs nothing the second time. Run a small test from the project root:
    python -m pipeline.llm
"""

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

load_dotenv()  # puts LLM_PROVIDER and ANTHROPIC_API_KEY from .env into the environment

PROVIDER = os.getenv("LLM_PROVIDER", "ollama")  # "ollama" or "anthropic"
MODELS = {"anthropic": "claude-haiku-5-5", "ollama": "llama3.1"}
if PROVIDER not in MODELS:
    raise ValueError(f"LLM_PROVIDER must be one of {list(MODELS)}, not {PROVIDER!r}.")
MODEL = MODELS[PROVIDER]

MAX_TOKENS = 1024        # hard cap on output tokens (thinking + answer) per call
EFFORT = "low"           # Claude only: less thinking = fewer output tokens
MAX_PROMPT_CHARS = 12_000  # safety net: refuse prompts over ~3,000 tokens
CACHE_DIR = Path("data/llm_cache")


@lru_cache(maxsize=1)
def get_model() -> BaseChatModel:
    """Create the model client once, the first time it is needed."""
    if PROVIDER == "ollama":
        return ChatOllama(model=MODEL, num_predict=MAX_TOKENS)
    return ChatAnthropic(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        output_config={"effort": EFFORT},
        max_retries=2,
        timeout=60,
    )


def cache_key(system: str, prompt: str) -> str:
    """Turn everything that affects the answer into a short unique ID."""
    request = {
        "provider": PROVIDER,
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "effort": EFFORT,
        "system": system,
        "prompt": prompt,
    }
    text = json.dumps(request, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def ask_claude(system: str, prompt: str) -> dict:
    """Return the model's answer, from the disk cache when we have asked before.

    Named ask_claude for history; it uses whichever LLM_PROVIDER is set.

    The result is a dict with: text, input_tokens, output_tokens,
    stop_reason, and cached (True when no API call was made).
    """
    if len(system) + len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"Prompt is over {MAX_PROMPT_CHARS} characters; trim it before calling the model.")

    path = CACHE_DIR / f"{cache_key(system, prompt)}.json"
    if path.exists():
        result = json.loads(path.read_text(encoding="utf-8"))
        result["cached"] = True
        return result

    response = get_model().invoke([SystemMessage(content=system), HumanMessage(content=prompt)])

    usage = response.usage_metadata or {}
    metadata = response.response_metadata
    # Claude reports "stop_reason" ("end_turn" = finished); Ollama reports "done_reason" ("stop" = finished).
    stop_reason = metadata.get("stop_reason") or metadata.get("done_reason")
    result = {
        "text": str(response.text),
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "stop_reason": stop_reason,
        "provider": PROVIDER,
        "model": MODEL,
        "system": system,
        "prompt": prompt,
    }
    if stop_reason not in ("end_turn", "stop"):
        print(f"Warning: {MODEL} stopped with stop_reason={stop_reason!r}; the answer may be incomplete.")

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    result["cached"] = False
    return result


if __name__ == "__main__":
    answer = ask_claude(
        system="You are a concise assistant.",
        prompt="In one sentence: what does a database connection pool do?",
    )
    print(answer["text"])
    if answer["cached"]:
        print("(from cache: 0 tokens used)")
    else:
        print(f"({PROVIDER} {MODEL}: {answer['input_tokens']} input + {answer['output_tokens']} output tokens)")
