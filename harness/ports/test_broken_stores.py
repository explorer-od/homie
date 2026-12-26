"""Stores that mix one home's receipts with another's; the shared tests must refuse each."""

from harness.ports.errors import ReceiptConflictError
from harness.ports.storage import (
    AppendRequest,
    FakeStore,
    UndoOutcome,
    UndoRequest,
    WriteOutcome,
    same_request,
)


class _SharesReceiptsAcrossHomes(FakeStore):
    def __init__(self) -> None:
        super().__init__()
        self._one_book: dict[str, tuple[str, str]] = {}

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        self._first[home_id] = self._one_book
        return super().append_entry(home_id, request, deadline_s=deadline_s)


class _KeepsUndoneReceiptsForAllHomes(FakeStore):
    def __init__(self) -> None:
        super().__init__()
        self._undone_words: dict[str, tuple[str, str]] = {}

    def undo_request(self, home_id: str, request: UndoRequest, *, deadline_s: float) -> UndoOutcome:
        outcome = super().undo_request(home_id, request, deadline_s=deadline_s)
        if outcome.undone:
            self._undone_words[request.receipt_id] = self._first[home_id][request.receipt_id]
        return outcome

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        words = self._undone_words.get(request.receipt_id)
        if words is None:
            return super().append_entry(home_id, request, deadline_s=deadline_s)
        if not same_request(words[0], words[1], request):
            raise ReceiptConflictError("receipt already used for another entry")
        self._audit(home_id, request.audit_event, "undone", request.now_s)
        return WriteOutcome(added=False, entry_id="", receipt_id=request.receipt_id)


class _UndoRemovesReceiptInEveryHome(FakeStore):
    def undo_request(self, home_id: str, request: UndoRequest, *, deadline_s: float) -> UndoOutcome:
        outcome = super().undo_request(home_id, request, deadline_s=deadline_s)
        if outcome.undone:
            for other, bucket in self._entries.items():
                if other != home_id:
                    bucket[:] = [e for e in bucket if e.receipt_id != request.receipt_id]
        return outcome


CROSS_HOME_RECEIPT_STORES: dict[str, type[FakeStore]] = {
    "all homes share one receipt book": _SharesReceiptsAcrossHomes,
    "undone receipts are kept for every home": _KeepsUndoneReceiptsForAllHomes,
    "an undo removes its receipt's entry in every home": _UndoRemovesReceiptInEveryHome,
}
