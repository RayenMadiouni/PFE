"""
Utilitaires partagés pour les appels Groq :
- retry automatique sur rate limit (429), en respectant le délai indiqué
  par Groq ("Please try again in 5.63s" / "6m16s") ;
- appels en mode JSON garanti (response_format json_object) avec
  parsing robuste, pour supprimer les crashs sur réponse mal formée.
"""

import json
import re
import time

from groq import RateLimitError

MAX_RETRIES = 6
MAX_WAIT_SECONDS = 15 * 60  # plafond par attente (quota journalier ≈ quelques minutes)

# Budget d'attente CUMULÉ par job de scraping (fixé par job_queue au début
# de chaque job). Sans lui, un pipeline de 5+ appels Groq pouvait dormir
# des heures sur un quota épuisé et paralyser toute la file derrière lui.
# None → pas de plafond global (scripts lancés à la main).
_wait_deadline: float | None = None


def start_wait_budget(seconds: float) -> None:
    """Ouvre une fenêtre d'attente maximale pour le job en cours."""
    global _wait_deadline
    _wait_deadline = time.monotonic() + seconds


def _parse_wait_seconds(message: str) -> float | None:
    """
    Comprend tous les formats de délai renvoyés par Groq :
      "try again in 415ms" / "in 5.63s" / "in 6m16.704s" / "in 1h2m3s"
    """
    m = re.search(r"try again in ((?:[\d.]+h)?(?:[\d.]+m(?!s))?(?:[\d.]+m?s)?)", message)
    if not m or not m.group(1):
        return None
    text = m.group(1)
    total = 0.0
    for value, unit in re.findall(r"([\d.]+)(h|ms|m|s)", text):
        v = float(value)
        if unit == "h":
            total += v * 3600
        elif unit == "m":
            total += v * 60
        elif unit == "ms":
            total += v / 1000
        else:  # "s"
            total += v
    return total or None


def chat_completion_with_retry(client, **kwargs):
    """
    Équivalent de client.chat.completions.create(**kwargs), mais
    réessaie automatiquement en cas de rate limit Groq (429).
    """
    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return client.chat.completions.create(**kwargs)
        except RateLimitError as e:
            last_error = e
            wait = _parse_wait_seconds(str(e))
            if wait is None:
                wait = min(2 ** attempt, 30)
            wait = min(wait + 0.5, MAX_WAIT_SECONDS)  # marge + plafond
            if _wait_deadline is not None and time.monotonic() + wait > _wait_deadline:
                print("  ⛔ Budget d'attente quota épuisé pour ce job — abandon "
                      "(le produit sera retenté à une prochaine prédiction)")
                raise last_error
            if wait >= 60:
                print(f"  ⏳ Quota Groq atteint — attente {wait / 60:.1f} min "
                      f"puis retry ({attempt}/{MAX_RETRIES})")
            else:
                print(f"  ⏳ Rate limit Groq — attente {wait:.1f}s puis retry ({attempt}/{MAX_RETRIES})")
            time.sleep(wait)
    raise last_error


def _extract_json(text: str):
    """Parse le JSON d'une réponse LLM, avec repli si du texte l'entoure."""
    cleaned = text
    if "```json" in cleaned:
        cleaned = cleaned.split("```json")[1].split("```")[0]
    elif "```" in cleaned:
        cleaned = cleaned.split("```")[1].split("```")[0]
    cleaned = cleaned.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Dernier recours : isoler le premier objet ou tableau complet
        for open_c, close_c in (("{", "}"), ("[", "]")):
            start = cleaned.find(open_c)
            end = cleaned.rfind(close_c)
            if start != -1 and end > start:
                try:
                    return json.loads(cleaned[start:end + 1])
                except json.JSONDecodeError:
                    continue
        raise


def groq_json(client, model: str, prompt: str, max_tokens: int = 2000,
              temperature: float = 0.1):
    """
    Appel Groq avec sortie JSON garantie par l'API (json_object mode),
    retry sur rate limit, et parsing tolérant. Le prompt doit demander
    un OBJET JSON (pas un tableau nu).
    """
    response = chat_completion_with_retry(
        client,
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
        response_format={"type": "json_object"},
    )
    return _extract_json(response.choices[0].message.content)
