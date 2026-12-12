@echo off
rem Full sweep: four models, eight settings, three seeds.
rem Safe to stop with Ctrl+C and start again: finished narratives are skipped.
cd /d "%~dp0"
if not exist results\logs mkdir results\logs

rem Use the project environment when it can load numpy, otherwise the system Python.
set PY=.venv\Scripts\python
%PY% -c "import numpy" >nul 2>&1 || set PY=python

for %%M in (qwen2.5:3b gemma3:4b qwen2.5:7b llama3.1:8b) do (
  echo Running %%M ...
  %PY% -u scripts/run_llm.py --model %%M >> results\logs\sweep.log 2>&1
)
%PY% scripts/summarise.py --tag main
echo Done. Tables and figures are in results\tables and results\figures.
