COMMAND CENTER — GENESIS 3.0.0

Upgrade: close the existing app, extract this ZIP on the Windows system drive, run BUILD_WINDOWS.bat and then INSTALL_WINDOWS.bat. Or run python command_center.py with psutil installed. Same LocalAppData settings and benchmark files as INFINITY. Keep your old ZIP as a fallback.

GENESIS: all 26 tools remain accessible. Choose a category, then the single dropdown, or Find a tool. Smart Boost: click the lightning symbol to activate and restore app-only Quiet monitoring. Expand preferences for automatic detection. Connection Intelligence uses real Network Watch probe results, not example data. Benchmark Lab compares two saved records; Ctrl-click two rows. Assistant: Find models, select your separate Ollama service model, send or use offline explanations. Advanced setup is expandable.

Windows-specific actions, real PresentMon and Ollama need testing on Windows. No compiled EXE is included. COREX is not modified. Some specialist controls retain native tables and lists; long pages scroll.

The following INFINITY reference describes retained functions and safety restrictions; navigation names and screenshots may differ in GENESIS.

COMMAND CENTER — INFINITY 2.5.0

UPGRADE: Close the previous app. Extract to your healthy system drive. Run command_center.py with Python and psutil, or BUILD_WINDOWS.bat then INSTALL_WINDOWS.bat. Original ORBIT settings and benchmark records remain in LocalAppData/PCCommandCenter. New settings are stored in infinity.json. No automatic online updates. Do not extract into COREX.

SMART BOOST: Gaming > Smart boost. Opt in to detecting exact saved game executable names every five seconds. Quiet monitoring and paused stars are temporary. Optionally start Network Watch or record telemetry in memory (only if no previous unsaved recording exists). After two missed game checks, settings are restored. Manual monitoring is not stopped by automatic boost unless the boost itself started it. Disabling boost restores its own changes. It does not automatically change Windows, kill processes, or start PresentMon. Frame Lab still requires its official console executable and manual capture.

LATENCY LAB: Reaction test estimates app-level click reaction time. Mouse event delivery test counts Tk events while moving inside its area; event coalescing and OS scheduling mean this is not hardware polling rate. Neither test measures full input-to-display latency. Primary display refresh is OS-reported where available. Use Windows Advanced Display to verify.

CONNECTION INTELLIGENCE: Start Network Watch first. At least eight probe cycles are required; score is a simple heuristic using public ICMP missing replies and adjacent-reply variation, not absolute latency or game-server connectivity. Gateway comparison can suggest local versus upstream issues but is not proof. Link speeds are driver-reported; 100 Mbps is flagged only as something to investigate when unexpected. Existing adapter controls remain individually approved and reversible.

ASSISTANT: Discover installed models from your own Ollama service at 127.0.0.1:11434, select a local model, ask a question. Streaming replies, recent in-memory conversation context, New conversation and Stop are added. Stop suppresses further displayed text and requests cancellation; the connection may take until the read timeout to close. No AI commands, no automatic model installation. Copy setup command offers ollama pull qwen2.5:1.5b for a separately owned local service only; do not run against COREX. Inference competes for CPU/GPU resources. Offline explanations remain available.

BENCHMARK LAB: Existing archive, filter by process, save current capture, compare two rows and export CSV. Retains up to 100 records. Compare repeatable conditions, not arbitrary matches. Quick Actions allows four saved shortcuts; Alerts is opt-in in-app history (not Windows toast notifications). Restore Center shows existing power and adapter backups and logs INFINITY operation outcomes; only supported changes are restorable, and Windows approval/admin requirements still apply. No blanket system tweak presets or promised FPS gains.

VALIDATION: Legacy and new Python logic tests, 26-page Linux virtual desktop navigation at 1440x1080, simulated game detection/restoration, simulated AI UI streaming and reaction test passed. Real Windows driver/power changes, live Ollama streaming, PresentMon, OS-reported refresh and Windows packaging still require Windows testing. No prebuilt EXE.

--- ORBIT and previous feature reference ---

COMMAND CENTER — ORBIT 2.1.0

Install: extract to your Windows system drive. Run command_center.py with Python and psutil, or run BUILD_WINDOWS.bat then INSTALL_WINDOWS.bat. Close the previous version first. Preferences, benchmark records and power-plan restore data stay in LocalAppData/PCCommandCenter. Do not extract over COREX or onto a failing disk.

NAVIGATION: Home, Gaming, Connection, Storage, Assistant, Preferences. Pages have a scrollable content area; use the right scrollbar or mouse wheel. F11 toggles fullscreen. All existing NOVA features remain.

AI: Assistant > Find installed models > approve connection to your own Ollama instance at 127.0.0.1:11434 > choose a model > Ask AI. The list is sorted by model file size, not actual RAM or speed. It excludes obvious cloud/remote model entries. If no model is available, use the built-in Explain readings button or open the official Ollama setup guide. Install Ollama/models separately yourself; never connect to a dedicated COREX service. Model selection persists. No automated installs, downloads, model deletion, service start/stop, or system actions by the AI. Inference can consume RAM/VRAM and interfere with gaming. The local API must be running before detection.

GAMING: Performance offers Gaming Mode (reduces Command Center overhead), the reversible power-plan manager, Windows Game Mode, graphics, display, mouse, capture and startup settings shortcuts, a one-second process CPU sample, and links to Frame Lab and Game Hub. PresentMon still requires its separate official console executable. No process injection or process killing. Frame-time is not total input latency. No guaranteed FPS or ping gains.

