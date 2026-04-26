"""Operational scripts (DB backup, data migration, etc.).

These are not part of the runtime package — they're tools you run
out-of-band (cron, CI, a human shell).  Keep them dependency-light
and side-effect-free on import.
"""
