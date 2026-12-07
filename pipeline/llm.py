"""The one place the pipeline talks to Claude.

Every answer is saved to data/llm_cache/, so asking the same thing twice
costs nothing the second time. Run a small test from the project root:
    python -m pipeline.llm
"""

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()  # puts ANTHROPIC_API_KEY from .env into the environment

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 1024        # hard cap on output tokens (thinking + answer) per call
EFFORT = "low"           # less thinking = fewer output tokens
MAX_PROMPT_CHARS = 12_000  # safety net: refuse prompts over ~3,000 tokens
CACHE_DIR = Path("data/llm_cache")


@lru_cache(maxsize=1)
def get_model() -> ChatAnthropic:
    """Create the Claude client once, the first time it is needed."""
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
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "effort": EFFORT,
        "system": system,
        "prompt": prompt,
    }
    text = json.dumps(request, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def ask_claude(system: str, prompt: str) -> dict:
    """Return Claude's answer, from the disk cache when we have asked before.

    The result is a dict with: text, input_tokens, output_tokens,
    stop_reason, and cached (True when no API call was made).
    """
    if len(system) + len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"Prompt is over {MAX_PROMPT_CHARS} characters; trim it before calling Claude.")

    path = CACHE_DIR / f"{cache_key(system, prompt)}.json"
    if path.exists():
        result = json.loads(path.read_text(encoding="utf-8"))
        result["cached"] = True
        return result

    response = get_model().invoke([SystemMessage(content=system), HumanMessage(content=prompt)])

    usage = response.usage_metadata or {}
    result = {
        "text": str(response.text),
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "stop_reason": response.response_metadata.get("stop_reason"),
        "model": MODEL,
        "system": system,
        "prompt": prompt,
    }
    if result["stop_reason"] != "end_turn":
        print(f"Warning: Claude stopped with stop_reason={result['stop_reason']!r}; the answer may be incomplete.")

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
        print(f"(API call: {answer['input_tokens']} input + {answer['output_tokens']} output tokens)")
