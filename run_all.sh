#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH=src
pip install -r requirements.txt pytest
python -m rdie.pipeline
python -m pytest -q
(cd dashboard && npm ci && npm test && npm run build)
