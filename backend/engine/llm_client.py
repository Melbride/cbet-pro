import os
import json
import time
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
PRIMARY_MODEL = "openai/gpt-oss-120b"
FALLBACK_MODEL = "openai/gpt-oss-20b"
RATE_LIMIT_RETRY_SECONDS = 22
USER_FACING_ERROR = (
    "Our AI generator is busy right now—please wait 20 seconds and click Generate again."
)

class LLMError(Exception):
    """A user-safe error raised when the AI could not generate usable JSON."""


def _complete_json(model: str, system_prompt: str, user_prompt: str,
                   temperature: float) -> dict:
    response = _client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=temperature,
    )
    return json.loads(response.choices[0].message.content)


def _is_rate_limit(error: Exception) -> bool:
    return getattr(error, "status_code", None) == 429

def ask_json(system_prompt: str, user_prompt:str,
              temperature: float = 0.2, retries: int = 2) -> dict:
    """Try the primary model, then its separate rate-limit bucket on 429."""

    for attempt in range(retries + 1):
        try:
            return _complete_json(PRIMARY_MODEL, system_prompt, user_prompt, temperature)
        except Exception as error:
            if _is_rate_limit(error):
                try:
                    return _complete_json(FALLBACK_MODEL, system_prompt, user_prompt, temperature)
                except Exception as fallback_error:
                    if _is_rate_limit(fallback_error) and attempt < retries:
                        time.sleep(RATE_LIMIT_RETRY_SECONDS)
                        continue
            elif attempt < retries:
                time.sleep(1.5 * (attempt + 1))

    raise LLMError(USER_FACING_ERROR)




