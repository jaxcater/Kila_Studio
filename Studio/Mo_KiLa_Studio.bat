@echo off
title KI LA Studio - Phong dung phim tai lieu 2D tu dong
cd /d "%~dp0"
echo ============================================================
echo   KI LA Studio - Dang khoi dong may chu va giao dien...
echo   (Giu cua so nay mo trong khi treo may san xuat video)
echo ============================================================
echo.
chcp 65001 >nul
py -m app.server --port 8765
pause
