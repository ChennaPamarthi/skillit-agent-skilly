"""Groq chat completions through the supported OpenAI-compatible API."""
import os
from openai import OpenAI
from .base import BaseProvider

class GroqProvider(BaseProvider):
    def generate_response(self, messages, model, temperature=0.3):
        key = os.getenv("GROQ_API_KEY", "")
        if not key or key == "replace-me":
            raise RuntimeError("Add your Groq key to .env (GROQ_API_KEY).")
        client = OpenAI(api_key=key, base_url="https://api.groq.com/openai/v1")
        result = client.chat.completions.create(model=model, messages=messages, temperature=temperature)
        return result.choices[0].message.content or ""
