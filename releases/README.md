# Agent packages by operating system

## Versiyalarni ko‘rish va yuklab olish

| Operatsion tizim | Joriy versiya | Holati | Yuklab olish |
| --- | --- | --- | --- |
| Windows | [1.0.3](windows/VERSION) | Development / pre-release; no native login enforcement | [Download installer](https://github.com/Yolchiyev-Rustamjon/agent/releases/download/windows-v1.0.3-20261013-210621-214135/BioGuard_Setup_v1.0.3.exe) |
| Linux | [0.0.0](linux/VERSION) | Agent hali tayyor emas | Hali mavjud emas |
| macOS | [0.0.0](macos/VERSION) | Agent hali tayyor emas | Hali mavjud emas |

**[📥 Chiqarilgan paketlar — GitHub Releases](https://github.com/Yolchiyev-Rustamjon/agent/releases)**

Paket chiqarilganda uning versiyasi, sana-vaqti va aniq yuklab olish havolasi
shu katalogga qo‘shiladi. Eski chiqarilgan versiyalar ham ro‘yxatda saqlanadi.
GitHub Releases sahifasida mavjud paketlar Assets bo‘limidan yuklab olinadi.

### Chiqarilgan versiyalar

| OS | Versiya | Sana-vaqt (UZT) | Papka | Hash |
| --- | --- | --- | --- | --- |
| Windows | 1.0.3 | 2026-10-13T21:06:21.214135+05:00 | [EXE and manifest](windows/1.0.3/2026-10-13_21-06-21-214135_UZT/) | [SHA-256](windows/1.0.3/2026-10-13_21-06-21-214135_UZT/SHA256SUMS.txt) |
| Windows | 1.0.3 | 2026-10-13T20:13:05.271576+05:00 | [EXE and manifest](windows/1.0.3/2026-10-13_20-13-05-271576_UZT/) | [SHA-256](windows/1.0.3/2026-10-13_20-13-05-271576_UZT/SHA256SUMS.txt) |
| Windows | 1.0.3 | 2026-10-11T17:20:40.017387+05:00 | [EXE and manifest](windows/1.0.3/2026-10-11_17-20-40-017387_UZT/) | [SHA-256](windows/1.0.3/2026-10-11_17-20-40-017387_UZT/SHA256SUMS.txt) |
| Windows | 1.0.3 | 2026-10-11T16:15:19.469171+05:00 | [EXE and manifest](windows/1.0.3/2026-10-11_16-15-19-469171_UZT/) | [SHA-256](windows/1.0.3/2026-10-11_16-15-19-469171_UZT/SHA256SUMS.txt) |
| Windows | 1.0.3 | 2026-10-11T15:54:53.656709+05:00 | [EXE and manifest](windows/1.0.3/2026-10-11_15-54-53-656709_UZT/) | [SHA-256](windows/1.0.3/2026-10-11_15-54-53-656709_UZT/SHA256SUMS.txt) |
| Windows | 1.0.3 | 2026-10-08T20:31:03.263761+05:00 | [EXE and manifest](windows/1.0.3/2026-10-08_20-31-03-263761_UZT/) | [SHA-256](windows/1.0.3/2026-10-08_20-31-03-263761_UZT/SHA256SUMS.txt) |
| Windows | 1.0.2 | 2026-10-08 18:48:36 | [EXE va manifest](windows/1.0.2/2026-10-08_18-48-36-087876_UZT/) | [SHA-256](windows/1.0.2/2026-10-08_18-48-36-087876_UZT/SHA256SUMS.txt) |
| Windows | 1.0.1 | 2026-10-08 18:38:07 | [EXE va manifest](windows/1.0.1/2026-10-08_18-38-07-107456_UZT/) | [SHA-256](windows/1.0.1/2026-10-08_18-38-07-107456_UZT/SHA256SUMS.txt) |
| Windows | 1.0.0 | 2026-10-08 18:19:15 | [EXE va manifest](windows/1.0.0/2026-10-08_18-19-15-837413_UZT/) | [SHA-256](windows/1.0.0/2026-10-08_18-19-15-837413_UZT/SHA256SUMS.txt) |

---

Each OS has an independent `VERSION` file. Change only the version of the OS
being updated. These are development packages; SIMULATE and EXIT remain enabled.
Linux/macOS are not buildable agents yet; their `0.0.0` versions are placeholders.

Generated layout:

```text
releases/windows/1.0.0/2026-10-08_18-30-00-000000_UZT/
  BioGuard_Setup_v1.0.0.exe
  manifest.json
  SHA256SUMS.txt
  README.md
```

Linux and macOS use the same layout under their own directories when their
builders are implemented. Timestamp is Asia/Tashkent (UTC+05:00), including
microseconds so separate builds do not overwrite each other. Manifest records
OS, version, creation time, Git commit, file size and SHA-256.

To archive an existing package from the repository root:

```powershell
python builders/archive_package.py --os windows --file installer_output/BioGuard_Setup_v1.0.0.exe
```

The Windows GitHub build reads `releases/windows/VERSION`, passes it into Inno
Setup and archives its installer with this script. The uploaded Actions artifact
preserves the OS/version/timestamp folders. After a successful build the workflow
also publishes the installer and manifest to GitHub Releases with an OS/version/
timestamp tag and a pre-release label. Assets upload to a draft first; publication
occurs only after every upload succeeds. After publication the workflow commits
the OS/version/timestamp folder, installer, manifest and SHA256SUMS.txt to Git
with `[skip ci]` so the archive commit does not start another build. Actions copies expire
after 30 days. Releases assets remain until explicitly removed. Web integration
is separate.
