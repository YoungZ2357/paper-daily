"""Delivery channels (Notifier abstraction).

S0: only the abstract interface is needed (the graph prints to stdout).
EmailNotifier (SMTP) and IlinkNotifier (ClawBot) are implemented in S1.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class Notifier(ABC):
    """A delivery channel for the assembled digest."""

    @abstractmethod
    def send(
        self,
        *,
        subject: str,
        markdown: str,
        plaintext: str,
        attachment_path: str | None = None,
    ) -> None:
        """Deliver the digest. Implementations raise on failure; the deliver
        node isolates per-channel errors (see tasks/00-overview.md §5)."""
        raise NotImplementedError
