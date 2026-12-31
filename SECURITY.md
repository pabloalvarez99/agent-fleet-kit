# Security policy

## Supported versions

The latest commit on `main`. There are no releases.

## Reporting

If the repository's **Security** tab offers "Report a vulnerability", use it. If it does not, open an issue that only says you have a security report, with no details, and a private channel will be arranged.

## Boundaries

- `herdr-agente` starts agents with `--dangerously-skip-permissions`: whatever your account can do, they can do. These scripts are not a sandbox.
- `cb` rejects and redacts lines that look like tokens. It is a net, not a guarantee: do not paste secrets into notes.
- The watchdog acts on pull request comments and CI results of the repository you name. Point it only at repositories whose contributors you trust.
