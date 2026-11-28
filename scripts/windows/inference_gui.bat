@echo off
setlocal
set "PROJECT_ROOT=%~dp0..\.."
if not defined CUK_ROBOTICS_PYTHON set "CUK_ROBOTICS_PYTHON=C:\miniforge3\envs\cuk-robotics\python.exe"
if not exist "%CUK_ROBOTICS_PYTHON%" (
    echo Set CUK_ROBOTICS_PYTHON to the Python executable in your robotics environment.
    exit /b 1
)
cd /d "%PROJECT_ROOT%"
"%CUK_ROBOTICS_PYTHON%" scripts/inference_gui.py
exit /b %ERRORLEVEL%
