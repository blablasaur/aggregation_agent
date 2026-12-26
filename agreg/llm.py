"""Client unique pour les deux modèles (API compatible OpenAI)."""
import json, os, re, time
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


class LLM:
    def __init__(self, name: str, trace):
        p = {"gpt": "GPT", "small": "SMALL"}[name]
        self.model = os.environ[f"{p}_MODEL"]
        self.client = OpenAI(base_url=os.environ[f"{p}_BASE_URL"],
                             api_key=os.environ[f"{p}_API_KEY"], timeout=1800)
        self.trace = trace

    def __call__(self, step: str, prompt: str, system: str = "") -> str:
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": prompt})
        t = time.time()
        r = self.client.chat.completions.create(model=self.model, messages=messages)
        text = r.choices[0].message.content or ""
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
        u = r.usage
        self.trace("llm", step=step, model=self.model, seconds=round(time.time() - t, 1),
                   tokens_in=getattr(u, "prompt_tokens", None),
                   tokens_out=getattr(u, "completion_tokens", None),
                   finish=r.choices[0].finish_reason, prompt=prompt, output=text)
        return text


def parse_json(text: str, default):
    """Extrait le premier objet JSON d'une réponse ; renvoie `default` sinon."""
    start = text.find("{")
    if start < 0:
        return default
    try:
        return json.JSONDecoder().raw_decode(text[start:])[0]
    except json.JSONDecodeError:
        return default
