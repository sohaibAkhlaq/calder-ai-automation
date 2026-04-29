@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================================
echo   Calder AI Automation System - Emergency Fix
echo ============================================================
echo This will remove the local virtual environment, logs, and SQLite databases.
echo.

if exist ".venv" (
  echo Removing .venv ...
  rmdir /s /q ".venv"
)

if exist "venv" (
  echo Removing old venv ...
  rmdir /s /q "venv"
)

if exist "logs" (
  echo Removing logs ...
  rmdir /s /q "logs"
)

if exist "data\calder_tickets.db" del /q "data\calder_tickets.db"
if exist "data\test_calder_tickets.db" del /q "data\test_calder_tickets.db"
if exist "data\verify_calder_tickets.db" del /q "data\verify_calder_tickets.db"

echo Rebuilding everything ...
call setup_and_run.bat
