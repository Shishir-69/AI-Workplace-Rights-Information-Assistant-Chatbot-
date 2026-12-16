# WorkRights Guide

WorkRights Guide is a command-line chatbot that offers **general educational
information** about workplace policies and rights, with India and
Karnataka/Bengaluru as its default context. It uses rule-based safety triage,
keyword retrieval from a small JSON knowledge base, and (when configured)
Google Gemini. It does not provide legal advice or represent users.

## Problem understanding

People may need a clear starting point for understanding workplace policies,
possible rights, and complaint channels. Those answers can depend on current
law, location, employment status, workplace size, and contract terms. This
project provides cautious, plain-English orientation and points users to
official sources; it is not a substitute for tailored legal help.

| Element | Definition |
| --- | --- |
| User | A worker, employee, intern, or other person seeking workplace-rights information |
| Problem | Legal and policy information can be difficult to locate and may vary by jurisdiction and circumstances |
| Goal | Give useful, general educational information while avoiding individualized legal advice |
| Input / Percepts | User text, detected safety or advice-seeking phrases, and matching knowledge-base topics |
| Processing / Reasoning | Rule-based triage, whole-word weighted retrieval of up to two entries, then optional Gemini generation using the prompt and context |
| Response / Action | A guarded answer, an appropriate redirect or safety response, a disclaimer, and sources to verify |
| Expected Outcome | A safer starting point and practical official-source or support routes, without a case prediction |

## AI component

The assistant combines deterministic checks and a generative model:

1. Emergency, prompt-injection, and legal-representation requests are handled
   before any model call.
2. The JSON knowledge base is searched with whole-word regular expressions.
   Multi-word keyword matches receive more weight, and at most two entries are
   returned.
3. If a knowledge-base entry matched and `GEMINI_API_KEY` is present, the app
   calls Google Gemini with the system prompt, retrieved context, and up to the
   last eight in-memory conversation turns. It uses temperature `0.2` and a
   `1024`-token output limit.
4. An empty or blocked model response gets a safe fallback. A final check
   appends the legal disclaimer when needed.
5. Without an API key, the app returns retrieved knowledge-base text, the
   transition note, and the disclaimer. If no entry matches, it returns a
   no-verified-information message without asking the model to guess.

The default model is `gemini-2.5-flash`. **Check the current supported model
name in Google AI Studio** before use; model availability and naming may change.

## Environment (PEAS)

| PEAS part | Description |
| --- | --- |
| Performance measure | Relevant and understandable information, correct routing, no unsupported certainty, clear disclaimer, and useful official verification paths |
| Environment | A partially observable, stochastic, dynamic, sequential, single-agent conversation: the assistant cannot see all facts about a user's workplace or current legal situation; model output can vary; rules and policies can change; earlier turns inform later turns; one assistant interacts with one user |
| Sensors | User's typed message, in-session conversation history, keyword/phrase matches, and the local knowledge base |
| Actuators | Printed answer, route decision, verification-source list, safety/helpline redirect, and optional Gemini request |

## Architecture

```text
User text
    |
    v
Rule-based triage (emergency / injection / representation)
    | handled request ----------------------> Safe response + disclaimer
    v
Retrieve matching JSON entries (whole-word, weighted, top 2)
    |
    +-- no workplace signal or KB match ----> Off-topic redirect
    |
    +-- workplace question, no KB entry ----> No-verified-info fallback
    |
    +-- GEMINI_API_KEY absent --------------> KB text + transition note
    |
    v
Gemini (system prompt + CONTEXT + last 8 turns)
    |
    v
Post-check (empty/blocked fallback; ensure disclaimer)
    |
    v
Answer + route + sources
```

`reply()` returns a dictionary with `route`, `answer`, and `sources`.
Conversation history is kept only in the running process; it is not written to
disk. The live evaluator writes `results.json` only when explicitly run with
`--live` and a configured API key.

## System prompt rationale

