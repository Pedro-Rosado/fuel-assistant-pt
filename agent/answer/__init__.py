"""Answer pipeline (ADR-004): evidence from tools -> validate model text -> render tags.

    evidence = Evidence(); evidence.add(tool_result) ...      # every tool result of the turn
    errors = validate(model_text, evidence)                    # [] when the text is grounded
    errors = errors or style_errors(model_text, evidence)      # [] when it also reads well (rule 7)
    final = render(model_text, evidence) if not errors else ...  # retry / escalate / fallback(evidence)
"""

from agent.answer.evidence import Evidence
from agent.answer.fallback import fallback
from agent.answer.render import FALLBACK_MEMORY, FinalAnswer, memory_text, render
from agent.answer.style import style_errors
from agent.answer.validate import validate

__all__ = ["FALLBACK_MEMORY", "Evidence", "FinalAnswer", "fallback", "memory_text", "render", "style_errors", "validate"]