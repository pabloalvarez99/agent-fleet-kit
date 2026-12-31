<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/header-dark.svg">
  <img alt="agent-fleet-kit: what a fleet of coding agents needs around it" src="docs/readme/header-light.svg" width="100%">
</picture>

Start coding agents, give every pull request one owner, wake them when CI finishes and let them remember what the others learned, with no model call in any of these tools.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/run-dark.svg">
  <img alt="A real run: the shared memory saves a note, counts a repeated lesson, answers a question, and the test suite passes" src="docs/readme/run-light.svg" width="100%">
</picture>

## Try it in a minute

No agents needed. You need bash, jq, git, util-linux and Python 3.12 or later with SQLite FTS5.

```bash
git clone https://github.com/pabloalvarez99/agent-fleet-kit && cd agent-fleet-kit
tests/run

export CEREBRO_RAIZ=$(mktemp -d) PATH=$PWD/bin:$PATH
cp -r conf/vault.example $CEREBRO_RAIZ/vault && git -C $CEREBRO_RAIZ init -q
echo "Agents register a wait and end their turn." |
  cb g transversal/decisiones/2026-12-07-waits "Wait on events, not on timers"
cb q "how do agents wait for CI"
```

The tests fake herdr, `gh`, the load average and the temperature sensor. Four timing tests of `cb` run only with `CB_TIEMPOS=1`, on a quiet machine.

## What is different

These are the scripts of a fleet that builds and operates a security platform (2,794 pull requests merged in 82 days, measured on 2026-12-07; [how it was counted](https://github.com/pabloalvarez99)), with the product's paths turned into configuration.

- **Every pull request has one owner.** The watchdog skips one whose owner is still alive: [test](tests/vigia-pr-duenos.test.sh).
- **The author never approves.** A verifier is another session with a name that is never reused: [test](tests/nombre-unico.test.sh).
- **Waiting costs no tokens.** An agent registers a wait and ends its turn; a timer resumes it: [test](tests/espera-ci.test.py).
- **Memory is git and SQLite.** Notes are Markdown, search is BM25, secrets are rejected and a repeated lesson is counted: [tests](tests/cb/).
- **Failures became rules.** Each rule in the code carries the date of the failure that produced it: [the rules](docs/USAGE.md#rules-the-code-enforces).

## Limits

- It is built around [herdr](https://github.com/herdrdev/herdr), [Claude Code](https://claude.com/claude-code), GitHub and a systemd user session on Linux. Neither herdr nor Claude Code is mine.
- `herdr-agente` starts Claude Code with `--dangerously-skip-permissions`. Use it only where you accept that.
- The merge queue, the quota meter and parts of the memory are [not published](docs/USAGE.md#what-is-not-here).
- Names, comments and messages are in Spanish: [glossary](docs/USAGE.md#the-fleet-speaks-spanish).

## How it works

```text
brief ──▶ herdr-agente ──▶ agent in its own pane ──▶ pull request
                                                          │
                  vigia-pr, every 10 minutes              ▼
                  red CI or conflict       → start a fixer
                  changes requested        → start a fixer
                  green CI, no verdict     → start a verifier
                  a living owner           → leave it alone
```

The decisions are bash, Python, SQLite, `gh` and `jq`. [Scripts and setup](docs/USAGE.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## License

[MIT](LICENSE).