NETWORK: Connection > Adapter settings > Read adapters. Review driver settings, link speed and IPv4 DNS. Native Windows settings and Device Manager provide Wi-Fi/Ethernet configuration. The optional Try lower batching control works only for a physical adapter exposing the standardized *InterruptModeration setting. This may restart the network adapter, so do not use during a game. It can increase CPU utilization and may make performance worse. Administrator rights may be required; there is no automatic elevation. The original value is saved before a change and can be restored by Restore original, even after restarting the app. Only one experiment can be active. On error, the backup remains. If restoration fails, open native adapter properties and use the original value in LocalAppData/PCCommandCenter/interrupt_moderation_backup.json. No other network driver settings are automatically changed. Export settings saves a local reference snapshot; it is not an automatic full adapter rollback. DNS does not reduce established game-server latency.

VALIDATION: Python compilation, legacy and new logic assertions, navigation through 19 pages on a Linux 1440x1080 virtual display, simulated model/adapter results, Gaming Mode restore and mocked adapter backup/restore passed. Actual Windows-specific controls, local model inference, PresentMon and Windows EXE generation must be tested on Windows. Package includes builder, not a compiled EXE. Do not run the optional adapter experiment unless you are prepared to restore it.


LEGACY NOVA DOCUMENTATION (retained for existing features):
COMMAND CENTER — NOVA 2.0.0

New in NOVA: Intelligence, Network Watch, Assistant, temporary Gaming Mode and selectable Overview cards. Intelligence uses conservative heuristics, not proof of bottlenecks. Network Watch sends opt-in probes to 1.1.1.1 and the default gateway when available, and exports CSV. Gaming Mode only changes this app’s monitoring profile and stars, then restores them. Use Optimize separately for approved Windows power changes. Assistant has a built-in rules-based explanation; optional local-model chat uses an existing separately configured Ollama server at 127.0.0.1:11434 only after confirmation. Do not use a COREX service or cloud model. No model is installed, downloaded or managed. No automatic online updater.

UPGRADE: Close the old app. Extract to the system drive. Replace the source or run BUILD_WINDOWS.bat then INSTALL_WINDOWS.bat. Installer backs up any existing installed EXE as CommandCenter.previous.exe in %LOCALAPPDATA%\CommandCenterApp. To roll back, close the app and manually replace CommandCenter.exe with a copy of that file. Settings are not rolled back. Backup older versions separately if desired.

TESTING: Python compile, logic and 17-page Linux desktop smoke test passed. New monitoring data and local AI integration need Windows/live service validation. No Windows EXE is prebuilt.

PREVIOUS FEATURE GUIDE (still applicable):
COMMAND CENTER — NOVA 2.0.0
M6 Game Hub / M7 Overlay / M8 Personalize / M9 Windows packaging

QUICK START: extract this ZIP into a folder on your system drive (normally C:).
Close ECLIPSE before replacing its script. Run python command_center.py.
If psutil is missing: python -m pip install psutil.
Your existing settings and data remain in %LOCALAPPDATA%\PCCommandCenter.

EXE: double-click BUILD_WINDOWS.bat on Windows with Python and internet access.
It creates an isolated build environment, installs psutil and PyInstaller, and
builds dist\CommandCenter.exe. This archive is source, not a precompiled EXE.
Optional: run INSTALL_WINDOWS.bat to copy the EXE to your user LocalAppData and
create a desktop shortcut. No elevation required. Close the app before replacing
it. No code signing is included. To uninstall, close the app and delete the
shortcut and the CommandCenterApp installation folder; settings are separate.

GAME HUB: select or create a profile with exact executable name, sampling rate,
and capture duration. Apply profile opens Frame Lab. This does not launch games
or change their settings. Save Frame Lab result to retain a benchmark, then
Ctrl+click two rows and compare. History is capped at 100 results. Compare like
with like: same game, settings, map and workload.

OVERLAY: Show HUD creates a separate always-on-top desktop window. Drag its
header to reposition, close with X. Choose metrics and opacity in Overlay.
The HUD is not click-through. Borderless/windowed games may show it; exclusive
fullscreen may cover it. Live FPS is calculated from recent arriving frame
intervals during a timed PresentMon recording, grouped by process and swapchain.
No current data means unavailable. The most active recent stream is used; select
the appropriate stream in Frame Lab for final analysis. Ping is the last test
average, not live game latency. No injection, hooks or anti-cheat bypass.

PRESENTMON: obtain the official standalone console executable from
https://github.com/GameTechDev/PresentMon/releases . Select it in Frame Lab.
Start the target game, select its process and duration, then approve Record FPS.
There is a 5-second start delay. The stdout CSV is saved locally; the HUD uses
arriving frame data if available. Final analysis is based on presentation
intervals, not necessarily displayed frames. ETW permissions and the correct
console version are required. CSV import remains available. No indefinite FPS
capture: select 15/30/60/120 seconds. Do not bypass access restrictions.

PERSONALIZE: custom color, star density and drift speed. Appearance retains
preset colors, fullscreen and stars on/off. All preferences are saved locally.

STORAGE: read-only folder scanning, only system drive on Windows. No automatic
deletion, no repair, no junction traversal, no scanning COREX. Physical disk
health and Storage Spaces status are separate; a healthy status is no guarantee.
OPTIMIZE: only explicit approved power-plan changes affect Windows. Restore
original remains available. No promised FPS boost, no registry changes.

TESTING: Python compile, legacy/new logic tests and 14-page desktop navigation
on Linux passed. Simulated HUD FPS/staleness and benchmark comparison passed.
Windows EXE build, install, real PresentMon streaming, overlay over real games,
Windows telemetry and power-plan switching are not verified on Windows here.
