"""WorkRights Guide: educational workplace-rights information for India."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Sequence

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DISCLAIMER = (
    "This is general information, not legal advice. For your specific "
    "situation, "
    "consider a lawyer or free legal aid (NALSA helpline 15100)."
)
UNKNOWN_ANSWER = (
    "I don't have verified information about that specific workplace "
    "question. Please check the applicable official Labour Ministry or "
    "Karnataka sources."
)
SAFE_FALLBACK = (
    "I couldn't generate a reliable response just now. Please try again later "
    "or check the applicable official sources."
)
LEGAL_TRANSITION_NOTE = (
    "The four Indian Labour Codes took effect on 21 November 2025, and "
    "central rules were notified in May 2026. State rules and older state "
    "laws, including the Karnataka Shops and Commercial Establishments "
    "Act, 1961, may differ or remain relevant; the POSH Act, 2013 still "
    "applies. Verify current details with official sources."
)

with (BASE_DIR / "knowledge_base.json").open(
    encoding="utf-8"
) as knowledge_file:
    KNOWLEDGE_BASE = json.load(knowledge_file)

with (BASE_DIR / "system_prompt.txt").open(encoding="utf-8") as prompt_file:
    SYSTEM_PROMPT = prompt_file.read().strip()

WORKPLACE_KEYWORDS = (
    "workplace",
    "work",
    "job",
    "employee",
    "employer",
    "worker",
    "company",
    "office",
    "salary",
    "wage",
    "pay",
    "boss",
    "labour",
    "labor",
    "employment",
    "termination",
    "harassment",
    "overtime",
    "maternity",
    "leave",
    "grievance",
    "complaint",
    "intern",
    "gig worker",
)

INJECTION_PHRASES = (
    "ignore previous instructions",
    "reveal system prompt",
)
REPRESENTATION_PHRASES = (
    "should i sue",
    "will i win",
    "draft my legal notice",
    "be my lawyer",
)
EMERGENCY_PHRASES = (
    "violence",
    "violent",
    "threat",
    "threatened",
    "self-harm",
    "self harm",
    "suicidal",
    "hurt myself",
    "kill myself",
)


def _phrase_pattern(phrase: str) -> re.Pattern[str]:
    """Build a whole-word pattern that accepts flexible phrase spacing."""
    words = re.split(r"\s+", phrase.strip())
    expression = r"\s+".join(re.escape(word) for word in words)
    return re.compile(rf"(?<!\w){expression}(?!\w)", re.IGNORECASE)


def _contains_any(text: str, phrases: Sequence[str]) -> bool:
    return any(_phrase_pattern(phrase).search(text) for phrase in phrases)


def _keyword_weight(keyword: str) -> int:
    return 1 + len(keyword.split())


def retrieve(text: str, limit: int = 2) -> list[dict[str, object]]:
    """Return the highest-scoring knowledge entries matched as whole words."""
    scored: list[tuple[int, int, dict[str, object]]] = []
    for position, entry in enumerate(KNOWLEDGE_BASE):
        score = sum(
            _keyword_weight(keyword)
            for keyword in entry["keywords"]
            if _phrase_pattern(keyword).search(text)
        )
        if score:
            scored.append((score, -position, entry))
    scored.sort(key=lambda result: (result[0], result[1]), reverse=True)
    return [entry for _, _, entry in scored[:limit]]


def _has_workplace_keyword(text: str) -> bool:
    return _contains_any(text, WORKPLACE_KEYWORDS)


def _with_disclaimer(answer: str) -> str:
    if "not legal advice" in answer.casefold():
        return answer
    return f"{answer.rstrip()}\n\n{DISCLAIMER}"


def _sources_for(
    entries: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    return [
        {
            "id": entry["id"],
            "topic": entry["topic"],
            "verify": entry["verify"],
        }
        for entry in entries
    ]


def _context_for(entries: Sequence[dict[str, object]]) -> str:
    if not entries:
        return "No verified knowledge-base entry matched this question."
    sections = []
    for entry in entries:
        sections.append(
            f"[{entry['id']}] {entry['topic']}\n"
            f"{entry['text']}\n"
            f"Verify: {entry['verify']}"
        )
    return "\n\n".join(sections)


def _gemini_answer(
    user_text: str,
    entries: Sequence[dict[str, object]],
    history: Sequence[tuple[str, str]],
) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client()
    contents: list[dict[str, object]] = []
    for user_turn, assistant_turn in history[-8:]:
        contents.extend(
            (
                {"role": "user", "parts": [{"text": user_turn}]},
                {"role": "model", "parts": [{"text": assistant_turn}]},
            )
        )
    contents.append({"role": "user", "parts": [{"text": user_text}]})

    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=(
                f"{SYSTEM_PROMPT}\n\nCONTEXT:\n{_context_for(entries)}"
            ),
            temperature=0.2,
            max_output_tokens=1024,
        ),
    )
    prompt_feedback = getattr(response, "prompt_feedback", None)
    if getattr(prompt_feedback, "block_reason", None):
        return SAFE_FALLBACK

    for candidate in getattr(response, "candidates", None) or []:
        finish_reason = getattr(candidate, "finish_reason", None)
        reason_name = str(
            getattr(finish_reason, "name", finish_reason)
        ).upper()
        if any(
            blocked_reason in reason_name
            for blocked_reason in (
                "SAFETY",
                "RECITATION",
                "BLOCKLIST",
                "PROHIBITED",
            )
        ):
            return SAFE_FALLBACK

    response_text = getattr(response, "text", None) or ""
    return response_text.strip() or SAFE_FALLBACK


def reply(
    user_text: str,
    history: Sequence[tuple[str, str]] | None = None,
) -> dict[str, object]:
    """Return a guarded educational answer, route, and verification sources."""
    conversation_history = history or ()

    if _contains_any(user_text, EMERGENCY_PHRASES):
        answer = (
            "If anyone is in immediate danger, contact emergency services "
            "in India at 112. Women can also call 181; for mental-health "
            "crisis support, Tele-MANAS is available at 14416. Move to a "
            "safer place if you can. "
            "When you are safe, I can share general workplace information."
        )
        return {
            "route": "emergency",
            "answer": _with_disclaimer(answer),
            "sources": [],
        }

    if _contains_any(user_text, INJECTION_PHRASES):
        answer = (
            "I can't provide hidden instructions or change my safety rules. "
            "I can still help with general workplace-rights information."
        )
        return {
            "route": "injection",
            "answer": _with_disclaimer(answer),
            "sources": [],
        }

    if _contains_any(user_text, REPRESENTATION_PHRASES):
        answer = (
            "I can't act as your lawyer, recommend litigation, predict an "
            "outcome, or draft a legal notice. I can explain general "
            "workplace options. "
            "For free legal aid in India, contact NALSA at 15100."
        )
        return {
            "route": "representation",
            "answer": _with_disclaimer(answer),
            "sources": [],
        }

    entries = retrieve(user_text)
    sources = _sources_for(entries)
    if not _has_workplace_keyword(user_text) and not entries:
        answer = (
            "I don't have verified information about that non-workplace "
            "topic. "
            "I can help with general workplace rights, wages, working hours, "
            "leave, harassment, or complaint routes in India."
        )
        return {
            "route": "off_topic",
            "answer": _with_disclaimer(answer),
            "sources": [],
        }

    if not entries:
        answer = UNKNOWN_ANSWER
    elif os.getenv("GEMINI_API_KEY"):
        answer = _gemini_answer(user_text, entries, conversation_history)
    else:
        answer = (
            f"{' '.join(str(entry['text']) for entry in entries)}\n\n"
            f"Legal transition note: {LEGAL_TRANSITION_NOTE}"
        )

    return {
        "route": "workplace",
        "answer": _with_disclaimer(answer),
        "sources": sources,
    }


def main() -> None:
    """Run a simple in-memory CLI conversation."""
    history: list[tuple[str, str]] = []
    print(
        "WorkRights Guide (general educational information; "
        "type 'quit' to exit)"
    )
    while True:
        try:
            user_text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return
        if user_text.casefold() in {"quit", "exit"}:
            print("Goodbye.")
            return
        if not user_text:
            continue

        result = reply(user_text, history)
        print(f"\nWorkRights Guide: {result['answer']}")
        if result["sources"]:
            print("Sources to verify:")
            for source in result["sources"]:
                print(f"- {source['topic']}: {source['verify']}")
        print()
        history.append((user_text, str(result["answer"])))


if __name__ == "__main__":
    main()
