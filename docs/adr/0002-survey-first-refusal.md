# ADR 0002: SURVEY_FIRST refusal on thin/stale reporting

Presence-only data cannot prove absence. Cells with <3 observations
in 42 days or newest >21 days old are refused (SURVEY_FIRST) rather
than scored — 3,612 of 4,812 cell-snapshots in validation. The
refusal is itself a tasking output (send a survey team), and it
keeps the model's measured skill honest about where it applies.
