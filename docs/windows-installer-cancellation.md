# Installer cancellation checks

The installer previously sent synchronous WinHTTP requests from NextButtonClick.
While the server was slow/unreachable, the wizard could not handle Cancel or X.

The network checks now run asynchronously in `installer_network.iss`, polled by
a 250 ms Windows timer without waiting. The wizard remains on the current page;
Next/Back and the activation input are disabled while checking, but Cancel stays
enabled. On success the user clicks Next to continue. Errors are shown inline;
the user can retry or close. The overall request deadline is 30 seconds.

Cancel/X on the welcome/activation pages aborts WinHTTP, removes the timer and
exits without an additional confirmation. Setup teardown also cleans pending
requests. Actual file installation retains Inno Setup's normal cancel/rollback
behavior (`AllowCancelDuringInstall=yes`). Windows finalization stages may no
longer support rollback; completion is closed with Finish.

No installer was built or installed locally: Inno Setup compiler is unavailable.
The source regression tests guard against synchronous POST and missing cancellation
cleanup; they do not prove Windows GUI behavior. Before distributing, build in a
disposable VM and verify:

1. Start a request against a server that accepts the connection but never responds.
   Cancel and X must immediately close the wizard; it must not advance or install.
2. Let the request time out: controls recover, status explains retry/cancel.
3. Test connection refusal and HTTP 400/409/500: retry and closing remain possible.
4. Test HTTP 200: Next advances without repeating the completed request; changing
   an approved activation code requires a new check.
5. Cancel before requesting, while requesting, and during normal file copying.
6. Reopen setup after cancellation: no old request/approval is retained.

References: [Inno timer callbacks](https://jrsoftware.org/ishelp/topic_isxfunc_createcallback.htm),
[WinHTTP asynchronous polling](https://learn.microsoft.com/en-us/windows/win32/winhttp/iwinhttprequest-waitforresponse),
[Inno cancellation setting](https://jrsoftware.org/ishelp/topic_setup_allowcancelduringinstall.htm).
