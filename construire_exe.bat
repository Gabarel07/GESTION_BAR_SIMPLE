@echo off
REM Fabrique GestionBar.exe (a lancer sous Windows, avec Python installe)
cd /d "%~dp0"
echo Installation de PyInstaller...
python -m pip install --upgrade pip pyinstaller
echo Creation de GestionBar.exe...
python -m PyInstaller --noconsole --onefile --name GestionBar main.py
echo.
echo Termine : dist\GestionBar.exe
pause
