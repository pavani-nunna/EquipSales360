"""Central AI assistant: builds grounded context, calls a provider, and degrades safely.

Guardrails (also sent to live models as the system prompt):
* advisory only: never approves, signs, pays, commits or accepts risk;
* never invents vendors, prices, certifications or performance numbers;
* separates facts from assumptions; says when information is missing;
* every answer ends with a reminder that a person must review it.
"""
from db.connection import insert, one, rows
from ai.provider import ProviderError, get_provider

SYSTEM_PROMPT = (
    "You are an advisory assistant inside an enterprise AI adoption platform. You support human decision-makers; you never decide. "
    "Never approve investments, sign contracts, authorise payments, make binding decisions or accept risks. "
    "Never invent vendors, prices, certifications, benchmarks or performance figures. Use only the context supplied. "
    "Clearly separate facts, assumptions and estimates, and state what information is missing. "
    "Do not recommend AI merely because the user wants it; say when traditional automation or process improvement is better. "
    "Keep answers concise and end by noting that a person must review your output.")
REVIEW_NOTE = "A person must review this output before it is used. It is advisory and not a decision."
TASKS = ["Explain an assessment result", "Suggest discovery questions", "Summarise risks and open issues",
         "Draft a stakeholder message", "Free question about this problem"]


def build_context(conn, problem_id):
    p = one(conn, "SELECT p.*, o.name org_name, o.industry FROM problems p JOIN organisations o ON o.id=p.org_id WHERE p.id=?", (problem_id,))
    if not p:
        return {}
    a = one(conn, "SELECT * FROM assessments WHERE problem_id=? ORDER BY version DESC LIMIT 1", (problem_id,))
    risks = rows(conn, "SELECT title, likelihood, impact, status FROM risks WHERE problem_id=? ORDER BY likelihood*impact DESC LIMIT 5", (problem_id,))
    return {"problem": p, "assessment": a, "risks": risks}


def _context_text(ctx):
    if not ctx:
        return "No problem selected."
    p, a = ctx["problem"], ctx.get("assessment")
    lines = [f"Organisation: {p['org_name']} ({p.get('industry') or 'industry not recorded'})", f"Problem: {p['title']}",
             f"Description: {p.get('description') or 'not recorded'}", f"Process area: {p.get('process_area') or 'not recorded'}",
             f"Pain points: {p.get('pain_points') or 'not recorded'}", f"Data available: {p.get('data_available')}",
             f"Estimated annual cost: {p.get('est_annual_cost') if p.get('est_annual_cost') is not None else 'unknown'} (basis: {p.get('cost_basis')})"]
    if a:
        lines += [f"Assessment classification: {a['classification']} ({a['total_percent']}%, confidence {a['confidence']})",
                  f"Rationale: {a['rationale']}", f"Missing information: {a['missing_info'] or 'none recorded'}"]
    else:
        lines.append("No assessment has been completed yet.")
    for r in ctx.get("risks", []):
        lines.append(f"Risk: {r['title']} (L{r['likelihood']} x I{r['impact']}, {r['status']})")
    return "\n".join(lines)


