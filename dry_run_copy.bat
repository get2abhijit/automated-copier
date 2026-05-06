@echo off
setlocal

cd /d "%~dp0"
python cli.py --config config.json --dry-run

endlocal
