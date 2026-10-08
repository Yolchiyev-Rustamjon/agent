# Windows installer: installation and authentication are separate

From Windows v1.0.1 the installer only copies files, creates shortcuts/startup
entries, and optionally launches the agent after Finish. It makes no backend
requests and asks for no activation code. Backend 409/enrollment status cannot
block file installation. Registration and MFA remain enforced by the running
agent; this change grants no authentication or access permission.

Inno Setup handles native Cancel/X and rollback during cancellable installation
stages (AllowCancelDuringInstall=yes). Cancel is no longer tied to WinHTTP.
The obsolete installer_network.iss and timer callbacks have been removed.

Before distributing, verify in a disposable Windows VM:

1. Stop the backend or disconnect the VM network. Installation still completes.
2. Uncheck the post-install launch option. The installer sends no check-pc,
   validate-code or session-start requests.
3. Cancel/X before and during file copying. Native cancellation remains usable.
4. Finish closes setup. Launch the agent separately and confirm registration/MFA
   still apply, including enrollment-required responses.

Earlier builds checked enrollment inside setup; a browser-approved PC returned
409 and prevented installation. v1.0.1 removes that incorrect dependency.
