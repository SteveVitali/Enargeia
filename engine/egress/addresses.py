"""Which resolved addresses a fetch may connect to: the deny-range list (G3 section 6).

Only globally routable destinations are allowed. An address is prohibited when ``ipaddress``
does not report it global, when it is private, loopback, link-local, multicast, reserved,
unspecified or (IPv6) site-local, or when it falls in one of the explicit ranges below or in the
plan's own denied networks. The explicit ranges are listed even where the ``ipaddress`` flags
already cover them, because the flags change between Python versions (Python 3.13 reports
``::7f00:1``, an IPv4-compatible loopback, as global) and because transition and translation
forms (IPv4-compatible, mapped, NAT64, 6to4, Teredo, AMT, ORCHID) must never let an IPv4
destination evade the IPv4 checks: every mapped address is refused outright, whatever it maps.
An ISATAP address (interface identifier ``0:5efe`` or ``200:5efe``) embeds an IPv4 address in
its last 32 bits; it is prohibited whenever that IPv4 address is.

The application check is one layer; the deployment's network policy must deny internal and
metadata routes too (OPS04, DEFERRALS D-SEC01-1).
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable
from typing import Final

type Address = ipaddress.IPv4Address | ipaddress.IPv6Address
type Network = ipaddress.IPv4Network | ipaddress.IPv6Network

DENIED_IPV4: Final[tuple[ipaddress.IPv4Network, ...]] = tuple(
    ipaddress.IPv4Network(text)
    for text in (
        "0.0.0.0/8",  # this network
        "10.0.0.0/8",  # RFC 1918
        "100.64.0.0/10",  # carrier-grade NAT
        "127.0.0.0/8",  # loopback
        "169.254.0.0/16",  # link-local, cloud metadata 169.254.169.254
        "172.16.0.0/12",  # RFC 1918
        "192.0.0.0/24",  # IETF protocol assignments
        "192.0.2.0/24",  # documentation TEST-NET-1
        "192.168.0.0/16",  # RFC 1918
        "198.18.0.0/15",  # benchmarking
        "198.51.100.0/24",  # documentation TEST-NET-2
        "203.0.113.0/24",  # documentation TEST-NET-3
        "192.88.99.0/24",  # 6to4 relay anycast
        "192.52.193.0/24",  # AMT
        "224.0.0.0/4",  # multicast
        "240.0.0.0/4",  # reserved, limited broadcast
    )
)

DENIED_IPV6: Final[tuple[ipaddress.IPv6Network, ...]] = tuple(
    ipaddress.IPv6Network(text)
    for text in (
        "::/96",  # IPv4-compatible (includes :: and ::1)
        "::ffff:0:0/96",  # IPv4-mapped: refused outright
        "64:ff9b::/96",  # NAT64 well-known prefix
        "64:ff9b:1::/48",  # NAT64 local-use
        "100::/64",  # discard-only
        "2001::/32",  # Teredo
        "2001:3::/32",  # AMT
        "2001:20::/28",  # ORCHIDv2
        "2001:30::/28",  # ORCHIDv2 (drone remote ID)
        "2001:db8::/32",  # documentation
        "2002::/16",  # 6to4
        "fc00::/7",  # unique local
        "fe80::/10",  # link-local
        "fec0::/10",  # site-local (deprecated)
        "ff00::/8",  # multicast
        "3fff::/20",  # documentation
    )
)

# Host names that are never a source host, whatever a resolver says about them.
DENIED_HOSTNAMES: Final = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata",
        "metadata.google.internal",
        "metadata.goog",
        "instance-data",
        "instance-data.ec2.internal",
    }
)
DENIED_HOST_SUFFIXES: Final = (".localhost", ".local", ".internal", ".home.arpa", ".arpa")


def parse_address(text: str) -> Address:
    """The address one resolver answer states, or ``ValueError``.

    A zone index (``fe80::1%en0``) or any text ``ipaddress`` does not read as exactly one
    address is refused.
    """
    if type(text) is not str or "%" in text or "/" in text or text.strip() != text:
        raise ValueError(f"not one address: {text!r}")
    return ipaddress.ip_address(text)


def prohibition(address: Address, extra: Iterable[Network] = ()) -> str | None:
    """Why ``address`` is prohibited (the rule or range that matched), or ``None`` if allowed."""
    if isinstance(address, ipaddress.IPv6Address):
        for network6 in DENIED_IPV6:
            if address in network6:
                return f"denied_range {network6}"
        if address.is_site_local:
            return "site_local"
        embedded = isatap_ipv4(address)
        if embedded is not None:
            inner = prohibition(embedded)
            if inner is not None:
                return f"isatap {embedded} ({inner})"
    else:
        for network4 in DENIED_IPV4:
            if address in network4:
                return f"denied_range {network4}"
    for flag in (
        "is_private",
        "is_loopback",
        "is_link_local",
        "is_multicast",
        "is_reserved",
        "is_unspecified",
    ):
        if getattr(address, flag):
            return flag.removeprefix("is_")
    if not address.is_global:
        return "not_global"
    for network in extra:
        if address.version == network.version and address in network:
            return f"plan_denied {network}"
    return None


def isatap_ipv4(address: ipaddress.IPv6Address) -> ipaddress.IPv4Address | None:
    """The IPv4 address an ISATAP interface identifier (``[02]00:5efe:a.b.c.d``) embeds."""
    marker = (int(address) >> 32) & 0xFDFFFFFF
    if marker != 0x00005EFE:
        return None
    return ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)


def host_denied(host: str) -> bool:
    """Whether ``host`` is a local, metadata or infrastructure name no plan may target."""
    return host in DENIED_HOSTNAMES or host.endswith(DENIED_HOST_SUFFIXES)


__all__ = [
    "DENIED_HOSTNAMES",
    "DENIED_HOST_SUFFIXES",
    "DENIED_IPV4",
    "DENIED_IPV6",
    "Address",
    "Network",
    "host_denied",
    "isatap_ipv4",
    "parse_address",
    "prohibition",
]
