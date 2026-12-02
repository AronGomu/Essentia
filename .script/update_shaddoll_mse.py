"""Deprecated Shaddoll docs-to-MSE generator.

The checked-in MSE project is the source of truth. Regenerating it from Markdown would
silently discard validated MSE edits, artwork imports, frame choices, and numbering.
Use the fix-mse-cards and normalize-card-formatting project skills instead.
"""

raise SystemExit(
    "Deprecated: the active-development MSE project is the source of truth; "
    "use fix-mse-cards or normalize-card-formatting."
)
