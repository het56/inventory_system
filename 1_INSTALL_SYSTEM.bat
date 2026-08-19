@echo off
title GEF Inventory - System Setup
color 0B
echo ===================================================
echo   INITIALIZING GEF INVENTORY SYSTEM
echo   Please wait while dependencies are installed...
echo ===================================================
echo.
pip install fastapi uvicorn pandas openpyxl python-multipart
echo.
echo ===================================================
echo   INSTALLATION COMPLETE! 
echo   You can now run "2_START_DASHBOARD.bat"
echo ===================================================
pause