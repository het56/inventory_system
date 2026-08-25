@echo off
echo Starting GEF Inventory Server...

:: 1. Start the Python server in a new window
:: (If your current bat file uses a different command like "python main.py", replace the text inside the quotes)
start cmd /k "uvicorn main:app --host 127.0.0.1 --port 8000"

:: 2. Wait for 3 seconds to give the server time to boot up
timeout /t 3 /nobreak >nul

:: 3. Force Google Chrome to open the localhost URL
echo Opening in Google Chrome...
start chrome http://127.0.0.1:8000

exit