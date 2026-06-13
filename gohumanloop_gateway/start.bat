@echo off
echo Starting GoHumanLoop Gateway...
cd /d "%~dp0"
pip install -r requirements.txt
python app.py
pause