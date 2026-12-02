# Owner-confirmed Python desktop baseline

Date: 2026-12-02. The owner reports 11 successful uses that day following rollback. This is operational evidence, not an independent regression test.

Runtime: Python 3.14.3. Exact installed package versions are recorded in requirements.txt. Entry point: polished_gui.py, executed with the installation's .venv/Scripts/python.exe from the app directory. Existing local launchers, data, templates, and virtual environment are untouched.

The 15 active Python module blob hashes match the owner-reported working installation:

```
controlled_handoff.py 31756496cce12f39ce6ea770b3dc0ecb14a54682
default_fai_template.py 3ff6158b6fe68f636d3fe45719682492810683d0
dimension_tolerance.py 77e6dbb60c66845b3fda94fcfe44ecce0b74616d
extractor_active.py e744641e41c87f2efd81514a23d8bf261d4eeed9
extractor_engine.py 65423c0f6163c17475317b3759fd4273d6d4c14c
extractor_fraction_weld_patch.py 67fcfc2731d9762f4dcd5f975bef7e2463761fc7
extractor_precision_patch.py d7984c77f2ce33d642658bfd31437d81d1b1e6c6
ez_fair.py f0edb9521e83468a12a0e05bae3155752894f789
ez_fair_enhancements.py 588444672b63b3dd470312696a112999de4fc673
ez_fai_builder.py 861ee6f749d8e167be1a97962fc1984679956e16
fai_template_writer.py 579ae995643113fe6c033f768a8ea6d2319ea079
hybrid_extraction.py 117fa0180f35a6eb4641f5ee6dda156372860596
local_test_runner.py 3f616b1bb6a6735755466385da52718b9d7a6527
ocr_support.py c7c8b023aeae2becf46109709b2321353a199e8f
polished_gui.py 46b85228e971ac54abeac5fa5983e4e84ff44df6
```

Known rollback differences: atomic locked-workbook fallback, drawing-local tolerance state restoration, four-plus-place tolerance handling, nonnumeric diagnostic handling and textual GUI nominal editing are not present in the restored versions. Tests for these behaviors remain in the repository, not silently removed or marked passed. Future changes require isolated validation and owner approval before replacing this baseline.
