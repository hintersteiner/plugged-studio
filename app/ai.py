"""DM-Werkzeug: Template-Fill plus optionale AI-Personalisierung (Claude API).

Ohne Anthropic-API-Key wird nur das Template mit Platzhaltern befuellt.
Kein automatischer Versand -- das Tool erzeugt nur Entwuerfe.
"""
from __future__ import annotations


def fill_template(template: str, producer: dict) -> str:
    credits = producer.get("credits", [])
    best = credits[0] if credits else {}
    # Neuester Credit zuerst als Referenz
    for c in credits:
        if (c.get("year") or 0) > (best.get("year") or 0):
            best = c
    return (
        template
        .replace("{name}", producer.get("name", ""))
        .replace("{artist}", best.get("artist", "") or "deine Artists")
        .replace("{album}", best.get("album", "") or "")
        .replace("{song}", best.get("song", "") or "")
    )


def _build_prompt(producer: dict, template: str) -> str:
    credit_lines = "\n".join(
        f"- \"{c.get('song', '?')}\" von {c.get('artist', '?')}"
        + (f" (Album: {c['album']})" if c.get("album") else "")
        + (f", {c['year']}" if c.get("year") else "")
        + f" [Rolle: {c.get('role', 'haupt')}]"
        for c in producer.get("credits", [])[:8]
    )
    return f"""Du hilfst einem Artist, Musikproduzenten per Instagram-DM anzuschreiben.

Producer: {producer.get('name')}
Bekannte Credits:
{credit_lines or '- keine Details bekannt'}

Basis-Template des Users (Ton und Absicht uebernehmen):
{template}

Schreibe EINE personalisierte Instagram-DM auf Deutsch (Du-Form), maximal 4 Saetze.
Beziehe dich konkret auf einen der Credits (Song oder Artist). Kein Betreff,
keine Anfuehrungszeichen um die Nachricht, keine Emojis-Flut (maximal eines),
nicht unterwuerfig, auf Augenhoehe. Gib nur den DM-Text aus."""


async def personalize(api_key: str, producer: dict, template: str) -> str:
    """AI-personalisierte DM via Claude. Wirft RuntimeError mit klarer Meldung."""
    try:
        import anthropic
    except ImportError:
        raise RuntimeError("Paket 'anthropic' ist nicht installiert.")

    client = anthropic.AsyncAnthropic(api_key=api_key)
    try:
        response = await client.messages.create(
            model="claude-opus-4-8",
            max_tokens=1024,
            messages=[{"role": "user", "content": _build_prompt(producer, template)}],
        )
    except anthropic.AuthenticationError:
        raise RuntimeError("Anthropic-API-Key ungueltig (Einstellungen pruefen).")
    except anthropic.RateLimitError:
        raise RuntimeError("Claude-API Rate-Limit erreicht, bitte kurz warten.")
    except anthropic.APIStatusError as exc:
        raise RuntimeError(f"Claude-API-Fehler ({exc.status_code}).")
    except anthropic.APIConnectionError:
        raise RuntimeError("Keine Verbindung zur Claude-API.")
    finally:
        await client.close()

    text = next((b.text for b in response.content if b.type == "text"), "").strip()
    if not text:
        raise RuntimeError("Claude hat keinen Text zurueckgegeben.")
    return text
