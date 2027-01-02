# Windows Manual Acceptance — v0.1.110

Automated CI has already verified the Python/API suite, the packaged native EXE startup and health endpoint, SQLite initialization, portable/installer assembly, upgrade, uninstall and user-data preservation. This short walkthrough covers behavior that a cloud runner cannot certify on the user's Windows session.

## 1. Startup and active profile

1. Start **PoE 2 Market Terminal** from the installed shortcut.
2. Wait for Overview to finish loading.
3. Confirm the selected league/mode chip is visible and the app does not show a local-service or WebView2 error.

Expected: the window opens normally, the active profile is shown, and the dashboard remains responsive.

## 2. Windows notifications and sound

1. Open Settings and enable notifications and sound.
2. Use **Test alert**.
3. Confirm a Windows notification appears and an audible alert plays.
4. If Windows asks for notification permission, allow it and repeat the test.

Expected: the test reports which channels succeeded or why a channel was blocked. Do not treat a silent or permission-blocked test as a pass.

## 3. Minimized alert and click-through

1. Create a temporary watch alert for a currently observed item, using a target that the next refresh can realistically meet.
2. Minimize the application.
3. Trigger a manual refresh before waiting for the normal hourly worker cycle.
4. When a matching notification appears, click it.

Expected: Windows restores/focuses the app, opens Alerts, and selects or scrolls to the matching event. Remove the temporary alert afterward.

## 4. Backup and restore

1. Create a fresh backup from the app's data/backup controls and save it outside the installation folder.
2. Confirm the file exists before proceeding.
3. Restore that same backup and confirm the operation.
4. Reopen or restart the app if prompted.

Expected: the app returns with the same profile, paper wallet, transaction history, market history and saved research data. The restore process must create a safety copy before replacing the live database.

## 5. Live sync and Farm Research

1. Open the worker/sync diagnostics and run a manual refresh.
2. Confirm the selected league, snapshot timestamp, category counts and any partial-category errors are visible.
3. Open Farm Research and inspect the saved-run summary for an activity with at least five fully priced batches.

Expected: complete and partial syncs are visibly different. Farm Research reports descriptive statistics from saved batches only; it must not invent drop probabilities or guaranteed future profit.

## Acceptance record

- App startup / active profile: pass / fail
- Test notification: pass / fail
- Test sound: pass / fail
- Minimized notification + click-through: pass / fail
- Backup / restore / data preservation: pass / fail
- Live sync diagnostics: pass / fail
- Farm Research summary: pass / not enough saved batches / fail

Do not delete or overwrite the user's only backup during this walkthrough. If any step fails, record the exact message and the relevant worker/alert status before changing settings or reinstalling.
