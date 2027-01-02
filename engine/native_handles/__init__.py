"""Native handle registration and explicit legacy attachment (D201 SourceRecordHandleV2).

The ``native_handle_registration`` subtype of the single canonical transaction: native identity
records are registered at actual positive commits through the sole occurrence registry, before
any semantic execution, with no semantic activation. Modules by responsibility:

* ``documents``: the closed ``NativeHandlePlan`` decoder, the final ``SourceRecordHandleV2``
  body (judged by the one validator), the ``NativeHandleAttachment`` logical artifact and the
  C202 ``NativeSubjectBinding`` of an observation subject;
* ``registry``: reads of the sole occurrence registry, accepted V2 batch members and registered
  source-record types;
* ``validator``: ``NativeRegistrationValidator``, installed in the kernel's one subtype-validator
  registry for exactly ``NativeHandlePlan`` / ``native_handle_registration``;
* ``registration``: ``register_native_handles`` (the kernel's ``commit_change``) and
  ``accept_registration`` (its ``accept_change``), each with the handle rows as the kernel's
  post-assignment phase at the actual commits;
* ``reads``: the tenant's handle views.

Library only and Django-free: it takes the caller's connection, consumes the kernel, the one codec
and the one schema validator, and grants nothing. Nothing is connected in the shipped runtime.
See ADR-166 and ADR-168.
"""

from .documents import (
    ATTACHMENT_KIND,
    HANDLE_KIND,
    HANDLE_RECORD_TYPE,
    LEGACY_RECORD_TYPE,
    PLAN_KIND,
    SEED_MEMBERS,
    BatchRef,
    Plan,
    Seed,
    decode_plan,
    handle_body,
    handle_digest,
    subject_binding,
)
from .reads import (
    Attachment,
    HandleView,
    read_attachments,
    read_handle,
    read_subject_binding,
)
from .registration import Registration, accept_registration, register_native_handles
from .validator import (
    CATEGORY,
    OPERATION,
    REQUIRED_ACTS,
    NativeRegistrationValidator,
    install_validator,
    use_binding,
)

__all__ = [
    "ATTACHMENT_KIND",
    "CATEGORY",
    "HANDLE_KIND",
    "HANDLE_RECORD_TYPE",
    "LEGACY_RECORD_TYPE",
    "OPERATION",
    "PLAN_KIND",
    "REQUIRED_ACTS",
    "SEED_MEMBERS",
    "Attachment",
    "BatchRef",
    "HandleView",
    "NativeRegistrationValidator",
    "Plan",
    "Registration",
    "Seed",
    "accept_registration",
    "decode_plan",
    "handle_body",
    "handle_digest",
    "install_validator",
    "read_attachments",
    "read_handle",
    "read_subject_binding",
    "register_native_handles",
    "subject_binding",
    "use_binding",
]
