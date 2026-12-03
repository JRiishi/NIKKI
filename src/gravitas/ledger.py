import os
import time
import hashlib
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class EvidenceRecord(BaseModel):
    id: str
    criterion_id: str
    validator: str  # test_runner | ast_lint | static_analysis | diff_inspect
    evidence: str
    timestamp: float
    mutation_epoch: int
    passed: bool = True

class FailureRecord(BaseModel):
    task_id: str
    action: str
    fingerprint: str
    reason: str
    timestamp: float

class FileReadRecord(BaseModel):
    path: str
    sha256: str
    timestamp: float
    total_lines: int

class ReconnaissanceTracker:
    """
    Invariant 1: Ground before mutating.
    Tracks file reads and content hashes to ensure the agent never operates on assumed state.
    """
    def __init__(self):
        self.read_records: Dict[str, FileReadRecord] = {}

    @staticmethod
    def compute_sha256(path: str) -> Optional[str]:
        if not os.path.isfile(path):
            return None
        try:
            h = hashlib.sha256()
            with open(path, "rb") as f:
                while chunk := f.read(8192):
                    h.update(chunk)
            return h.hexdigest()
        except Exception:
            return None

    def record_read(self, path: str, total_lines: int = 0) -> None:
        norm_path = os.path.normpath(path).replace("\\", "/")
        h = self.compute_sha256(path)
        if h:
            self.read_records[norm_path] = FileReadRecord(
                path=norm_path,
                sha256=h,
                timestamp=time.time(),
                total_lines=total_lines
            )

    def is_grounded(self, path: str) -> bool:
        """
        Check if an existing file has been read in this session,
        and its on-disk hash still matches what was read.
        New non-existent files are considered grounded by definition.
        """
        if not os.path.isfile(path):
            return True  # Creating a new file does not require pre-read

        norm_path = os.path.normpath(path).replace("\\", "/")
        record = self.read_records.get(norm_path)
        if not record:
            return False

        current_hash = self.compute_sha256(path)
        return current_hash == record.sha256

class EvidenceLedger:
    """
    Invariant 3 & 5: Completion needs evidence & Satisfy the contract.
    Append-only log of verification evidence with mutation-epoch tracking.
    """
    def __init__(self):
        self.records: List[EvidenceRecord] = []
        self.file_mutation_epochs: Dict[str, int] = {}
        self.current_epoch: int = 0

    def record_mutation(self, path: str) -> int:
        """Advance mutation epoch when a file is modified."""
        self.current_epoch += 1
        norm = os.path.normpath(path).replace("\\", "/")
        self.file_mutation_epochs[norm] = self.current_epoch
        return self.current_epoch

    def add_evidence(self, criterion_id: str, validator: str, evidence: str, passed: bool = True) -> EvidenceRecord:
        record = EvidenceRecord(
            id=f"EV-{len(self.records)+1:03d}",
            criterion_id=criterion_id,
            validator=validator,
            evidence=evidence,
            timestamp=time.time(),
            mutation_epoch=self.current_epoch,
            passed=passed
        )
        self.records.append(record)
        return record

    def is_criterion_freshly_verified(self, criterion_id: str, target_module: Optional[str] = None) -> bool:
        """
        Verify that evidence exists for this criterion, passed, and was recorded
        AFTER the latest mutation of its target module.
        """
        relevant_records = [r for r in self.records if r.criterion_id == criterion_id and r.passed]
        if not relevant_records:
            return False

        latest_record = relevant_records[-1]

        if target_module:
            norm_target = os.path.normpath(target_module).replace("\\", "/")
            target_epoch = self.file_mutation_epochs.get(norm_target, 0)
            if latest_record.mutation_epoch < target_epoch:
                return False  # Stale evidence: file was modified after test passed!

        return True

class FailureLedger:
    """
    Invariant 4: Never exact-retry a failure.
    Append-only log of failure fingerprints to detect cyclic retry loops.
    """
    def __init__(self):
        self.records: List[FailureRecord] = []

    @staticmethod
    def make_fingerprint(action: str, target: str, error_snippet: str) -> str:
        s = f"{action}:{target}:{error_snippet[:120]}"
        return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]

    def record_failure(self, task_id: str, action: str, target: str, reason: str) -> FailureRecord:
        fp = self.make_fingerprint(action, target, reason)
        record = FailureRecord(
            task_id=task_id,
            action=action,
            fingerprint=fp,
            reason=reason,
            timestamp=time.time()
        )
        self.records.append(record)
        return record

    def is_exact_retry(self, action: str, target: str, reason_probe: str) -> bool:
        fp = self.make_fingerprint(action, target, reason_probe)
        for r in self.records:
            if r.fingerprint == fp:
                return True
        return False

    def count_failures_for_task(self, task_id: str) -> int:
        return sum(1 for r in self.records if r.task_id == task_id)