def _demo_answer(task, question, ctx):
    p = ctx.get("problem") if ctx else None
    a = ctx.get("assessment") if ctx else None
    if not p:
        return "Select a problem so I can ground the answer in your records. (Demo mode: rule-based templates, not a language model.)"
    if task == TASKS[0]:
        if not a:
            return "No assessment exists yet for this problem. Complete the AI Opportunity Assessment first; then I can explain the result."
        return (f"Classification: {a['classification']} (score {a['total_percent']}%, confidence {a['confidence']}).\n\nWhy:\n{a['rationale']}\n\n"
                f"Still unknown:\n{a['missing_info'] or 'No criteria were left unknown.'}\n\nThe classification does not use anyone's preference for AI.")
    if task == TASKS[1]:
        qs = ["How often does the problem occur, and what does one occurrence cost (time, money, safety)?",
              "What data is recorded today, for how long, and who owns it?",
              "How are decisions made today, and who must stay accountable for them?",
              "What would 'success' look like in numbers, and over what period?",
              "What happens when the system is wrong - how costly and how quickly can a person correct it?"]
        if (p.get("process_area") or "").strip():
            qs.insert(1, f"Within '{p['process_area']}': which steps are rule-based and which need judgement or pattern recognition?")
        return "Suggested discovery questions:\n" + "\n".join(f"{i}. {q}" for i, q in enumerate(qs, 1))
    if task == TASKS[2]:
        if not ctx.get("risks"):
            return "No risks are recorded for this problem yet. Typical areas to consider: data quality, false alarms, user trust, integration effort, over-reliance on automated output."
        return "Recorded risks (highest first):\n" + "\n".join(f"- {r['title']}: likelihood {r['likelihood']}, impact {r['impact']}, status {r['status']}" for r in ctx["risks"])
    if task == TASKS[3]:
        return (f"Draft message (edit before sending):\n\nSubject: {p['title']} - next steps\n\nHello,\n\nWe are reviewing '{p['title']}' at {p['org_name']}. "
                "We would value your input on how the current process works and what would make a change useful for your team. "
                "No decision has been made; any proposal will be reviewed by the responsible approvers.\n\nCould we find 30 minutes this week?\n\nThank you.")
    return ("Demo mode cannot answer free-form questions. Connect a provider (see Settings) or use one of the structured tasks. "
            f"Your question was: {question or '(empty)'}")


def ask(conn, actor_name, task, question, problem_id=None, env=None, provider=None):
    """Returns dict: text, mode ('demo'|'live'|'fallback'), provider, notice."""
    ctx = build_context(conn, problem_id) if problem_id else {}
    provider = provider or get_provider(env)
    mode, notice = "demo", "Demo mode: rule-based templates, not a language model. No AI provider is connected."
    text = None
    if provider.is_live:
        if not provider.configured:
            mode, notice = "fallback", f"{provider.name} is selected but its API key is not set; showing demo-mode output instead."
        else:
            try:
                text = provider.complete(SYSTEM_PROMPT, f"Task: {task}\nQuestion: {question or '(none)'}\n\nContext:\n{_context_text(ctx)}")
                mode, notice = "live", f"Generated by {provider.name} ({provider.model}). Verify before use."
            except ProviderError as e:
                mode, notice = "fallback", f"{provider.name} call failed ({e}); showing demo-mode output instead."
    if text is None:
        text = _demo_answer(task, question, ctx)
    text = f"{text}\n\n{REVIEW_NOTE}"
    insert(conn, "assistant_log", {"actor": actor_name, "provider": provider.name, "mode": mode, "task": task,
                                   "prompt_summary": (question or task)[:300], "response_summary": text[:300], "note": notice})
    conn.commit()
    return {"text": text, "mode": mode, "provider": provider.name, "notice": notice}


def generate(conn, actor_name, task, prompt, env=None, provider=None):
    """Run a free-form generation task with the configured provider, or report that none is usable.

    Returns {"text": str | None, "mode": "demo" | "live" | "fallback", "provider": str, "notice": str}.
    ``text`` is None whenever no live answer was produced (demo mode, missing key or failed call):
    the caller then uses its own deterministic, rule-based template. The attempt is logged.
    """
    provider = provider or get_provider(env)
    text, mode, notice = None, "demo", "Offline template: no AI provider is connected, so this was produced by fixed rules, not a language model."
    if provider.is_live:
        if not provider.configured:
            mode, notice = "fallback", f"{provider.name} is selected but its API key is not set; the offline template was used instead."
        else:
            try:
                text = provider.complete(SYSTEM_PROMPT, prompt)
                mode, notice = "live", f"Generated by {provider.name} ({provider.model}). Verify before use."
            except ProviderError as e:
                mode, notice = "fallback", f"{provider.name} call failed ({e}); the offline template was used instead."
    insert(conn, "assistant_log", {"actor": actor_name, "provider": provider.name, "mode": mode, "task": task,
                                   "prompt_summary": prompt[:300], "response_summary": (text or "(offline template)")[:300], "note": notice})
    conn.commit()
    return {"text": text, "mode": mode, "provider": provider.name, "notice": notice}
