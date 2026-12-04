# Home Assistant credential recovery implementation plan

**Goal** Start Home Assistant's native reauthentication after an official Verisure password change from the panel or installation device. Confirm that the renewed session still covers the registered installation before committing local credentials.

**Architecture** Both entry points start the existing Core repair for the registered entry and accept no secret input. The native config flow preserves the configured account, masks the password and SMS code, verifies installation membership using the fresh session and uses the existing transaction for persistence and rollback.

- [x] Verify native and WebSocket admission, active-flow handling and zero provider requests when opening a repair.
- [x] Verify password and OTP selectors, same-entry login, fresh installation membership after login or SMS, unconfirmed outcomes and rollback before local commit.
- [x] Verify the compiled panel opens the Core recovery path without sending credentials and works when the selected installation is offline.
- [x] Record the official and synthetic evidence and household scope. Verify the complete local suites and the candidate package before publishing the branch review.
