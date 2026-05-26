from __future__ import annotations

from aegisedge.orchestrator.actions import OrchestrationAction


def generate_runbook(actions: list[OrchestrationAction]) -> str:
    lines = [
        "# AegisEdge Autonomous Operations Runbook",
        "",
        "This runbook is generated from the latest routing decision and incident state.",
        "",
    ]

    if not actions:
        lines.append("No actions required.")
        return "\n".join(lines)

    for idx, action in enumerate(actions, start=1):
        lines.extend([
            f"## Step {idx}: {action.action_type.replace('_', ' ').title()}",
            "",
            f"- Target: `{action.target_node}`",
            f"- Status: `{action.status}`",
            f"- Risk: `{action.risk_level}`",
            f"- Reason: {action.reason}",
            "",
            "Command preview:",
            "",
            "```bash",
            action.command_preview,
            "```",
            "",
        ])

    return "\n".join(lines)
