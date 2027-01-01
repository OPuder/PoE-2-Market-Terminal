# Windows desktop releases

Each successful push to `main` publishes the Windows desktop app after the quality gate and Windows packaging job pass.

## Choose a download

- **`PoE2MarketTerminal-Setup-win-x64.exe`** — normal per-user Windows installer. Creates Start Menu and Desktop shortcuts and an uninstall entry. No administrator rights are requested.
- **`PoE2MarketTerminal-Portable-win-x64.zip`** — extract anywhere writable and start `PoE2MarketTerminalLauncher.exe`. No installation or administrator rights are required.
- **`poe2-market-terminal-win-x64.zip`** — internal application update payload; most users should choose one of the first two options.

## First launch

Start through `PoE2MarketTerminalLauncher.exe`. It checks the latest published release, verifies the application update ZIP with SHA-256, applies an update if one is available, and opens the native desktop window. No terminal or manually opened browser is required.

The desktop window uses the Microsoft Edge WebView2 runtime. Windows 11 normally includes this runtime. If the desktop window reports that WebView2 is unavailable, install the Microsoft Edge WebView2 Runtime and restart the app.

## Data and updates

- SQLite data and user settings remain in the current Windows user's Local AppData directory, outside replaceable application files.
- The portable package keeps its app files in the extracted folder; its user data remains in Local AppData.
- Updates are checked when the launcher starts. If GitHub is unavailable or an update fails, the last installed version is started.
- The portable folder must remain writable so the launcher can replace its `app` subfolder during updates.
