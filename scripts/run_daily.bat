@echo off
REM Daily refresh for Windows Task Scheduler. Schedule after the NSE close (e.g. 18:30 IST, Mon-Fri).
REM   schtasks /Create /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 18:30 /TN "EquityAI Daily" /TR "\"%~f0\""
cd /d "%~dp0.."
if not exist logs mkdir logs
call venv\Scripts\python.exe scripts\run_pipeline.py daily >> logs\pipeline.log 2>&1
exit /b %ERRORLEVEL%