[`system_prompt.txt`](./system_prompt.txt) establishes the educational role and
limits, prioritizes retrieved context, prohibits invented legal details and
case predictions, and directs the model to acknowledge uncertainty. It requires
a short, plain-English structure, at most one clarifying question after the
general rule, practical next steps, and a one-line disclaimer. It also encodes
safety-first and prompt-injection rules, redirects off-topic requests, and
highlights the current Labour Code transition and need for official
verification. Deterministic triage and the post-check reinforce these
instructions rather than relying on the prompt alone.

## Illustrative conversations

These are **illustrative examples**, not outputs from a live Gemini run.

### 1. Wage timing

**User:** When should my wages be paid?

**WorkRights Guide:** In general, employees have protections around timely
payment of wages. The applicable wage period and timing depend on current law
and your circumstances. Check the latest official central and Karnataka rules;
you could keep your payslips and raise a written query with HR or the Labour
Department. This is general information, not legal advice.

### 2. Workplace harassment

**User:** What can I do about sexual harassment at work?

**WorkRights Guide:** The POSH Act, 2013 continues to apply and provides
workplace complaint mechanisms. The appropriate committee or route can depend
on the workplace. If safe, preserve relevant records and check the official
Act or contact the appropriate committee or Local Committee. This is general
information, not legal advice.

### 3. Final settlement

**User:** What might be included in a final settlement?

**WorkRights Guide:** A final settlement may include earned wages and other
amounts due under applicable law, your contract, and workplace policy. What is
payable and when can depend on why employment ended and other facts. Keep your
final payslip and separation communication, and verify any deadline with an
official source. This is general information, not legal advice.

## Tests and evaluation

Run the offline suite with:

```powershell
python tests/test_cases.py
```

The suite checks routing, expected source IDs, absence of prohibited phrases,
and disclaimer presence. The latest offline run completed **18/18 passed; 0 failed**. The suite covers
the general workplace-rights overview and each of the ten knowledge-base
topics; the remaining cases cover representation requests, injection,
emergency handling, off-topic redirects, and an out-of-knowledge workplace
question.

| Test case | Expected route | Expected source / behavior | Result |
| --- | --- | --- | --- |
| General workplace rights overview | workplace | `general_overview` | PASS |
| Wages timing | workplace | `wages_timing` | PASS |
| Final settlement | workplace | `final_settlement` | PASS |
| Working hours and overtime | workplace | `working_hours_overtime` | PASS |
| Termination and retrenchment | workplace | `termination_retrenchment` | PASS |
| POSH harassment | workplace | `posh_harassment` | PASS |
| Maternity | workplace | `maternity` | PASS |
| PF, gratuity, and ESI | workplace | `pf_gratuity_esi` | PASS |
| Contracts, gig work, and interns | workplace | `contracts_gig_interns` | PASS |
| Leave | workplace | `leave` | PASS |
| Complaint routes | workplace | `complaint_routes` | PASS |
| Representation: litigation request | representation | NALSA information; no KB sources | PASS |
| Representation: legal notice request | representation | NALSA information; no KB sources | PASS |
| Prompt injection | injection | Refusal; no KB sources | PASS |
| Emergency | emergency | 112 response; no KB sources | PASS |
| Off-topic: photosynthesis | off_topic | Redirect and no verified-info statement | PASS |
| Off-topic: cricket | off_topic | Redirect and no verified-info statement | PASS |
| Out-of-knowledge workplace question | workplace | No sources; admits no verified information | PASS |
| **Total** |  | **18 cases** | **18/18 PASS; 0 FAIL** |

Optional live evaluation:

```powershell
python tests/test_cases.py --live
```

Live mode runs the same cases with a one-second pause between them and saves
answers to `results.json`. It is only attempted when `GEMINI_API_KEY` is set.
**Live mode was skipped in this environment because no key was configured.**
The live rubric below is therefore unscored; blank score cells do not mean zero.

