# ADR-059 — Wrap the full request identifier in account error summaries

- **Status:** Proposed, pending independent affected recheck
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-UX-0500, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0020
- **Spec:** H6 §4, E201 §7, H2 W04, 115a deliverables 2 and 5, and the dated R17 correction in 115d.

## Context

A failed sign-in gives the user a focused error summary with a link back to the form and a generated request identifier. At a 320 CSS-pixel viewport with ordinary 16-pixel text, the identifier extended past the summary and widened the document. H6 requires the complete identifier to fit through wrapping.

## Decision

The shared account error summary inherits its usual text size and sets `overflow-wrap: anywhere`. The browser can break a long string across lines while retaining every character for reading and copying. All six account routes use this summary, including both recovery form intents and the lost-session link.

## Consequences

The mounted holder journey now submits an incorrect password on the originating tab, follows the focused summary back to the form, retries with the holder's password and returns to the original module. It checks the form, retry and success documents at 320 pixels with ordinary text and at 800 pixels with doubled text. The retry check compares the displayed label with the complete identifier in that POST response and measures the text rectangles against the alert. All earlier assertions retain their expressions and expected values. The measurements contribute automated fixture evidence to D-ADMIN01A1-2. Human and assistive-technology observation remains at H105.

## Alternatives considered

Clipping or shortening the identifier would hide information a user needs to report the request. Smaller text would undermine enlargement. A shared CSS declaration covers all callers without changes to request generation, form destinations or focus.

## Revisit trigger

Recheck the failed response when account error markup, identifier rendering, text sizing or the supported browser changes.
