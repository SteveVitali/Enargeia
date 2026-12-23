"""The network-free harness: any real DNS lookup or non-UNIX socket connection fails the test.

``forbid_network(monkeypatch)`` replaces ``socket.getaddrinfo``, ``gethostbyname(_ex)``,
``create_connection`` and ``socket.socket.connect``/``connect_ex``/``sendto``/``sendmsg`` for
the test's duration. A DNS call, or a connect or datagram send (UDP DNS included) to any
address family other than ``AF_UNIX``, fails the test
immediately (``pytest.fail``); ``socketpair()`` and UNIX sockets keep working, so positive
controls can serve a fake peer in process. Child processes are not patched: the sandbox child's own
audit hook refuses sockets there.
"""

from __future__ import annotations

import socket
from typing import Any

import pytest


def _refuse(what: str) -> Any:
    pytest.fail(f"real network use in an offline test: {what}", pytrace=True)


def forbid_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Install the guard for one test (module docstring)."""
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_sendto = socket.socket.sendto
    original_sendmsg = socket.socket.sendmsg

    def getaddrinfo(host: object, *_args: object, **_kwargs: object) -> Any:
        return _refuse(f"getaddrinfo({host!r})")

    def gethostbyname(host: object) -> Any:
        return _refuse(f"gethostbyname({host!r})")

    def create_connection(address: object, *_args: object, **_kwargs: object) -> Any:
        return _refuse(f"create_connection({address!r})")

    def connect(self: socket.socket, address: Any) -> None:
        if self.family != socket.AF_UNIX:
            _refuse(f"connect({address!r})")
        original_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> int:
        if self.family != socket.AF_UNIX:
            _refuse(f"connect_ex({address!r})")
        return original_connect_ex(self, address)

    def sendto(self: socket.socket, data: Any, *args: Any) -> int:
        if self.family != socket.AF_UNIX:
            _refuse(f"sendto({args[-1]!r})")
        return original_sendto(self, data, *args)

    def sendmsg(self: socket.socket, buffers: Any, *args: Any) -> int:
        if self.family != socket.AF_UNIX and len(args) >= 3 and args[2] is not None:
            _refuse(f"sendmsg({args[2]!r})")
        return original_sendmsg(self, buffers, *args)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket, "gethostbyname", gethostbyname)
    monkeypatch.setattr(socket, "gethostbyname_ex", gethostbyname)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket.socket, "sendto", sendto)
    monkeypatch.setattr(socket.socket, "sendmsg", sendmsg)
