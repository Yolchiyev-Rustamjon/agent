# Project rules

## Pre-release controls — user requirement

This project has not been released as a production product yet.
Until the user explicitly authorizes the production release, every OS agent
(Windows, Linux, macOS) must show working **SIMULATE** and **EXIT** buttons.

- Keep the controls in the shared UI and shared controller.
- Environment selection, backend domain and build packaging must not hide them.
- New OS runtimes must implement their unlock/exit actions through their adapter.
- Do not remove or disable these controls without the user's explicit instruction.
- Linux/macOS are currently placeholders; this rule applies when implemented.

## OS versions and download catalog

- Maintain independent versions in `releases/windows/VERSION`,
  `releases/linux/VERSION`, and `releases/macos/VERSION`.
- Keep the version catalog in `releases/README.md` consistent with those files.
- Preserve the visible catalog link near the top of the root README.
- When publishing an actual package, add its OS, version, creation date/time,
  and exact download link to the catalog; retain older published entries.
- Never show a download as available before its package has actually been published.
- Placeholder versions and unreleased builds must be clearly identified.
- Actual published packages belong in the tracked `releases/<os>/<version>/<timestamp>/`
  folder with EXE/package, `manifest.json`, `SHA256SUMS.txt`, and download README.
- Do not ignore version archive folders or store packages only as temporary Actions
  artifacts. Publish the package and separate checksum file to GitHub Releases too.

## Keep the approved platform layout

- The installer must ask for the org token at the beginning, before copying any
  agent files. Allow paste. Validate activation before proceeding with installation;
  on failure allow retry and working native Cancel/X. If the PC is already
  activated, show its activation state explicitly on that page instead of silently
  skipping it. This is a user requirement; the current post-copy activation helper
  does not satisfy it and must be moved to the pre-copy flow.
- Provision keys and certificates in
  the same user context as the agent. Never pass tokens in command arguments,
  logs or plaintext temporary files. Keep enrollment checks and biometric
  sessions out of the file-copy stage. Activation must allow cancellation/retry.

- OS integration belongs in `platform_adapters/<os>/`, shared UI orchestration
  in `app/`, and shared services in `services/`.
- Do not recreate root `windows/`, `arxive/`, or aliases for OS modules in `core/`.
- Keep OS builders together in `builders/<os>/` and independent versions in
  `releases/<os>/`.
