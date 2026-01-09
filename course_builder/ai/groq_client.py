import requests
import streamlit as st


class GroqAIClient:
    """
    Groq (groq.com) OpenAI-compatible REST client.

    Reads API key ONLY from Streamlit secrets:
      st.secrets["GROQ_API_KEY"]

    This means the user never enters the key in the UI.
    """

    def __init__(
        self,
        model: str = "llama-3.1-8b-instant",
        temperature: float = 0.3,
        timeout: int = 60,
    ):
        if "GROQ_API_KEY" not in st.secrets:
            raise ValueError(
                "Missing GROQ_API_KEY in Streamlit secrets. "
                "Add it to .streamlit/secrets.toml"
            )

        self.api_key = st.secrets["GROQ_API_KEY"]
        self.model = model
        self.temperature = temperature
        self.timeout = timeout
        self.url = "https://api.groq.com/openai/v1/chat/completions"

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        r = requests.post(self.url, json=payload, headers=headers, timeout=self.timeout)
        if r.status_code != 200:
            raise RuntimeError(f"Groq API error {r.status_code}: {r.text}")

        return r.json()["choices"][0]["message"]["content"].strip()


# Backwards-compatibility alias (prevents old imports from crashing)
GrokSDKClient = GroqAIClient
