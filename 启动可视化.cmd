@echo off
chcp 65001 >nul
setlocal
set "project=%~dp0"
if exist "%~dp0代码\app.py" set "project=%~dp0代码"
set "pythonw=%project%\.venv\Scripts\pythonw.exe"
if not exist "%pythonw%" set "pythonw=D:\人工智能算法\FashionResearch\.venv\Scripts\pythonw.exe"
if not exist "%pythonw%" (
  echo Python environment not found. Please follow README to install dependencies.
  pause
  exit /b 1
)
start "" /D "%project%" "%pythonw%" "%project%\scripts\serve_visualization.py" --open
endlocal
