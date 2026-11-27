"""Bounded output from the short DATA00F0 refusal probes."""

import subprocess

import pytest


def output_after_ready(process: subprocess.Popen[str], subject: str) -> str:
    assert process.stdout is not None
    assert process.stdout.readline().strip() == "ready"  # imports and the validator build
    # Only a few short result lines follow. Keep the same reader: readline can already have
    # buffered those lines, while timed communicate reads directly from the descriptor.
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        pytest.fail(f"{subject} was not refused within 5 s")
    assert process.returncode == 0
    return process.stdout.read()
