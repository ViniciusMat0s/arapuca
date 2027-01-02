"""Domain failures contain only stable codes; never attach transport messages or secrets."""

from enum import StrEnum, auto


class ErrorCode(StrEnum):
    SCOPE_DENIED = "scope_denied"
    BUDGET_DENIED = "budget_denied"
    SECRET_UNAVAILABLE = auto()
    INVALID_CONFIGURATION = "invalid_configuration"
    HOST_KEY_MISMATCH = "host_key_mismatch"
    AUTHENTICATION_FAILED = "authentication_failed"
    TIMEOUT = "timeout"
    RESPONSE_LIMIT = "response_limit"
    INVALID_EVIDENCE = "invalid_evidence"
    CONNECTION_FAILED = "connection_failed"
    CLOSED = "adapter_closed"
    BUSY = "adapter_busy"


class NetworkAuditError(Exception):
    def __init__(self, code: ErrorCode) -> None:
        self.code = code
        super().__init__(code.value)


class ScopeDenied(NetworkAuditError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.SCOPE_DENIED)


class AuthenticationFailed(NetworkAuditError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.AUTHENTICATION_FAILED)


class HostKeyMismatch(NetworkAuditError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.HOST_KEY_MISMATCH)


class AuditTimeout(NetworkAuditError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.TIMEOUT)


class ResponseLimitExceeded(NetworkAuditError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.RESPONSE_LIMIT)


class InvalidEvidence(NetworkAuditError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.INVALID_EVIDENCE)


class SecretUnavailable(NetworkAuditError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.SECRET_UNAVAILABLE)
