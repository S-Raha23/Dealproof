"""Small client for OpenAI's Chat Completions API, with a hard spending cap."""
import os
import time
from pathlib import Path

import httpx

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class LLMError(RuntimeError):
    pass


class BudgetError(LLMError):
    pass


def load_env(path=ENV_FILE):
    """Read KEY=value lines from .env. Real environment variables win."""
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


class LLM:
    def __init__(self, api_key=None, model=None, base_url=None, max_usd=0.10, retries=4):
        load_env()
        env = os.getenv
        self.api_key = api_key or env("OPENAI_API_KEY")
        self.model = model or env("LLM_MODEL", "gpt-6-luna")
        self.base_url = (base_url or env("LLM_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        # gpt-6-luna accepts tools on Chat Completions only with reasoning_effort "none".
        self.effort = env("LLM_REASONING_EFFORT", "none")
        # Dollars per million tokens. CHANGE THESE if you change the model, or the cap will be wrong.
        self.price_in, self.price_out = float(env("LLM_PRICE_IN", "0.10")), float(env("LLM_PRICE_OUT", "0.50"))
        self.max_usd, self.retries, self.spent = max_usd, retries, 0.0
        if not self.api_key:
            raise LLMError("OPENAI_API_KEY is not set. Copy .env.example to .env and put your key in it.")

    def chat(self, messages, tools):
        """Return (assistant message, usage). Retries rate limits and server errors."""
        if self.spent >= self.max_usd:
            raise BudgetError(f"spending cap reached (${self.spent:.4f} of ${self.max_usd:.2f})")
        body = {"model": self.model, "messages": messages, "tools": tools, "tool_choice": "auto",
                "max_completion_tokens": 1500}
        if self.effort:
            body["reasoning_effort"] = self.effort
        problem = ""
        for attempt in range(self.retries + 1):
            wait = 2 ** (attempt + 1)
            try:
                r = httpx.post(f"{self.base_url}/chat/completions", timeout=90, json=body,
                               headers={"Authorization": f"Bearer {self.api_key}"})
            except httpx.TransportError as e:
                problem = type(e).__name__
            else:
                if r.status_code == 200:
                    data = r.json()
                    usage = data.get("usage") or {}
                    # Ignores the cached-input discount, so this can only overestimate.
                    self.spent += (usage.get("prompt_tokens", 0) * self.price_in
                                   + usage.get("completion_tokens", 0) * self.price_out) / 1e6
                    if not data.get("choices"):
                        raise LLMError("the API returned no answer")
                    return data["choices"][0]["message"], usage
                problem = f"HTTP {r.status_code}: {r.text[:300]}"
                if "insufficient_quota" in r.text or (r.status_code != 429 and r.status_code < 500):
                    raise LLMError(problem)
                try:
                    wait = min(60.0, float(r.headers.get("retry-after", wait)))
                except ValueError:
                    pass
            if attempt < self.retries:
                time.sleep(wait)
        raise LLMError(f"gave up after {self.retries + 1} tries. {problem}")
