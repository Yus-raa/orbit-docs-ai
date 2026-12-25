#!/usr/bin/env bash
set -e
python -m pip install -r requirements.txt
python -m pytest -q
python -m mlops.evaluate
python -m mlops.monitor
python -m mlops.release
