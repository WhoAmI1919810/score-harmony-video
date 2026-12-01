# -*- coding: utf-8 -*-
"""打包"本地渲染包"：输出/<short_name>_本地渲染包.zip
包里是渲染需要的全部东西：脚本、project.json、文字稿、数据（小节位置、小节时间）、显示用的谱页、剪辑后的录音、字体。
用户在自己电脑上解压后双击 渲染.bat（Windows）或运行 bash 渲染.sh。服务器弱时成片交给用户本地渲染。
用法：python3 make_render_pack.py"""
import os, sys, zipfile, glob, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (NICE_CMD, FF_THREADS, PROJ, MID, DATA, OUT, CFG, SHORT_NAME, OUTPUT_NAME, TITLE_CARD, SCORE, SCORE_PAGES, SCORE_BARS_CSV,
                    SCORE_FIRST, AUDIO_WAV, AUDIO_FLAC, FONT_DIR, FREEFONT_DIR)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ROOT = f"{SHORT_NAME}_本地渲染包"
SCRIPTS = ["common.py", "textdoc.py", "s5_render.py", "reduction.py", "import_times_only.py"]
VIDEO = f"{OUTPUT_NAME}_1080p.mp4"
SCORE_REL_WIN = os.path.relpath(SCORE_PAGES, PROJ).replace("/", "\\")
FIRST_PAGE_WIN = f"{SCORE_REL_WIN}\\p{SCORE_FIRST:03d}.png"

BAT_6PROC = rf"""@echo off
setlocal
"%SystemRoot%\System32\chcp.com" 65001 >nul
cd /d "%~dp0"

echo {TITLE_CARD} · 和声分析视频 · 本地渲染
echo.

set "PY=%~dp0运行环境\python\python.exe"
set "FFMPEG=%~dp0运行环境\ffmpeg.exe"
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS%" set "PS=C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"

if not exist "%PY%" (
  echo 找不到内置 Python：%PY%
  echo 请确认“运行环境”文件夹与本文件位于同一层。
  pause
  exit /b 1
)

if not exist "%FFMPEG%" (
  echo 找不到内置 FFmpeg：%FFMPEG%
  echo 请确认“运行环境”文件夹与本文件位于同一层。
  pause
  exit /b 1
)

if not exist "%PS%" (
  echo 找不到 Windows PowerShell：%PS%
  pause
  exit /b 1
)

if not exist "中间文件\audio\track.flac" if not exist "中间文件\audio\track.wav" (
  echo 找不到音频文件：中间文件\audio\track.flac
  pause
  exit /b 1
)

if not exist "{FIRST_PAGE_WIN}" (
  echo 找不到总谱页面：{SCORE_REL_WIN}
  pause
  exit /b 1
)

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"
set "FFMPEG=%FFMPEG%"

"%PY%" -c "import numpy, PIL" >nul 2>nul
if errorlevel 1 (
  echo 内置 Python 依赖不完整，请重新解压完整的渲染包。
  pause
  exit /b 1
)

if "%JOBS%"=="" set "JOBS=6"

if exist "小节时间.csv" (
  echo 发现根目录的 小节时间.csv，导入到 数据\小节时间.csv
  "%PY%" 脚本\import_times_only.py 小节时间.csv || (pause & exit /b 1)
  move /y 小节时间.csv 输出\已导入_小节时间.csv >nul
)

set "HELPER=%~dp0脚本\显示进度.ps1"
if not exist "%HELPER%" (
  echo 找不到进度显示脚本：%HELPER%
  pause
  exit /b 1
)

echo 渲染进程：%JOBS%
echo.
if not "%~1"=="" goto direct

"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%HELPER%" -Python "%PY%" -PythonScript "%~dp0脚本\s5_render.py" -WorkingDirectory "%CD%" -Jobs %JOBS% -Scale 1 -Out "%~dp0输出\{VIDEO}" -Log "%~dp0输出\渲染_stdout.log" -ErrLog "%~dp0输出\渲染_stderr.log" -PartsDir "%~dp0中间文件\render_parts" -Title "{TITLE_CARD}"
if errorlevel 1 (pause & exit /b 1)
goto finished

:direct
"%PY%" 脚本\s5_render.py --jobs %JOBS% --scale 1 --out "输出\{VIDEO}" %*
if errorlevel 1 (pause & exit /b 1)

:finished
echo.
echo 完成。视频在 输出 文件夹。
pause
"""

BAT = rf"""@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo {TITLE_CARD} · 和声分析视频 · 本地渲染
echo.
where python >nul 2>nul || (echo 没找到 Python。请先安装 Python 3.10 以上（安装时勾选 Add to PATH）。& pause & exit /b 1)
if not exist ".venv_ok" (
  echo 第一次运行：安装依赖库……
  python -m pip install -r 脚本\requirements.txt || (echo 安装依赖失败 & pause & exit /b 1)
  echo ok> .venv_ok
)
if "%JOBS%"=="" set JOBS=6
if exist "小节时间.csv" (
  echo 发现根目录的 小节时间.csv，导入到 数据\小节时间.csv
  python 脚本\import_times_only.py 小节时间.csv || (pause & exit /b 1)
  move /y 小节时间.csv 输出\已导入_小节时间.csv >nul
)
python 脚本\s5_render.py --jobs %JOBS% --scale 1 --out "输出\{VIDEO}"
echo.
echo 完成。视频在 输出 文件夹。
pause
"""

