# Contributing

Issues and pull requests are welcome, especially: national-centre
data adapters (eLocust3/RAMSES exports), regional calibration packs,
crop-exposure weight layers, and translations of the control sheet.

Rules that keep the project honest:
- Any model, threshold or algorithm-constant change must re-run
  `scripts/train.py` and update `docs/evaluation.json` and the README
  numbers in the same PR.
- No claim may exceed what the grouped/temporal evaluation shows;
  presence-only limits are printed, not hidden. Never claim a cell
  or region is locust-free.
- Tests must pass offline: `python -m unittest discover -s tests`.
