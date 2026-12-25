# Code signing policy (draft; not yet approved)
PDF Studio is an AGPL-licensed open source project. It has not received a
SignPath Foundation certificate. Only after formal approval may the project
claim the SignPath.io/SignPath Foundation free-signing attribution.

## Team roles — to be completed by the repository owner
- Authors/committers: repository maintainers, identified by their GitHub accounts.
- Reviewers: assigned maintainers with responsibility for reviewing changes.
- Approvers: assigned maintainers authorized by the team to approve release signing.
- All team members must use MFA for GitHub and SignPath.

The eventual public policy must identify the actual members or link to the
relevant GitHub teams. Do not substitute placeholder or fictitious team
members in the application.

## Release controls
- Source, tests, dependencies and build scripts are public and reviewed.
- Build only from a known Git revision; retain the build log and SHA-256.
- Test the Windows install, launch, document processing and uninstall before release.
- Do not circumvent SignPath controls. Every release requires manual signing approval.
- Sign only the project's own binaries. Do not sign upstream binaries under
  the project's certificate; use signed upstream distributions where available.
- Apply product and version metadata for the application and its installer.
- Obtain guidance from SignPath on signing order for the PyInstaller app,
  Inno Setup installer and generated uninstaller; do not assume signing the
  installer alone will make every executable or library trusted.
- Once approved, add the actual signing workflow using the organization ID,
  project slug, artifact configuration and secret obtained by the owner;
  never commit tokens, keys or passwords.
- Publish exact signed artifacts, matching source release and SHA-256 values.
- Privacy: see [PRIVACY.md](PRIVACY.md).

Reference: https://signpath.org/terms
