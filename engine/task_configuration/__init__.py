"""Versioned configuration of semantic tasks: task policies, model programs, prompts and the
observed identity of the models they call (C202 §7; 07 §6; E201 SEM-C06).

* ``registry``: ``TaskConfigurations`` (immutable C202 ``TaskPolicyVersion`` and
  ``ModelProgramVersion`` versions and E201 ``PromptVersion`` versions of a tenant; every
  revision a challenger version; ``record_receipt``, the executor's seam for C202
  ``ModelCallReceipt`` observations, which the server judges against the declared identity);
* ``budget``: ``kernel_ceiling`` (a ``BudgetProfile`` in ``engine.execution``'s dimensions,
  never a second ledger);
* ``processor``: ``DeskProcessorAuthority`` (a program's processor permission judged again
  through ``engine.use_policy``) and ``processor_authority_ref``;
* ``documents``: closed decoding and server identity; ``records``: the refusal and the seams.

Recording only, in process (D-SEM03A-1): no model is ever called, nothing is activated,
adopted, dispatched or evaluated, and no network, source or paid service is contacted (ADR-182).
"""

from .budget import KernelCeiling, kernel_ceiling
from .documents import (
    decode_budget,
    decode_policy,
    decode_program,
    decode_prompt,
    decode_receipt,
    prompt_digest,
    seal,
)
from .processor import (
    PROCESSOR_ACT,
    PROCESSOR_SCOPE_VERSION,
    DeskProcessorAuthority,
    processor_authority_ref,
)
from .records import (
    BudgetProfiles,
    CitedReferences,
    ConfigurationRefusal,
    Event,
    ProcessorAuthority,
    RetrievalPackages,
)
from .registry import (
    KINDS,
    Receipt,
    RecordedVersion,
    RecordState,
    TaskConfigurations,
    observe,
    prompt_e201_ref,
)
from .vocabulary import (
    BUDGET_KIND,
    C202_SCHEMA,
    E201_SCHEMA,
    E201_VERSION,
    INSPECTION_KIND,
    MODEL_METHODS,
    POLICY_KIND,
    POLICY_SCHEMA_URI,
    PROGRAM_KIND,
    PROGRAM_SCHEMA_URI,
    PROMPT_KIND,
    PROMPT_SCHEMA_URI,
    RECEIPT_KIND,
    RECEIPT_SCHEMA_URI,
    TOOLS,
)

__all__ = [
    "BUDGET_KIND",
    "C202_SCHEMA",
    "E201_SCHEMA",
    "E201_VERSION",
    "INSPECTION_KIND",
    "KINDS",
    "MODEL_METHODS",
    "POLICY_KIND",
    "POLICY_SCHEMA_URI",
    "PROCESSOR_ACT",
    "PROCESSOR_SCOPE_VERSION",
    "PROGRAM_KIND",
    "PROGRAM_SCHEMA_URI",
    "PROMPT_KIND",
    "PROMPT_SCHEMA_URI",
    "RECEIPT_KIND",
    "RECEIPT_SCHEMA_URI",
    "TOOLS",
    "BudgetProfiles",
    "CitedReferences",
    "ConfigurationRefusal",
    "DeskProcessorAuthority",
    "Event",
    "KernelCeiling",
    "ProcessorAuthority",
    "Receipt",
    "RecordState",
    "RecordedVersion",
    "RetrievalPackages",
    "TaskConfigurations",
    "decode_budget",
    "decode_policy",
    "decode_program",
    "decode_prompt",
    "decode_receipt",
    "kernel_ceiling",
    "observe",
    "processor_authority_ref",
    "prompt_digest",
    "prompt_e201_ref",
    "seal",
]
