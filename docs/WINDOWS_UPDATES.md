# Windows automatic updates

## First installation

1. Download the latest `PoE2MarketTerminal-Setup-win-x64.zip` from GitHub Releases.
2. Extract the complete ZIP into a permanent folder (for example, `%LOCALAPPDATA%\\Programs\\PoE2MarketTerminal`).
3. Start `PoE2MarketTerminalLauncher.exe`.

Always start the application through the launcher, not by opening the application executable directly.

## Update behavior

- The launcher checks the latest GitHub Release on every start.
- If a newer version exists, it downloads the Windows application package.
- The package SHA-256 checksum is verified before installation.
- Files are staged and swapped only after archive path validation.
- The app is then started.
- If GitHub is unavailable or an update fails, the last installed version is started.
- User data is stored separately under the current Windows user's Local AppData directory.

The launcher is a small bootstrapper and is included in the setup ZIP. Application payload updates do not overwrite the running launcher.
