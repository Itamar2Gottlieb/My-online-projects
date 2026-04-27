@echo off
cd /d "%~dp0"
echo.
echo  מכונת תמלול וסיכום
echo  ================================
echo  מתקין רכיבים נדרשים...
pip install flask -q
echo  פותח את האפליקציה בדפדפן...
echo  לעצירה: לחץ Ctrl+C
echo  ================================
echo.
python web_app.py
pause
