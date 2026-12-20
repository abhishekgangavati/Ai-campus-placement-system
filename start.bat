@echo off
setlocal
echo == Starting AI-Based Campus Placement Management System ==
if not exist ".venv" (
    python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install --quiet -r backend\requirements.txt
echo == Opening http://127.0.0.1:5000 ==
python backend\run.py
