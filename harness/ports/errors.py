"""Named port failure types (PRT-2)."""


class PortError(Exception):
    """Base error for all harness ports, with what a model had used by then."""

    def __init__(
        self,
        message: str = "",
        *,
        input_tokens: int = 0,
        output_tokens: int = 0,
        usage_unknown: bool = False,
    ) -> None:
        super().__init__(message)
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.usage_unknown = usage_unknown


class PortTimeoutError(PortError):
    """Raised when a port call exceeds its deadline."""


class StorageError(PortError):
    """Base error for storage operations."""


class StorageFullError(StorageError):
    """Raised when storage has no space left."""


class StorageCorruptError(StorageError):
    """Raised when stored data is damaged or unreadable."""


class ReceiptConflictError(StorageError):
    """Raised when a receipt id is reused for a different entry."""


class HomeErasedError(StorageError):
    """Raised when a write targets a home that has been erased."""


class ClockError(PortError):
    """Raised when the clock cannot supply a valid time."""


class PatchLinkError(PortError):
    """Base error for patch communication."""


class PatchOfflineError(PatchLinkError):
    """Raised when a patch is not connected."""


class EngineError(PortError):
    """Raised when the engine or its model cannot be used."""


class ToolError(PortError):
    """Raised when a tool server refuses or cannot be reached before anything was done."""
