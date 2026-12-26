@echo off
rem Sets up Python packages in .venv the first time, then builds and opens the reader.
chcp 65001 > nul
cd /d "%~dp0"

if exist .venv\Scripts\python.exe goto packages
py -3.13 -m venv .venv
if errorlevel 1 (
  echo Python 3.13 was not found. Install it from https://www.python.org/downloads/ and open this file again.
  goto end
)

:packages
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo The packages could not be installed. Check your internet connection and open this file again.
  goto end
)
.venv\Scripts\python.exe build.py %*

:end
pause
