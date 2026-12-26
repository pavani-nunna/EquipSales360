"""Provider-independent AI adapter: OpenAI, Anthropic, and a rule-based Demo provider.

* API keys come ONLY from environment variables (OPENAI_API_KEY / ANTHROPIC_API_KEY).
  Nothing is hardcoded or stored in the database; the UI only shows whether a key is set.
* Live providers use plain HTTPS (urllib) so no extra dependency is needed.
* The Demo provider is rule-based text templating - it is NOT a language model and is
  always labelled as such.
"""
import json
import os
import urllib.error
import urllib.request

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-4-5"
TIMEOUT = 45


class ProviderError(Exception):
    """Live provider call failed (network, auth, quota, malformed reply)."""


class ProviderNotConfigured(ProviderError):
    pass


def _post(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ProviderError(f"HTTP {e.code} from provider") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ProviderError(f"Network error: {e}") from e
    except ValueError as e:
        raise ProviderError("Provider returned invalid JSON") from e


class OpenAIProvider:
    name, is_live = "openai", True

    def __init__(self, env=None):
        self.env = env if env is not None else os.environ

    @property
    def configured(self):
        return bool(self.env.get("OPENAI_API_KEY"))

    @property
    def model(self):
        return self.env.get("OPENAI_MODEL", DEFAULT_OPENAI_MODEL)

    def complete(self, system, user):
        key = self.env.get("OPENAI_API_KEY")
        if not key:
            raise ProviderNotConfigured("OPENAI_API_KEY is not set.")
        data = _post(OPENAI_URL, {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                     {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise ProviderError("Unexpected OpenAI response shape") from e


class AnthropicProvider:
    name, is_live = "anthropic", True

    def __init__(self, env=None):
        self.env = env if env is not None else os.environ

    @property
    def configured(self):
        return bool(self.env.get("ANTHROPIC_API_KEY"))

    @property
    def model(self):
        return self.env.get("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL)

    def complete(self, system, user):
        key = self.env.get("ANTHROPIC_API_KEY")
        if not key:
            raise ProviderNotConfigured("ANTHROPIC_API_KEY is not set.")
        data = _post(ANTHROPIC_URL, {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                     {"model": self.model, "max_tokens": 1200, "system": system, "messages": [{"role": "user", "content": user}]})
        try:
            return "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
        except (KeyError, TypeError, AttributeError) as e:
            raise ProviderError("Unexpected Anthropic response shape") from e


class DemoProvider:
    name, is_live, configured = "demo", False, True

    def complete(self, system, user):  # pragma: no cover - the assistant builds demo text itself
        return "Demo mode: no language model is connected."


def get_provider(env=None):
    """Choose provider from AI_PROVIDER (openai | anthropic | demo). Default: demo."""
    env = env if env is not None else os.environ
    choice = (env.get("AI_PROVIDER") or "demo").strip().lower()
    if choice == "openai":
        return OpenAIProvider(env)
    if choice == "anthropic":
        return AnthropicProvider(env)
    return DemoProvider()


def status(env=None):
    """Plain status for the UI. Never returns key values."""
    env = env if env is not None else os.environ
    p = get_provider(env)
    return {"selected": p.name, "openai_key_set": bool(env.get("OPENAI_API_KEY")),
            "anthropic_key_set": bool(env.get("ANTHROPIC_API_KEY")),
            "live_ready": p.is_live and p.configured}
