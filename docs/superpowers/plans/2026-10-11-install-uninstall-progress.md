# Execution ledger — plan: 2026-10-11-install-uninstall.md

- Written specification approved by user. User explicitly requests no additional design approvals; continue inline.
- Task 1 -> Task 2: operation-specific RSA recovery key, persisted before begin; status/complete use certificate `removal:<operation UUID>`.
- Task 2 -> Tasks 3/4: helper must preserve the interactive user's DPAPI identity; no secret arguments/files.
- Ruling: preserve existing backend local work, and do not commit mixed pre-existing changes. Apply narrow edits with original-byte SHA256 checks. Cost if wrong: concurrent changes must be reconciled before copy.
- Ruling: use current authorized checkouts rather than switching a heavily modified backend into a clean worktree that omits its personal-workspace features. Cost if wrong: final review must distinguish existing work from this feature.
- Backend RED: 14 tests, 12 expected missing-route/policy failures; one user-factory error fixed after inspecting Users model; one cross-workspace denial already passed.
- Backend changes applied through environment-approved copy to ../auth; live DB migrations not run.
- Implemented Tasks 1–4: certificate-generation-bound code issuance, atomic begin,
  retained audit/session revocation/allocation completion; shared recovery/setup
  services; original-user DPAPI and process-verified native IPC; pre-copy activation;
  native online removal and company/personal issuance UI.
- Independent review found four Important issues. Fixed asynchronous verification
  across polling; retained protected native recovery master/target identity until
  acknowledgement; bound codes to certificate generation and locked issuance;
  rejected historical RSA key reuse by canonical key bytes before token claim.
- Review regression: async/source guards failed before fix; archived PKCS1 key
  reactivation returned 200 before fix and now returns 409 without consuming token.
  Added generation-change-at-claim, nonce replay and issuer-revocation checks.
- Removed prepared activation-key journal during user credential cleanup.
- Verification: agent 137 tests OK, 2 VM-only skipped including final delayed
  verification regression; backend relevant 42 tests OK; frontend 11 tests OK,
  Vite build OK; makemigrations --check --dry-run reports no changes.
- Wider backend run: 75 tests, 13 failures in browser HTML/redirect expectations
  against existing SPA routes. This task did not edit the browser route handlers;
  do not claim that broader suite passes or rewrite unrelated frontend migration.
- Inno 6.7.3 compilation passed with placeholder binaries; native non-installing
  Inno/real Python pipe roundtrip passed. Full install/remove/cross-user UAC,
  native cancellation and failure recovery remain disposable-VM acceptance work.
- Final helper rebuild is blocked locally: PyInstaller 6.22.3 runw.exe disappeared,
  then official cached-wheel reinstall failed Permission denied at that path.
  Defender matching detections returned none; directory ACL grants User full
  control. Cause of per-file denial remains unresolved; no protection bypass used.
  Earlier helper build passed, but it predates final fixes and is not releasable.
- Ruling: no mixed backend commit, live DB migration, version bump, release catalog
  change or publication. Recovery executable masters are retained after success.
- Documentation updated for implemented flow, deployment prerequisites and limits.
- Follow-up startup error: InitializeWizard expanded {app} before directory
  initialization. Reproducing source test failed before fix. Helper launch now
  occurs once when activation page opens, with WizardDirValue; file-copy gate
  also rejects directory drift. Agent 138 tests OK (2 VM-only skipped), Inno
  6.7.3 compilation OK with placeholder binaries. Published EXE is unchanged.
- Follow-up session 403: same hardware UUID exists in company and personal
  workspaces; Windows username User differs from personal owner t. Added signed
  certificate-scoped personal owner resolution without deleting live records or
  changing company authentication. Original request bytes are verified before
  resolving handler identity; sessions for other personal users are denied.
  Agent stores returned canonical username for face and remote approval contexts.
  RED reproduced 403 with Windows username and wrong-user selection; agent
  context test reproduced Windows User instead of owner. Agent 139 tests OK,
  2 VM-only skipped; backend scoped regression suite 49 tests OK. No schema
  migration or package publication needed for the
  backend compatibility fix; installed EXE remains unchanged.
- Removal issuance follow-up: actual DB had 0005 marked applied but no
  certificate_generation column because the early migration was edited after
  application. Reproduced SQLite no-such-column. Restored original 0005 and added
  conditional, state-consistent 0006 for original/already-expanded schemas.
  Fresh DB removal/personal regression suite: 31 tests OK; migration consistency
  check: no changes. Verified SQLite backup before repair command. Live migration
  command found 0006 already applied (concurrent external change); actual column
  exists, code records exist, and target personal device 12 is now removal_pending.
  No new verification code issued against that pending operation; no PC data
  deleted. Recovery must resume the existing operation rather than issue again.
- Native uninstall follow-up: Inno opens DAT exclusively before script callbacks;
  usUninstall copy2 cannot work. Reproduced WinError 32 using a real exclusive
  Windows handle. Snapshot preparation now runs at ssPostInstall, writes an
  admin-protected generation/SID/path/hash manifest and refreshes on each install.
  Uninstall checks the existing snapshot without touching source DAT. Stale or
  tampered snapshots fail closed. Legacy prepare calls reuse a verified snapshot.
  Added guarded PowerShell recovery for currently installed older helpers: close
  failed uninstaller, prepare snapshot, run disposable native copy, resume online.
  Agent 141 tests OK (2 VM-only skipped); Inno compilation passed with placeholder
  binaries. Installed EXE and actual removal were not changed/executed by tests.
  Migration compatibility tests: 2 OK. Recovery script PowerShell parser OK;
  script has not been executed against the live installation.
