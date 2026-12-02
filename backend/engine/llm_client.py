import os
import json
import time
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = os.getenv("GROQ_MODEL")

class LLMError(Exception):
    """Raise when the AI could not give a usable JSON."""

def ask_json(system_prompt: str, user_prompt:str,
              temperature: float = 0.2, retries: int = 2) -> dict:
    """Send a prompt to the AI and return its answer as a Python dictionary."""
    last_problem = "unknown"

    for attempt in range(retries + 1):
        try:
            response = _client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=temperature,
            )
            raw = response.choices[0].message.content
            return json.loads(raw)
        except json.JSONDecodeError:
            last_problem = "The AI returned text that is not valid JSON"
        except Exception as error:
            last_problem = str(error)
        time.sleep(1.5 * (attempt + 1))

    raise LLMError(f"AI request failed after {retries + 1} attempts: {last_problem}")




