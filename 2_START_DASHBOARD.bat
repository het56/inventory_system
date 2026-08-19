@echo off
title GEF Inventory Server (DO NOT CLOSE)
color 0A
echo ===================================================
echo    GEF INVENTORY SYSTEM IS RUNNING
echo    -------------------------------------------
echo    ⚠️ DO NOT CLOSE THIS BLACK WINDOW ⚠️
echo    Minimize this window and use your web browser.
echo ===================================================
cd src
start http://127.0.0.1:8000
uvicorn main:app --port 8000