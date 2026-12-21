from datetime import datetime
from uuid import uuid4

from .agents import AGENTS, build_initial_steps
from .models import (
    Process,
    ProcessRequest,
    ProcessStatus,
    RiskLevel,
    StepState,
    utc_now,
)
from .storage import Storage


class ProcessOrchestrator:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    def submit(self, request: ProcessRequest) -> Process:
        now = utc_now()
        process = Process(
            id=str(uuid4()),
            title=request.title,
            description=request.description,
            requester=request.requester,
            metadata=request.metadata,
            status=ProcessStatus.RUNNING,
            risk=RiskLevel.LOW,
            steps=build_initial_steps(),
            created_at=now,
            updated_at=now,
        )
        self.storage.add_audit_event(
            process.id,
            request.requester,
            "process_submitted",
            {"title": request.title},
            now.isoformat(),
        )
        self._execute(process)
        return process

    def _execute(self, process: Process) -> None:
        process.status = ProcessStatus.RUNNING
        try:
            for step in process.steps:
                step.status = StepState.RUNNING
                process.updated_at = utc_now()
                self.storage.save_process(process.model_dump(mode="json"))
                result = AGENTS[step.agent].run(
                    {
                        **process.model_dump(mode="python"),
                        "steps": [item.model_dump(mode="python") for item in process.steps],
                        "risk": process.risk.value,
                    }
                )
                step.result = result
                step.status = StepState.COMPLETED
                if step.agent == "reviewer":
                    process.risk = RiskLevel(result["risk"])
                    process.approval_required = result["approval_required"]

                    if process.approval_required:
                        process.status = ProcessStatus.PENDING_APPROVAL
                        self.storage.save_process(process.model_dump(mode="json"))
                        self.storage.add_audit_event(
                            process.id,
                            "system",
                            "approval_required",
                            {"risk": process.risk.value},
                            utc_now().isoformat(),
                        )
                        return

                process.updated_at = utc_now()
                self.storage.save_process(process.model_dump(mode="json"))

            process.status = ProcessStatus.COMPLETED
            process.updated_at = utc_now()
            self.storage.save_process(process.model_dump(mode="json"))
            self.storage.add_audit_event(
                process.id,
                "system",
                "process_completed",
                {"status": process.status.value},
                process.updated_at.isoformat(),
            )
        except Exception as error:
            process.status = ProcessStatus.FAILED
            process.updated_at = utc_now()
            for step in process.steps:
                if step.status == StepState.RUNNING:
                    step.status = StepState.FAILED
                    step.error = str(error)
            self.storage.save_process(process.model_dump(mode="json"))
            self.storage.add_audit_event(
                process.id,
                "system",
                "process_failed",
                {"error": str(error)},
                process.updated_at.isoformat(),
            )

    def approve(self, process_id: str, approver: str, approved: bool, comment: str) -> Process:
        stored = self.storage.get_process(process_id)
        if stored is None:
            raise KeyError(process_id)
        process = Process.model_validate(stored)
        if process.status != ProcessStatus.PENDING_APPROVAL:
            raise ValueError("Process is not awaiting approval")

        if not approved:
            process.status = ProcessStatus.REJECTED
        else:
            process.approved_by = approver
            process.status = ProcessStatus.COMPLETED

        process.updated_at = utc_now()
        self.storage.save_process(process.model_dump(mode="json"))
        self.storage.add_audit_event(
            process.id,
            approver,
            "process_approved" if approved else "process_rejected",
            {"comment": comment},
            process.updated_at.isoformat(),
        )
        return process

    def get(self, process_id: str) -> Process | None:
        stored = self.storage.get_process(process_id)
        return Process.model_validate(stored) if stored else None

    def list(self) -> list[Process]:
        return [Process.model_validate(item) for item in self.storage.list_processes()]