SH = f"""#!/bin/bash
cd "$(dirname "$0")"
python3 -m pip install -q -r 脚本/requirements.txt
if [ -f 小节时间.csv ]; then python3 脚本/import_times_only.py 小节时间.csv && mv 小节时间.csv 输出/已导入_小节时间.csv; fi
python3 脚本/s5_render.py --jobs ${{JOBS:-6}} --scale 1 --out "输出/{VIDEO}"
"""

REQ = """numpy
Pillow
scipy
verovio
cairosvg
imageio-ffmpeg
"""

README = f"""{TITLE_CARD} · 逐小节和声分析视频 · 本地渲染包

一、推荐方式（内置便携运行环境 + 真六进程渲染）
  1. 将便携「运行环境」文件夹（内含 python\\python.exe 与 ffmpeg.exe）放到本目录根目录（与 真六进程渲染.bat 同层）。
  2. 双击「真六进程渲染.bat」，默认 6 进程并行并通过 PowerShell 实时显示渲染进度。
  3. 需要自定义进程数时，可在命令行先执行 set JOBS=8 再运行 真六进程渲染.bat；传入参数（如 --preview 600）则直通 s5_render.py。

二、备用方式（系统 Python）
  1. 若未携带「运行环境」文件夹，可安装 Python 3.10+（勾选 Add to PATH）后双击「渲染.bat」（首次自动装依赖，含 imageio-ffmpeg）。
  2. 若校对页导出了新的「小节时间.csv」，放于本目录根目录，启动渲染时会自动导入（只导入时间）。
  3. 成片位置：输出\\{VIDEO}（1080p）。

三、只看几帧 / 只出一段
  真六进程渲染.bat --preview 600 1500            （出第 600、1500 秒的单帧图到 输出\\预览）
  真六进程渲染.bat --start 0 --end 120 --out 输出\\试一段.mp4

四、改文字
  文字稿.txt 可以直接改（格式写在文件开头），改完重新渲染即可。
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    zp = os.path.join(OUT, f"{SHORT_NAME}_本地渲染包.zip")
    n = 0
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        def add(src, arc, store=False):
            nonlocal n
            z.write(src, f"{ROOT}/{arc}", compress_type=zipfile.ZIP_STORED if store else zipfile.ZIP_DEFLATED)
            n += 1
        for s in SCRIPTS:
            add(os.path.join(HERE, s), f"脚本/{s}")
        ps1 = os.path.join(REPO, "assets", "显示进度.ps1")
        if os.path.exists(ps1):
            add(ps1, "脚本/显示进度.ps1")
        cfg = dict(CFG); cfg["display_score"] = SCORE
        z.writestr(f"{ROOT}/project.json", json.dumps(cfg, ensure_ascii=False, indent=2))
        z.writestr(f"{ROOT}/脚本/requirements.txt", REQ)
        z.writestr(f"{ROOT}/真六进程渲染.bat", BAT_6PROC.replace("\n", "\r\n").encode("utf-8"))
        z.writestr(f"{ROOT}/渲染.bat", BAT.replace("\n", "\r\n").encode("utf-8"))
        z.writestr(f"{ROOT}/渲染.sh", SH)
        z.writestr(f"{ROOT}/使用说明.txt", README)
        z.writestr(f"{ROOT}/输出/.keep", "")
        add(os.path.join(PROJ, "文字稿.txt"), "文字稿.txt")
        for fn in dict.fromkeys(("小节位置.csv", "小节时间.csv", "两部分.txt", "对齐锚点.csv", os.path.relpath(SCORE_BARS_CSV, DATA))):
            if os.path.exists(os.path.join(DATA, fn)):
                add(os.path.join(DATA, fn), f"数据/{fn}")
        rel = os.path.relpath(SCORE_PAGES, PROJ)
        for f in sorted(glob.glob(os.path.join(SCORE_PAGES, "p*.png"))):
            add(f, f"{rel}/{os.path.basename(f)}", store=True)
        if not os.path.exists(AUDIO_FLAC):
            subprocess.run(NICE_CMD + ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-threads", FF_THREADS,
                            "-i", AUDIO_WAV, "-c:a", "flac", AUDIO_FLAC], check=True)
        add(AUDIO_FLAC, "中间文件/audio/track.flac", store=True)
        for fn in ("beats.csv",):
            f = os.path.join(MID, "align", fn)
            if os.path.exists(f):
                add(f, f"中间文件/align/{fn}")
        for sub, d in (("source_han", FONT_DIR), ("freefont", FREEFONT_DIR)):
            for f in sorted(glob.glob(os.path.join(d, "*"))):
                if os.path.isfile(f):
                    add(f, f"字体/{sub}/{os.path.basename(f)}", store=f.endswith(".otf"))
        for f in sorted(glob.glob(os.path.join(PROJ, "缩谱", "*"))):
            add(f, f"缩谱/{os.path.basename(f)}")
    print("写出", zp, f"{os.path.getsize(zp) / 1e6:.0f} MB，{n} 个文件")


if __name__ == "__main__":
    main()
