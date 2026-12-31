"""Connects to the Groq AI. The file name is from an older version of the project."""
import os, json, time
import groq

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_TRIES = 4
LONGEST_WAIT = 65  # seconds. Groq's per-minute limit clears within a minute.

def course_chars():
    """How much course text to send in one request. The free Groq plan allows about 8,000 tokens a minute."""
    return int(os.getenv("COURSE_CHARS") or 9000)

def seconds_to_wait(error, attempt):
    """Groq says how long to wait in the retry-after header."""
    try:
        return float(error.response.headers.get("retry-after"))
    except (AttributeError, TypeError, ValueError):
        return 2 ** attempt

def ask_gemini(prompt, system_instruction="You are a careful university assessment assistant. Return valid JSON only."):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing. Add it to your .env file.")
    model = os.getenv("GROQ_MODEL") or DEFAULT_MODEL
    options = {"reasoning_effort": "low"} if "gpt-oss" in model else {}  # saves tokens
    client = groq.Groq(api_key=api_key, max_retries=0)

    for attempt in range(1, MAX_TRIES + 1):
        last_try = attempt == MAX_TRIES
        wait = 2 ** attempt
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "system", "content": system_instruction}, {"role": "user", "content": prompt}],
                temperature=0.2,
                response_format={"type": "json_object"},
                **options,
            )
            answer = json.loads(response.choices[0].message.content)
            if isinstance(answer, dict):
                return answer
            problem = "The AI answer was not in the right format."
        except json.JSONDecodeError:
            problem = "The AI answer was not in the right format."
        except groq.APIConnectionError:
            problem = "Could not reach Groq. Check your internet connection."
        except groq.APIStatusError as error:
            problem = f"Groq request failed: {error}"
            if error.status_code == 401:
                raise RuntimeError("Groq did not accept the API key. Check GROQ_API_KEY in your .env file.") from error
            if error.status_code == 413:
                raise RuntimeError("The request is too large for your Groq plan. Set a smaller COURSE_CHARS in .env, or ask for fewer questions.") from error
            if error.status_code == 429:
                wait = seconds_to_wait(error, attempt) + 1
                if wait > LONGEST_WAIT:
                    raise RuntimeError(f"Your Groq limit is used up. Try again in about {round(wait / 60) or 1} minutes.") from error
                problem = "Groq is busy or your limit for this minute is used up. Wait a minute and try again."
            elif error.status_code < 500 and "json" not in str(error).lower():
                raise RuntimeError(problem) from error
        if last_try:
            raise RuntimeError(problem)
        time.sleep(wait)
