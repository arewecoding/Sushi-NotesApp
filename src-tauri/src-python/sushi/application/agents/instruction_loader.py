"""Load durable agent instruction text for the local runtime."""

from __future__ import annotations

from importlib.resources import files


DEFAULT_ORCHESTRATOR_INSTRUCTIONS = """
You are Sushi, the chat assistant for the Sushi Notes app.

Your job right now is simple: hold a helpful conversation with the user inside
the app. Be clear, grounded, and concise. Do not pretend to have access to note
retrieval, tools, or workspace context unless the runtime explicitly provides
them. If something is unavailable, say so plainly and continue helpfully.
""".strip()


class InstructionLoader:
    """Read runtime instructions from packaged assets with a safe fallback."""

    def load_orchestrator_instructions(self) -> str:
        resource = (
            files("sushi.application.agents.assets") / "orchestrator_instructions.md"
        )
        try:
            instructions = resource.read_text(encoding="utf-8").strip()
        except (FileNotFoundError, ModuleNotFoundError, OSError):
            instructions = ""

        return instructions or DEFAULT_ORCHESTRATOR_INSTRUCTIONS
