@echo off
REM Builds dist\BDSPRandomizer.exe (single file, no console window)
python -m pip install --upgrade pip || goto :err
python -m pip install -r requirements.txt pyinstaller || goto :err
python -m PyInstaller --noconfirm --clean --onefile --windowed --name BDSPRandomizer ^
  --collect-all UnityPy --collect-all archspec --collect-data tkinterdnd2 ^
  --add-data "presets;presets" BDSPRandomizer.py || goto :err
echo.
echo Built dist\BDSPRandomizer.exe
goto :eof
:err
echo Build failed.
exit /b 1
