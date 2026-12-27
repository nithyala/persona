"""LLM providers. All of them accept the OpenAI chat format, so one client works for all."""
from typing import Dict, Iterator, List

from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
)

# "fast" holds optional settings that make a model answer sooner. If a model
# rejects them, the call is repeated without them.
PROVIDERS = {
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-6-luna",
        "fast": {"reasoning_effort": "none"},
    },
    "gemini": {
        "label": "Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-3.8-flash",
        "fast": {"reasoning_effort": "low"},
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
        "fast": {"reasoning_effort": "low"},
    },
    "mistral": {
        "label": "Mistral",
        "base_url": "https://api.mistral.ai/v1",
        "model": "mistral-small-latest",
        "fast": {},
    },
    "claude": {
        "label": "Claude",
        "base_url": "https://api.anthropic.com/v1/",
        "model": "claude-haiku-5-5",
        "fast": {},
    },
}


class LLM:
    def __init__(self, provider: str, api_key: str, model: str = ""):
        self.config = PROVIDERS[provider]
        self.model = model.strip() or self.config["model"]
        self.client = OpenAI(
            api_key=api_key, base_url=self.config["base_url"], timeout=60, max_retries=1
        )

    def _create(self, messages: List[Dict[str, str]], stream: bool, effort: str = ""):
        args = {"model": self.model, "messages": messages, "stream": stream}
        fast = dict(self.config["fast"])
        if effort and "reasoning_effort" in fast:
            fast["reasoning_effort"] = effort
        try:
            return self.client.chat.completions.create(**args, **fast)
        except BadRequestError:
            if not fast:
                raise
            return self.client.chat.completions.create(**args)

    def stream(self, messages: List[Dict[str, str]]) -> Iterator[str]:
        for chunk in self._create(messages, stream=True):
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def complete(self, messages: List[Dict[str, str]]) -> str:
        # Used after the answer is shown, so it can think a little for accuracy.
        return self._create(messages, stream=False, effort="low").choices[0].message.content or ""


def explain_error(error: Exception, llm: LLM) -> str:
    name = llm.config["label"]
    if isinstance(error, (AuthenticationError, PermissionDeniedError)):
        return f"{name} rejected the API key. Check the key and the selected provider."
    if isinstance(error, NotFoundError):
        return f'{name} has no model called "{llm.model}" for this key. Change the model name.'
    if isinstance(error, RateLimitError):
        return f"{name} says the rate limit or credit for this key is used up."
    if isinstance(error, APIConnectionError):
        return f"Could not reach {name}. Check your internet connection."
    if isinstance(error, APIStatusError):
        return f"{name} returned an error ({error.status_code}): {error.message[:300]}"
    return f"Unexpected error: {type(error).__name__}"
