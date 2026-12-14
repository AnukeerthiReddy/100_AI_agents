"""Real CrewAI wiring for the same four specialist roles.

Design: the deterministic role functions in roles.py always run first and
make every READY / NEEDS_FIXES / ESCALATE_TO_HUMAN decision. This adapter
then builds a genuine CrewAI Crew — one Agent + Task per specialist role,
sequential process, local open-source model via Ollama — whose job is to
*narrate* the crew's findings for a human reviewer. The Crew's output is
attached as advisory text only; it cannot change a decision, exactly like
the --ollama explainer. That is the safe production pattern for healthcare
document workflows: framework for orchestration/narration, deterministic
rules for anything that gates a submission.

Requires: pip install crewai  (and a local Ollama serving qwen2.5:7b).
Imports are guarded so the dependency-free core never needs CrewAI.

Honest status: CrewAI was not installed in the build environment, so this
adapter was written against the documented CrewAI API (Agent / Task / Crew
/ Process / LLM) but NOT executed there. The deterministic crew path is
fully tested; verify this adapter in an environment with crewai installed.
"""
from __future__ import annotations

import json
import os

from .crew import run_crew
from .data import parse_dataset
from .models import CrewState
from .roles import CREW_ROLES

BACKSTORIES = {
    "Intake & Completeness Checker":
        "You are a meticulous PA intake specialist. You verify document "
        "bundles are complete and sane before anyone reviews content.",
    "Code & Documentation Matcher":
        "You match procedure/diagnosis codes and patient identity across "
        "documents. You flag mismatches; you never choose codes yourself.",
    "Payer-Requirements Auditor":
        "You audit packets against the payer's published checklist: "
        "freshness, signatures, justification elements, provider identity.",
    "Packet Coordinator":
        "You coordinate the crew, watch deadlines and privacy, and hand "
        "the human reviewer a clear decision and fix checklist.",
}


def _import_crewai():
    try:
        from crewai import Agent, Crew, LLM, Process, Task
    except ImportError as e:
        raise RuntimeError(
            "CrewAI is not installed. Install it with "
            "`pip install -r requirements.txt` (crewai), or run without "
            "--crewai for the dependency-free deterministic crew."
        ) from e
    return Agent, Crew, LLM, Process, Task


def build_crew(state: CrewState):
    """Build a CrewAI Crew narrating the deterministic findings per role.

    Only packet IDs, decisions, and rule titles/findings are shared with
    the model — never note excerpts or patient/member identifiers.
    """
    Agent, Crew, LLM, Process, Task = _import_crewai()
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
    llm = LLM(model=f"ollama/{model}", base_url=host)

    findings_by_role: dict[str, list[dict]] = {name: [] for name, _, _ in CREW_ROLES}
    for r in state.results:
        for f in r.findings:
            findings_by_role.setdefault(f.role, []).append({
                "packet_id": r.packet.packet_id,
                "decision": r.decision.value if r.decision else None,
                "rule_id": f.rule_id,
                "severity": f.severity.value,
                "title": f.title,
                "fix": f.fix,
            })

    agents, tasks = [], []
    for role_name, _role_fn, goal in CREW_ROLES:
        agent = Agent(
            role=role_name,
            goal=goal,
            backstory=BACKSTORIES[role_name],
            llm=llm,
            allow_delegation=False,
            verbose=False,
        )
        task = Task(
            description=(
                "A deterministic rules engine already checked these "
                "prior-authorization packets; decisions are final and must "
                "not be changed, and you must not give medical or coverage "
                f"advice. Your role's findings (JSON):\n"
                f"{json.dumps(findings_by_role.get(role_name, []), indent=2)}\n"
                "Summarize for a human reviewer what needs fixing or "
                "verifying, most urgent first, in at most 5 short bullets. "
                "If there are no findings, say so in one line."
            ),
            expected_output="Short bullet summary of fixes/verifications, "
                            "or one line stating no findings.",
            agent=agent,
        )
        agents.append(agent)
        tasks.append(task)

    return Crew(agents=agents, tasks=tasks, process=Process.sequential,
                verbose=False)


def check_with_crewai(raw: dict) -> CrewState:
    """Deterministic decisions first, then CrewAI narration (advisory)."""
    state = run_crew(parse_dataset(raw))
    crew = build_crew(state)  # raises RuntimeError if crewai absent
    result = crew.kickoff()
    state.llm_explanation = str(getattr(result, "raw", result)).strip()
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
    state.llm_status = f"ok (CrewAI crew narrating via ollama/{model})"
    return state
