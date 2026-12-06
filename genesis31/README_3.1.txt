COMMAND CENTER — GENESIS 3.1.0 / ACCESSIBILITY
Developer candidate; not a prebuilt Windows installer.

Changes:
- New Preferences > Getting started page, with opt-in update checks and minimal bug report copying.
- New installs open Getting started once; existing profiles remain at Overview.
- Reduced background starfield callback frequency; slower Smart Boost animation in Quiet mode.
- All 26 previous pages remain, with one new page.
- Windows x64 installer recipe bundles Python and psutil into a standalone executable.
- Optional Ollama and PresentMon remain separate; no automatic downloads.
- Update checker contacts public GitHub Releases only when clicked. It lists newer numeric version tags, including pre-releases; no automatic installs.
- Bug report copies only OS/version/architecture, app page, and recent UI exception types. Review before sharing. Existing full diagnostic exports may include device information.

Developer build:
Use the included GitHub workflow (recommended), or on Windows x64 install Python 3.12 and Inno Setup 6 from their official sites, then run BUILD_WINDOWS.bat. The script installs build dependencies in a local virtual environment, compiles and tests the app, and generates output/CommandCenter-Setup-3.1.0-x64.exe. A network connection is needed for build dependencies.

Test installer before publishing: close any running Command Center first. Run the generated setup normally, not as Administrator. Check launch, shortcuts, Smart Boost, Ollama, PresentMon, update checker, and settings/benchmarks. Test uninstall and reinstall in a spare Windows account or VM. The installer targets the same LocalAppData/CommandCenterApp directory as 3.0; settings live separately in LocalAppData/PCCommandCenter and are not deleted on uninstall. Back up your settings before testing. No COREX changes. Installer is unsigned; do not publish until you have verified the build and checksum and tested it. Do not disable security software to install.

Windows-only functions and packaging need real Windows validation. The older README is included only for existing feature documentation; use this file for 3.1 installation instructions.
