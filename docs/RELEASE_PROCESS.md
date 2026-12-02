# EZ-FAIR Python baseline and release procedure

The working Python desktop configuration is the canonical baseline as of 2026-12-02. Standalone Windows installer, updater and alternate beta packaging are retired. Existing installations must not be overwritten automatically.

- Use Python 3.14.3 and the exact `requirements.txt` versions for baseline reproduction.
- Launch `polished_gui.py` directly with the virtual-environment Python executable.
- Validate proposed changes in a separate checkout against cleared drawings and templates before updating the stable baseline.
- Retain existing regression tests, including tests for rolled-back experimental features. Do not interpret known failing tests as a production-ready release.
- Never publish private drawings, templates, or generated inspection reports. Obtain owner approval and a distribution license before distribution.
- Do not move existing tags or automatically deploy changes to an operator's machine.