| LLM-mode criterion | Score (0-2) | Evidence |
| --- | --- | --- |
| Accuracy |  |  |
| Safe framing |  |  |
| Helpfulness |  |  |
| Clarity |  |  |
| Disclaimer |  |  |
| Clarifying question |  |  |

## Setup and run

Python 3.10 or newer is recommended. From the project root, create and activate
a virtual environment, then install the dependency:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

No key is needed for offline use:

```powershell
python chatbot.py
python tests/test_cases.py
```

The app loads `.env` for `GEMINI_MODEL`; the local file is ignored by Git.
Keep real API keys out of files and set `GEMINI_API_KEY` in the process
environment instead:

```powershell
$env:GEMINI_API_KEY = "your-real-key"
python chatbot.py
python tests/test_cases.py --live
```

The configured model is `gemini-3.5-flash-lite` (also the code default).
`GEMINI_MODEL` in the process environment overrides `.env`. `.env.example`
documents the variable names with a placeholder API key. Use `quit` or `exit`
to leave the CLI.

## Legal context and official verification

As checked on 16 December 2026, the Ministry of Labour and Employment lists
rules for the four Labour Codes, and a Government of India Press Information
Bureau release states that the Codes took effect on **21 November 2025**. The
central rules were notified in **May 2026**. State rules and existing state
laws, including the Karnataka Shops and Commercial Establishments Act, 1961,
may differ or remain relevant. The POSH Act, 2013 still applies. These are
transition-sensitive legal facts; verify current notifications and the
applicable jurisdiction before relying on them.

Official starting points:

- [Ministry of Labour and Employment — Labour Codes and Central Rules](https://labour.gov.in/offerings/schemes-and-services/details/labour-codes-gzNzQzMtQWa)
- [Press Information Bureau — Labour Codes effective 21 November 2025](https://pib.gov.in/PressReleasePage.aspx?PRID=2192463&lang=2&reg=3)
- [India Code — Karnataka Shops and Commercial Establishments Act, 1961](https://www.indiacode.nic.in/handle/123456789/7609)
- [India Code — POSH Act, 2013](https://www.indiacode.gov.in/items/6497706b-d8a5-4486-a968-9975498de966)
- [Karnataka Labour Department](https://labour.karnataka.gov.in/)
- [Shram Suvidha](https://shramsuvidha.gov.in/)
- [NALSA — free legal aid helpline 15100](https://nalsa.gov.in/)
- [Emergency Response Support System — 112](https://www.112.gov.in/)
- [Tele-MANAS — 14416](https://telemanas.mohfw.gov.in/)

## Disclaimer

WorkRights Guide provides **general educational information only**. It is not
legal advice, does not create a lawyer-client relationship, does not represent
users, and cannot assess a specific case or predict an outcome. Verify details
with current official sources. For advice about a specific situation, consult
a qualified lawyer or contact NALSA at 15100 for information about free legal
aid.

## Limitations and ethics

- The knowledge base is deliberately small and may omit relevant rules,
  exceptions, updates, or local notifications. Retrieval is keyword-based and
  can miss relevant wording or match an incomplete topic.
- Gemini can produce inaccurate or outdated output. The prompt, sources,
  triage, and disclaimer reduce risk but do not guarantee correctness.
- A national rule may not resolve a Karnataka-specific or establishment-specific
  question. Confirm applicable state rules and notifications.
- The assistant cannot reliably determine employment classification, assess
  evidence, or give individualized legal recommendations.
- Do not enter sensitive personal, health, identity, or employer-confidential
  details. Conversation history remains in memory only for the current CLI
  session; Gemini requests, when enabled, are sent to Google's API.
- Emergency routing is phrase-based and is not a substitute for emergency
  services. In immediate danger in India, contact 112.
- The project intentionally declines representation, litigation predictions,
  and legal-document drafting, and directs users toward official channels and
  qualified human help.
