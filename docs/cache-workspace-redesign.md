# Cache workspace redesign

## Follow-up: stable tables and restored filters

The September 16 user screenshots show narrow headers split into individual letters and unstable long-tag rows. The follow-up plan is to lock table column widths and single-line previews, suppress unchanged status writes while still repairing stale values, arrange connection settings beside the conversion task, and restore collection filters. Keep the removed cross-extension handoff panel removed. Verify long rows and sorted row selection, stable geometry across timer ticks, restored filter bindings, and mobile layout using temporary data.

### Collection restoration completion

Compared against the original HEAD UI, all collection filters remain restored: minimum Score, required-all tags, required-any tags, excluded tags, start page, append mode, and duplicate filtering. The manual cache retrieval and positioning panel was removed at the user's request; automatic cache status detection and generation cache settings remain in the collection tab. The earlier decision to remove the Prompt Studio handoff panel still applies. Tests cover collection filter forwarding and real Gradio event bindings in both views.

## Scope and cleanup plan

Baseline: 66 tests and 27 subtests pass before editing. Existing uncommitted README, preset, and Forge layout fixes must be preserved.

1. Keep Ranbooru naming consistent; remove generation-page suffixes from visible labels while preserving unique component IDs.
2. Remove collection filter fields and the redundant browse/handoff tab. Keep backend compatibility helpers for external callers.
3. Place generation cache/loop/converted-prompt preferences under collection.
4. Add automatically refreshed cache state, independent of long-running conversion queues.
5. Make model discovery and proxy configuration use the same transport as conversion; persist the model and connection settings.
6. Separate cache search, import/export, and folded maintenance tools. Use compact actions and downloadable exports.
7. Validate real Gradio construction and callbacks, focused transport/persistence/cache regressions, the full suite, lint/compile checks, and browser rendering where available.

## Design

Use the Forge design system documented in the host DESIGN.md. Compact native Gradio rows, one primary action per workflow, separate maintenance accordions, restrained status text, and no custom palette or new frontend dependencies.

## Review boundary

Implementation is followed by an independent review of the changed UI and integration contracts. Existing cache data and saved credentials are not migrated or cleared.

## Verification results

- Python suite: 88 tests and 40 subtests passed. The one Gradio-only test skipped in the system Python passed separately under Forge's Gradio 4.40 environment (9 workspace tests passed).
- Ruff, compilation, and whitespace checks passed.
- Actual Gradio construction covers both generation views: 50 script arguments per view and no duplicate DOM IDs.
- Browser checks with temporary cache and local model fixture: automatic external-write/cursor refresh, clickable search selection, downloadable export, model detection, saving, and model/address/status restoration after page reload.
- Four tabs checked at 1360px and 390px with no page-level horizontal overflow. Action buttons are compact; upload area is 122px instead of stretching adjacent actions.
- Independent review found and fixed a delayed-response status race and stale model choices after clearing settings. Saved connection fields bypass Forge's older ui-config defaults.
- Prompt Studio's existing standalone cache reader passed read-only fixture checks; no sibling plugin changes were required.

Browser validation used an isolated Gradio server and local model fixture, not the running Forge process or the user's external model service. Existing Gradio startup/deprecation warnings remain; no browser console errors occurred. No real cache records or credentials were modified by validation.
