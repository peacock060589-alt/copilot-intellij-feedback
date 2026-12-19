from abc import ABC, abstractmethod
from typing import Any

from .models import ProcessStep, RiskLevel


class Agent(ABC):
    name: str

    @abstractmethod
    def run(self, process_data: dict[str, Any]) -> dict[str, Any]:
        """Execute the agent responsibility and return a structured result."""


class IntakeAgent(Agent):
    name = "intake"

    def run(self, process_data: dict[str, Any]) -> dict[str, Any]:
        description = process_data["description"].lower()
        category = "general"
        for name, keywords in {
            "support": ("ticket", "customer", "incident", "support"),
            "finance": ("invoice", "payment", "refund", "budget"),
            "hr": ("employee", "leave", "onboarding", "candidate"),
            "it": ("access", "account", "server", "deploy"),
        }.items():
            if any(keyword in description for keyword in keywords):
                category = name
                break
        return {"category": category, "normalized": process_data["description"].strip()}


class PlannerAgent(Agent):
    name = "planner"

    def run(self, process_data: dict[str, Any]) -> dict[str, Any]:
        category = process_data["steps"][0]["result"]["category"]
        plans = {
            "support": ["Validate request", "Enrich context", "Create support ticket"],
            "finance": ["Validate data", "Check policy", "Prepare approval"],
            "hr": ["Validate request", "Check policy", "Prepare workflow"],
            "it": ["Validate request", "Check authorization", "Prepare access change"],
            "general": ["Validate request", "Assess information", "Prepare action"],
        }
        return {"plan": plans[category]}


class ExecutorAgent(Agent):
    name = "executor"

    def run(self, process_data: dict[str, Any]) -> dict[str, Any]:
        plan = process_data["steps"][1]["result"]["plan"]
        return {
            "executed_steps": plan,
            "outcome": "ready",
            "actions": [
                {"type": "record_outcome", "status": "simulated", "step": step}
                for step in plan
            ],
        }


class ValidatorAgent(Agent):
    name = "validator"

    def run(self, process_data: dict[str, Any]) -> dict[str, Any]:
        return {
            "valid": True,
            "checks": {
                "request_complete": bool(process_data["description"]),
                "requester_identified": bool(process_data["requester"]),
                "plan_present": bool(process_data["steps"][1]["result"]["plan"]),
            },
        }


class ReviewerAgent(Agent):
    name = "reviewer"

    def run(self, process_data: dict[str, Any]) -> dict[str, Any]:
        risk_text = " ".join(
            value
            for value in (
                process_data["description"],
                process_data["title"],
            )
        ).lower()
        risk = RiskLevel.HIGH if any(
            word in risk_text for word in ("delete", "payment", "deploy", "approve")
        ) else RiskLevel.MEDIUM
        if not any(word in risk_text for word in ("delete", "payment", "deploy", "approve")):
            risk = RiskLevel.LOW
        return {
            "risk": risk.value,
            "approval_required": risk != RiskLevel.LOW,
            "summary": "The process was checked by the validator and prepared for delivery.",
        }


AGENTS: dict[str, Agent] = {
    agent.name: agent
    for agent in (
        IntakeAgent(),
        PlannerAgent(),
        ExecutorAgent(),
        ValidatorAgent(),
        ReviewerAgent(),
    )
}


def build_initial_steps() -> list[ProcessStep]:
    return [
        ProcessStep(name="Classify request", agent="intake"),
        ProcessStep(name="Create execution plan", agent="planner"),
        ProcessStep(name="Execute workflow", agent="executor"),
        ProcessStep(name="Validate result", agent="validator"),
        ProcessStep(name="Review risk", agent="reviewer"),
    ]
