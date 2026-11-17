"""ADMIN01A-1: the authenticated Django shell, FUND03 identity binding and the closed
E201 capability/operation registry (ticket 115a — the server-side half of ADMIN01A).

Public surface: the pinned normative-packet loader (``packet``), the typed E201
contracts (``contracts``, ``problems``), the fixed-denominator registry
(``capabilities``), the mounted route table (``routes``), the identity/session binding
and fixture ``MailSink`` (``identity_mount``), the mounted views (``views``) and the
single-process project assembly (``project``). React/Node assets are 115b's; engine
operation handlers belong to their owning tickets and are never fabricated here.
"""

from .capabilities import (
    CapabilityEntry,
    CapabilityRegistry,
    OperationBinding,
    OperationDeclaration,
    OperationProvider,
    RegistryError,
    RouteAlias,
    load_registry,
)
from .contracts import (
    ActionAvailability,
    ContractError,
    Operation,
    Progress,
    Ref,
    UnversionedRef,
    VersionedRef,
    ref_from_json,
)
from .identity_mount import MailSink
from .packet import NormativePacket, PacketError, load_normative_packet
from .problems import FieldError, Problem, ProblemError, problem, problem_violations
from .project import ProjectError, build_settings, build_urlpatterns, check_settings
from .routes import build_route_table

__all__ = [
    "ActionAvailability",
    "CapabilityEntry",
    "CapabilityRegistry",
    "ContractError",
    "FieldError",
    "MailSink",
    "NormativePacket",
    "Operation",
    "OperationBinding",
    "OperationDeclaration",
    "OperationProvider",
    "PacketError",
    "Problem",
    "ProblemError",
    "Progress",
    "ProjectError",
    "Ref",
    "RegistryError",
    "RouteAlias",
    "UnversionedRef",
    "VersionedRef",
    "build_route_table",
    "build_settings",
    "build_urlpatterns",
    "check_settings",
    "load_normative_packet",
    "load_registry",
    "problem",
    "problem_violations",
    "ref_from_json",
]
