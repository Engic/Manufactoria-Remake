@echo off
rem Launch the resident optimizer agent (hidden window, output goes to opt\agent.log)
rem Keep this file ASCII-only: cmd.exe reads it with the OEM code page,
rem UTF-8 Chinese comments break parsing on some machines.
cd /d "%~dp0.."
set SDL_VIDEODRIVER=dummy
set SDL_AUDIODRIVER=dummy
start "" /b ".venv\Scripts\pythonw.exe" -m opt.agent --loop --levels 6 --budget 250
echo Started: pythonw -m opt.agent --loop  (log: opt\agent.log)
