"""Answer pipeline (ADR-004): evidence from tools -> validate model text -> render tags.

    evidence = Evidence(); evidence.add(tool_result) ...      # every tool result of the turn
    errors = validate(model_text, evidence)                    # [] when the text is grounded
    final = render(model_text, evidence) if not errors else ...  # retry / escalate / fallback(evidence)
"""

from agent.answer.evidence import Evidence
from agent.answer.fallback import fallback
from agent.answer.render import FinalAnswer, render
from agent.answer.validate import validate

__all__ = ["Evidence", "FinalAnswer", "fallback", "render", "validate"]