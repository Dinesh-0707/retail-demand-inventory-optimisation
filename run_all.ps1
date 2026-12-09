# Reproduce everything on Windows PowerShell:  .\run_all.ps1
$env:PYTHONPATH = "src"
pip install -r requirements.txt pytest
python -m rdie.pipeline            # generate -> sql -> backtest -> simulate -> forward -> export -> report
python -m pytest -q
Push-Location dashboard; npm ci; npm test; npm run build; Pop-Location
