import os

import requests


def _stub(question, facts):
    return f"Q: {question}\nA: Based on the graph —\n{facts}"


class LLM:
    """Optional OpenAI-compatible polisher; offline stub by default."""

    def __init__(self):
        self.base = os.environ.get("GRAG_BASE_URL", "https://api.openai.com/v1")
        self.model = os.environ.get("GRAG_MODEL", "gpt-4o-mini")
        self.key = os.environ.get("OPENAI_API_KEY") or os.environ.get("GRAG_API_KEY")

    def polish(self, question, facts):
        if not self.key and "localhost" not in self.base and "127.0.0.1" not in self.base:
            return _stub(question, facts)

        prompt = (
            "Rewrite the graph facts below as a concise answer to the question. "
            "Keep every file path and symbol name.\n\n"
            f"Question: {question}\n\nFacts:\n{facts}"
        )
        resp = requests.post(
            f"{self.base}/chat/completions",
            headers={"Authorization": f"Bearer {self.key or 'local'}"},
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
