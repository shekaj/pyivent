"""Exception hierarchy for pyivent."""

from __future__ import annotations


class IVentError(Exception):
    """Base exception for all pyivent errors."""


class IVentConnectionError(IVentError):
    """Raised when the client is not started or has no known master."""


class IVentTimeoutError(IVentError, TimeoutError):
    """Raised when a discovery seek or RPC call times out."""


class IVentProtocolError(IVentError):
    """Raised when a received datagram violates the expected protocol."""


class IVentAckError(IVentError):
    """Raised when the master acknowledges a write with a non-zero status."""

    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__(f"Master rejected write with ack status {status}")
