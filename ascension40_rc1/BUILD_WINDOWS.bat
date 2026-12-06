@echo off
setlocal
cd /d "%~dp0"
echo COMMAND CENTER - ASCENSION 4.0 RC1 Preview - Developer build
if /i not "%~d0"=="%SystemDrive%" (
 echo Extract to the Windows system drive before building.
 goto fail
)
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
 echo Install Inno Setup 6 from https://jrsoftware.org/isdl.php or use the GitHub workflow.
 goto fail
)
python --version || goto fail
python -m venv .cc-build || goto fail
".cc-build\Scripts\python.exe" -m pip install -r requirements-build.txt || goto fail
".cc-build\Scripts\python.exe" command_center.py --self-test || goto fail
".cc-build\Scripts\python.exe" test_intelligence.py || goto fail
".cc-build\Scripts\python.exe" test_release_candidate.py UpdateTests.test_integrity || goto fail
".cc-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --collect-submodules pycaw --name CommandCenterAscension --icon command_center.ico --distpath dist --workpath build command_center.py || goto fail
"%ISCC%" CommandCenter.iss || goto fail
if not exist "output\CommandCenter-Ascension-RC1-Setup-4.0.0-x64.exe" goto fail
echo Installer: %CD%\output\CommandCenter-Ascension-RC1-Setup-4.0.0-x64.exe
pause
exit /b 0
:fail
echo Build failed. Check the output above. No system tuning was applied.
pause
exit /b 1
