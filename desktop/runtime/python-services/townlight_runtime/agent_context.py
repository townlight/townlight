# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Says whether an outside agent makes the current in-process request.

Only ``agent_gateway`` sets this value. Routes read it when a saved record must
say that an agent, and not a person, wrote the text.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_agent_name: ContextVar[str | None] = ContextVar("townlight_agent_name", default=None)


def current_agent() -> str | None:
    """Return the agent key's name, or None when a person makes the request."""
    return _agent_name.get()


@contextmanager
def agent_scope(name: str) -> Iterator[None]:
    token = _agent_name.set(name)
    try:
        yield
    finally:
        _agent_name.reset(token)
