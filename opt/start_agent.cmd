@echo off
rem 拉起常驻寻优 agent（隐藏窗口版，输出进 opt\agent.log）
cd /d "%~dp0.."
set SDL_VIDEODRIVER=dummy
set SDL_AUDIODRIVER=dummy
start "" /b ".venv\Scripts\pythonw.exe" -m opt.agent --loop --levels 6 --budget 250
echo 已拉起：pythonw -m opt.agent --loop（日志 opt\agent.log）
