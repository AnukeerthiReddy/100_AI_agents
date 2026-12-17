"""Real AG2 (AutoGen) wiring of the same conversation roles.

Requires: pip install ag2   (import name: autogen; see
requirements.txt). The core pipeline deliberately does not depend on
it, so tests/CI run anywhere; this module wires the identical
deterministic role functions as AG2 ``ConversableAgent``s in a
``GroupChat`` with a ``GroupChatManager``, each agent replying by
running its role over the shared state. Decisions stay deterministic
— no LLM is configured for the role agents (``llm_config=False``);
the optional Ollama narrator still runs post-decision only.

Written against the documented AG2 API (ConversableAgent /
GroupChat / GroupChatManager / register_reply / initiate_chat); it
was not executed in the build environment, where ag2/autogen is not
installed — the CLI exits 2 with an install hint in that case.
"""
from __future__ import annotations

from .data import intake
from .models import TriageState
from .ollama_client import maybe_explain
from .roles import ROLE_PIPELINE

ROLE_NAMES = ["Intake", "SafetyScreener", "TradeClassifier",
              "PriorityScorer", "HistoryChecker", "Coordinator"]


def build_agents(state: TriageState):
    """Create one ConversableAgent per role over shared state."""
    from autogen import ConversableAgent, GroupChat, GroupChatManager

    agents = []
    # Intake (parse/redact) runs first, then the check roles in order.
    role_fns = [None] + ROLE_PIPELINE
    for name, fn in zip(ROLE_NAMES, role_fns):
        agent = ConversableAgent(
            name=name,
            system_message=(
                f"You are the {name} in a tenant-maintenance triage "
                "conversation. You apply deterministic rules only; "
                "you never dispatch vendors, message tenants, or "
                "authorise spend."),
            llm_config=False,
            human_input_mode="NEVER",
        )

        def _reply(recipient, messages, sender, config, _fn=fn,
                   _name=name):
            if _fn is not None:
                _fn(state)
            last = state.transcript[-1]["message"] \
                if state.transcript else ""
            return True, f"[{_name}] {last}"

        agent.register_reply([ConversableAgent], _reply)
        agents.append(agent)

    groupchat = GroupChat(agents=agents, messages=[], max_round=12,
                          speaker_selection_method="round_robin")
    manager = GroupChatManager(groupchat=groupchat, llm_config=False)
    return agents, manager


def triage_with_ag2(raw: dict, use_ollama: bool = False) -> TriageState:
    """Run the identical roles as an AG2 GroupChat conversation.

    Raises ImportError if the ag2 package is not installed.
    """
    import autogen  # noqa: F401  (ImportError propagates to CLI)

    state = TriageState(raw=raw)
    state = intake(state)
    agents, manager = build_agents(state)
    # Kick off the round-robin conversation; each agent's registered
    # reply runs its deterministic role over the shared state.
    agents[0].initiate_chat(
        manager,
        message="Triage the maintenance ticket batch. Roles speak "
                "in order: " + " -> ".join(ROLE_NAMES) + ".",
        max_turns=len(ROLE_NAMES),
    )
    if use_ollama:
        state.llm_explanation, state.llm_status = maybe_explain(state)
        state.roles_run.append("OllamaNarrator")
    return state
