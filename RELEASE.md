# Release Workflow

This document outlines the correct process for creating releases of the Kostal Piko Legacy integration.

## Self-contained client alpha

The `feature/self-contained-inverter-client` branch changes runtime behavior
and prepares **2.0.0-alpha.1** in both version files. Unlike the earlier
documentation-only update, this warrants a new version when published.
Do not overwrite or retag 1.4.0.

Before publishing:

- Build and test the ZIP using [DEVELOPMENT.md](DEVELOPMENT.md#build-and-test-the-installable-zip).
- Run `bash scripts/check-code.sh` locally; CI is intentionally deferred.
- Verify 2026.3.0 and 2026.10.2 package tests with no `kostalpiko` installed.
- Check persisted upgrade/recorder tests, custom entity/device IDs, automatic
  options reload, reconfiguration, diagnostics privacy, BA zero and missing values,
  outage/recovery, and reauthentication.
- Record a real-inverter test (model/firmware and BA presence, without serial
  or credentials) before promoting to stable.
- Follow the ordered release checklist below; use a prerelease tag and
  `--prerelease` for the alpha. Attach the generated ZIP and checksum.
- Put **NOT TESTED ON REAL HARDWARE** prominently in release notes; alpha is for
  hardware validation, not a production certification.
- Explain that standard-page failures now report unavailable, optional BA may
  independently be unavailable, redirects are not followed, settings reload
  automatically, and legacy entries adopt their existing serial as entry unique ID.

Building the local package does not commit, push, tag, or publish a release.

## Compatibility and support metadata updates (no new release)

New test evidence does not itself require a new integration version. The
October 20, 2026 checks verified the unchanged integration 1.4.0 on HA
2026.10.2. Keep its version and existing tag unchanged when publishing only
documentation, development/test tooling, and HACS support metadata.

The maintainer selected HA 2026.3.0 as the minimum supported version on
October 20, 2026. This update raises `hacs.json` from 2021.12.0 accordingly;
announce that older HA installations must upgrade. This does not change
the integration's runtime code or retroactively alter its existing release tag.
HA 2026.10.2 is the latest tested version, not the support minimum. Keep the
known options-selection failure on 2026.3.0 visible in compatibility notes.

Before committing or pushing this update:

- Review the diff and include the new development guide, `dev/`, and
  `scripts/ha-dev.sh` together; tracked documentation alone is insufficient to
  reproduce the checks.
- Keep `.local/`, `.venv/`, accounts, credentials, database files, and backups
  out of the commit.
- Record exact HA, integration, and library versions, test date, scope, and
  limitations. Do not turn simulator results into a blanket hardware guarantee.
- Follow the commands in [DEVELOPMENT.md](DEVELOPMENT.md#6-validation) for
  runtime or test-tooling changes; documentation-only edits need no HA rerun.
- Review [the open verification gaps](DEVELOPMENT.md#remaining-verification-and-documentation-gaps).
  The HACS minimum is now 2026.3.0; keep that requirement consistent with
  the README and distinguish it from the exact versions actually tested.
- Check `git diff --check` and review `git status --short` before staging.
- Commit/push only after maintainer approval; do not retag 1.4.0 or create a
  new GitHub release just to publish this compatibility evidence.

## Release Checklist

Follow these steps **in order** to create a new release:

### 1. Update Version Numbers
Update the version in these files:
- `custom_components/kostal/manifest.json` - Update `version` field
- `custom_components/kostal/__init__.py` - Update `__version__` variable

### 2. Update CHANGELOG.md
Add a new section at the top with:
- Version number and date
- Changed/Added/Fixed/Removed items
- Any testing notes or important information

### 3. Commit and Push Changes
```bash
# Stage the changes
git add CHANGELOG.md custom_components/kostal/manifest.json custom_components/kostal/__init__.py

# Commit with descriptive message
git commit -m "Release vX.X.X - Brief description

- Change 1
- Change 2
- Change 3"

# Push to GitHub
git push origin master
```

### 4. Create Git Tag
```bash
# Create the tag
git tag vX.X.X

# Push the tag to GitHub
git push origin vX.X.X
```

### 5. Create GitHub Release
```bash
# For pre-releases (rc, beta, alpha)
gh release create vX.X.X-rc.Y \
  --title "vX.X.X-rc.Y - Title" \
  --notes "Release notes here" \
  --prerelease

# For stable releases
gh release create vX.X.X \
  --title "vX.X.X - Title" \
  --notes "Release notes here"
```

## ⚠️ Common Mistakes to Avoid

1. **DO NOT** create the GitHub release before committing and pushing changes
2. **DO NOT** create the tag before committing changes
3. **Always** follow the order: commit → push → tag → push tag → GitHub release

## Version Numbering

This project follows [Semantic Versioning](https://semver.org/):
- **MAJOR.MINOR.PATCH** (e.g., 1.3.1)
- **MAJOR.MINOR.PATCH-rc.X** for release candidates
- **MAJOR.MINOR.PATCH-beta.X** for beta releases
- **MAJOR.MINOR.PATCH-alpha.X** for alpha releases

Examples:
- `1.3.1` - Stable release
- `1.3.1-rc.1` - First release candidate for 1.3.1
- `1.4.0-beta.1` - First beta for 1.4.0

## Release Types

### Release Candidate (rc)
Pre-release for testing before stable release. Use `--prerelease` flag.

```bash
gh release create v1.3.1-rc.1 --title "v1.3.1-rc.1 - Description" --notes "..." --prerelease
```

### Stable Release
Final production-ready release.

```bash
gh release create v1.3.1 --title "v1.3.1 - Description" --notes "..."
```

## Quick Reference

**Correct Order:**
1. Update version files
2. Update CHANGELOG.md
3. `git add` → `git commit` → `git push`
4. `git tag vX.X.X` → `git push origin vX.X.X`
5. `gh release create`

## Example: Releasing v1.3.1

Here's a concrete example of releasing version 1.3.1:

```bash
# 1. Update version in manifest.json and __init__.py (already done)

# 2. Stage and commit changes
git add custom_components/kostal/manifest.json custom_components/kostal/__init__.py CHANGELOG.md
git commit -m "Release v1.3.1 - Modernization and deprecation fixes

- Removed all deprecated code
- Updated to HA 2026 best practices
- Added options flow support
- Improved async patterns"

# 3. Push to GitHub
git push origin master

# 4. Create and push tag
git tag v1.3.1
git push origin v1.3.1

# 5. Create GitHub release
gh release create v1.3.1 \
  --title "v1.3.1 - Modernization Release" \
  --notes "## What's New

✅ Fully compatible with Home Assistant 2026.3.0
✅ All deprecated code removed
✅ Options flow - update sensors after setup
✅ Modern async patterns
✅ Better code maintainability

## Changes
- Removed deprecated \`@Throttle\`, \`hass.loop\`, \`hass.add_job\`, and \`CONNECTION_CLASS\`
- Implemented options flow for updating monitored sensors
- Updated to current HA development best practices

## Testing
Verified with Home Assistant 2026.3.0 - all features working correctly.

See [CHANGELOG.md](https://github.com/feutl/ha-kostal-piko-legacy/blob/master/CHANGELOG.md) for complete details."
```

## Post-Release Checklist

After creating a release:
- ✅ Verify the tag appears on GitHub
- ✅ Verify the release appears on the Releases page
- ✅ Check HACS can discover the new version (may take a few hours)
- ✅ Test installation of the new version in a test HA instance
- ✅ Monitor issue tracker for any problems

## Helpful Git Commands

```bash
# View all tags
git tag

# Delete a local tag (if you made a mistake)
git tag -d vX.X.X

# Delete a remote tag (use with caution!)
git push origin --delete vX.X.X

# View commit history
git log --oneline

# Check current branch and status
git status
```

**If you mess up:**
```bash
# Delete local tag
git tag -d vX.X.X

# Delete remote tag
git push origin :refs/tags/vX.X.X

# Recreate tag on correct commit
git tag vX.X.X

# Force push the corrected tag
git push origin vX.X.X --force
```
