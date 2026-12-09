# Packaging for package managers

Drafts for a human to submit. Nothing here is published or posted by the repo.

| Manager | File | Who submits | Notes |
|---------|------|-------------|-------|
| Homebrew | `homebrew/llm-localizator.rb` | Owner, into a tap (`wwylon/homebrew-llm-localizator`) | Pinned to the 0.5.4 PyPI sdist and its two runtime deps. Run `brew audit --new --strict` and `brew test` on macOS before the tap push. |
| AUR | `aur/PKGBUILD` | Owner, with an AUR account (`makepkg --printsrcinfo > .SRCINFO`) | Builds the 0.5.4 sdist with hatchling. Run `namcap` and `makepkg` on Arch first. |
| Winget | none | n/a | Winget needs an installer (exe/msi/zip). The package is pure Python on PyPI, so there is nothing to point a manifest at. `pipx install llm_localizator` is the Windows route; a PyInstaller build would be a separate project. |
| n8n node, VS Code extension | `../integrations/` | Owner (npm account; Marketplace publisher) | Draft 0.1.0 with their own release lines, not published. See each README. |

After each release, bump the version, URL and sha256 in both files (the sha256 is on the PyPI release page).
Untested here: neither file was built (no macOS or Arch on this machine).
