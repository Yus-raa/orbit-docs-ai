# Run these commands from the project root in PowerShell.
python -m pip install -r requirements.txt
python -m pytest -q
python -m mlops.evaluate
python -m mlops.monitor
python -m mlops.release
