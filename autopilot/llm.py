"""Claude, used by the agents for writing and judgement. Optional: without an
Anthropic credential every agent falls back to its offline behaviour."""
import json
import os


class LLMUnavailable(Exception):
    pass


class LLM:
    def __init__(self, settings):
        self.s = settings
        self.model = settings.get("ai.model", "claude-opus-5-6")
        self.effort = settings.get("ai.effort", "medium")
        self.max_tokens = int(settings.get("ai.max_tokens", 16000))
        self._client = None

    @property
    def available(self):
        if os.environ.get("AUTOPILOT_OFFLINE") == "1":
            return False
        if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
            return False
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return False
        return True

    def client(self):
        if not self.available:
            raise LLMUnavailable("No Anthropic credential set (ANTHROPIC_API_KEY).")
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def json(self, system, prompt, schema, max_tokens=None):
        """One call that must return JSON matching `schema` (structured outputs).
        Uses server-side refusal fallbacks so a safety decline is retried on a
        fallback model inside the same call."""
        import anthropic

        client = self.client()
        try:
            resp = client.beta.messages.create(
                model=self.model,
                max_tokens=max_tokens or self.max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={
                    "effort": self.effort,
                    "format": {"type": "json_schema", "schema": schema},
                },
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.RateLimitError as e:
            raise LLMUnavailable(f"Rate limited after retries: {e}") from e
        except anthropic.APIConnectionError as e:
            raise LLMUnavailable(f"Network error: {e}") from e
        except anthropic.APIStatusError as e:
            raise LLMUnavailable(f"API error {e.status_code}: {e.message}") from e

        if resp.stop_reason != "end_turn":
            # refusal, max_tokens, schema_enforcement_failed: discard, caller falls back
            raise LLMUnavailable(f"No usable output (stop_reason={resp.stop_reason})")
        text = next((b.text for b in reversed(resp.content) if b.type == "text"), "")
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise LLMUnavailable(f"Reply wasn't valid JSON: {e}") from e
