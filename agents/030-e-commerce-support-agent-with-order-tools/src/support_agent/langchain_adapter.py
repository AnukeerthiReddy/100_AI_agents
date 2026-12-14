"""LangChain adapter: expose the same registry as StructuredTools.

Optional dependency (`langchain-core`), verified against 1.9.4. This is how
the tools plug into a LangChain/LangGraph agent; the registry stays the
single source of truth for schemas, validation, and guardrails. A Pydantic
args model is generated per tool from the registry spec, so LangChain-side
validation matches registry-side validation.
"""
from __future__ import annotations

from .tools import ToolRegistry


def to_langchain_tools(registry: ToolRegistry):
    try:
        from langchain_core.tools import StructuredTool
        from pydantic import Field, create_model
    except ImportError as e:  # pragma: no cover
        raise RuntimeError(
            "langchain-core is required for the LangChain adapter: "
            "pip install -r requirements.txt") from e

    tools = []
    for spec in registry.list_tools():
        name = spec["name"]
        fields = {}
        for field_name, schema in spec["parameters"].items():
            if schema.get("required"):
                fields[field_name] = (str, Field(
                    ..., description=schema.get("description", "")))
            else:
                fields[field_name] = (str, Field(
                    default="", description=schema.get("description", "")))
        args_model = create_model(f"{name}_args", **fields)

        def _run(_name=name, **kwargs):
            # Drop empty optionals so registry defaults apply.
            kwargs = {k: v for k, v in kwargs.items() if v != ""}
            return registry.call(_name, kwargs)

        tools.append(StructuredTool.from_function(
            func=_run, name=name, description=spec["description"],
            args_schema=args_model))
    return tools
