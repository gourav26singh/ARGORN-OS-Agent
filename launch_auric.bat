@echo off
title AURIC - Autonomous Utility, Reasoning & Intelligence Core
color 0B

echo.
echo  ====================================================================
echo  ^|   █████╗ ██╗   ██╗██████╗ ██╗ ██████╗                          ^|
echo  ^|  ██╔══██╗██║   ██║██╔══██╗██║██╔════╝                          ^|
echo  ^|  ███████║██║   ██║██████╔╝██║██║                               ^|
echo  ^|  ██╔══██║██║   ██║██╔══██╗██║██║                               ^|
echo  ^|  ██║  ██║╚██████╔╝██║  ██║██║╚██████╗                          ^|
echo  ^|  ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝ ╚═════╝                         ^|
echo  ^|                                                                  ^|
echo  ^|  Autonomous Utility, Reasoning ^& Intelligence Core              ^|
echo  ^|  Personal OS AI Agent v0.1.0                                    ^|
echo  ====================================================================
echo.

cd /d D:\AURIC

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found at D:\AURIC\venv
    echo         Run setup first: python -m venv venv
    pause
    exit /b 1
)

if not exist ".env" (
    echo [WARN] No .env file found. Copying from .env.example ...
    copy .env.example .env
    echo [WARN] Please edit .env and add your API keys before full AI features work.
    echo.
)

echo [INFO] Starting AURIC...
venv\Scripts\python main.py

if errorlevel 1 (
    echo.
    echo [ERROR] AURIC exited with an error. Check logs above.
    pause
)

