# agent-fleet-kit

The launch, ownership, watchdog and wait scripts from a fleet of Claude Code agents that ships to production.

I run a fleet of Claude Code agents that builds and operates a security platform. It merged 3,630 pull requests in 82 days, and [my profile](https://github.com/pabloalvarez99) says how that was counted. The agents write the code. These scripts are part of the system they work inside: how an agent starts, who owns a pull request, and who picks it up when nobody does.

They are the scripts that run in production, with the product's repository and paths turned into configuration. Parts that depend on tools not published here were removed, and the header of each script says what it expects.

None of them asks a model anything. The decisions are made by bash, Python, `gh` and `jq`.

## What a round looks like

```
 brief ──▶ herdr-agente ──▶ an agent in its own pane ──▶ pull request
                                                             │
                                                             ▼
                     vigia-pr, every 10 minutes, for each open pull request
                     ┌─────────────────────────────────────────────────────┐
                     │ red CI, or a conflict with main  → start a fixer    │
                     │ a verdict that asked for changes → start a fixer    │
                     │ green CI and no verdict yet      → start a verifier │
                     │ someone alive already owns it    → leave it alone   │
                     └─────────────────────────────────────────────────────┘
```

The agent that wrote a change is never the one that approves it. A verifier is a different session, with its own name, and that name signs the verdict.

## The scripts

| Script | What it does |
| --- | --- |
| `herdr-agente` | Starts an agent in a new [herdr](https://github.com/herdrdev/herdr) pane: the brief, the model and effort its role calls for, and its own systemd scope. It never blocks. Under load the launch goes to a queue. |
| `herdr-pendientes` | Every two minutes it opens queued launches when load allows, verifiers first, two per round. It also stops the scope of an agent that is gone, with whatever that agent left running. |
| `carga-ok` | The load gate. It exits non-zero and prints the reason when load or temperature is past the point where the CI runners on the same machine resume. |
| `rol-de` | Maps an agent's name to a model and an effort level from one table. A role can also be a plain script, with no model at all. |
| `nombre-unico` | Gives a verifier a name that was never used before. |
| `pr-dueno` | The registry of who owns each pull request. |
| `vigia-pr` | The watchdog in the diagram. |
| `espera-ci` | Lets an agent end its turn while CI runs. A 60-second timer wakes the session when CI finishes, and resumes the same conversation only while its prompt cache is still warm. |
| `ci-state` | The authority on whether CI finished green on one exact head. Only the runs that can hold a merge count. |
| `foto-prs` | Writes the one-query snapshot of open pull requests that `espera-ci` reads. |
| `brief-lint` | Warns when a brief is long, repeats the rules every agent already gets, or has no pointer to a note. |

## Rules the code enforces

Each rule is in the code next to the date of the failure that produced it.

- **Every pull request has one owner.** `vigia-pr` starts at most one session per pull request, head and kind. It skips a pull request whose registered owner is still alive in herdr, even when the owner's name does not carry the number. `pr-dueno` refuses to replace an owner that is working, with exit code 3. It replaces one that is idle, done or gone.
- **A verifier's name is never reused.** On 2026-11-25 two panes verified the same head under the same name, and both signed. `nombre-unico` now hands out `-2`, `-3` under a lock, and `herdr-agente` tells each verifier which name to sign with.
- **A verdict is the first line of a comment.** `VERIFY APPROVED <sha>` and nothing else. On 2026-12-03 a comment that quoted "VERIFY CHANGES" in a sentence sent one pull request back to a fixer every three hours, and it never reached a verifier.
- **Launching never waits.** A launch used to wait up to 30 minutes for load to drop, with its caller blocked. If the caller died, the launch was lost. Now the launch becomes a file in a queue and the command returns at once.
- **The watchdog has a budget per round.** Without one it started about 20 sessions at once on 2026-11-25, and machine load reached 138. The default is two.
- **The same brief does not run twice.** A launch with the same brief and note as a working session aborts. Since 2026-12-06 the registry is written under `flock`. Two launches had shared one temp file, and a row was lost.
- **Agents wait on events, not on timers.** An agent that needs CI registers a wait with `espera-ci` and ends its turn, so the wait costs no tokens. The tick has no model. It acts on a result only after seeing it in two different snapshots, and then it asks `ci-state`, which reads the Actions runs of that exact head. The conversation resumes with `claude --resume` only if its last turn was less than 55 minutes ago and its context is at most 150,000 tokens. Otherwise a new session starts with the result in one line.
- **Quota is rationed by role.** Plug in a meter with `HERDR_CUOTA`. When the weekly quota would run out before its reset, only the orchestrator, production work, verifiers, P0 fixes and resumed sessions may start. Near the end, only the orchestrator and production work.
- **The role picks the model.** One table, and the first row that matches wins over whatever the launcher asked for.
- **A brief points to notes.** It has 25 lines at most. What every agent must know lives in one place, and `brief-lint` flags a brief that copies it.

## Try it without any agents

```bash
git clone https://github.com/pabloalvarez99/agent-fleet-kit && cd agent-fleet-kit
tests/run
```

The tests fake herdr, `gh`, the load average and the temperature sensor. They need bash, jq, git, util-linux and Python 3.

To see what the watchdog would do on a repository, without starting anything:

```bash
PATH=$PWD/bin:$PATH CARGA_OFF=1 FLOTA_REPO=pabloalvarez99/pharma-server FLOTA_CWD=$PWD bin/vigia-pr --seco
```

```
lanza verify-330-27baabd (Tu PR: #330 de pabloalvarez99/pharma-server, head 27baabd80f844487038e800908e793edcb15280b.)
lanza verify-272-835d251 (Tu PR: #272 de pabloalvarez99/pharma-server, head 835d251fbf35aa342106f5168308e2e0ca1e520d.)
lanza verify-270-ffdad6c (Tu PR: #270 de pabloalvarez99/pharma-server, head ffdad6cc50e8d88b13ff03fbfbc5d6eb987398e2.)
```

That run was on 2026-12-07. The repository had three open pull requests with green CI and no verdict, so each would get a verifier.

## Run it for real

You need Linux with a systemd user session, [herdr](https://github.com/herdrdev/herdr), [Claude Code](https://claude.com/claude-code), `gh` and `jq`.

1. Put `bin/` on your `PATH`.
2. Copy `conf/entorno.example` to `~/.config/flota/entorno` and set the repository and its checkout.
3. Copy `conf/roles.tsv.example` to `~/.config/herdr-agente/roles.tsv`.
4. Copy `systemd/*` to `~/.config/systemd/user/`, then run `systemctl --user enable --now vigia-pr.timer herdr-pendientes.timer espera-ci.timer`.

To start one agent by hand:

```bash
herdr-agente arregla-login ~/src/app briefs/arregla-pr.md --nota "Tu PR: #12 de acme/app, head 0a1b2c3."
```

`herdr-agente` starts Claude Code with `--dangerously-skip-permissions`, because nobody is watching the pane to answer a prompt. Use it only on a machine and on repositories where you accept that.

| Variable | Read by | Meaning |
| --- | --- | --- |
| `FLOTA_REPO` | `vigia-pr`, `espera-ci`, `foto-prs` | The repository to watch, as `owner/repo`. Required. |
| `FLOTA_CWD` | `vigia-pr`, `espera-ci` | The checkout where fixers and verifiers start. Required. |
| `FLOTA_BRIEFS` | `vigia-pr` | Folder with `arregla-pr.md` and `verify-pr.md`. Defaults to `briefs/`. |
| `FLOTA_REPO_WS`, `FLOTA_CWD_WS` | `vigia-pr` | An optional second repository. Its pull requests are written `ws#N`. |
| `FLOTA_INBOX` | `herdr-agente`, `herdr-pendientes` | The file where scripts leave one-line notices for whoever orchestrates. |
| `VIGIA_CUPO` | `vigia-pr` | Sessions started per round. Default 2. |
| `VIGIA_REINTENTO_MIN` | `vigia-pr` | Minutes before the same pull request, head and kind may be tried again. Default 180. |
| `VIGIA_POLITICA` | `vigia-pr` | A command that prints `POLICY #<pr> <sha8> …` lines, with `HOLD: <reason>` when a verdict does not count yet. |
| `VIGIA_EN_TREN` | `vigia-pr` | A command that prints the pull requests already in a merge queue. The watchdog leaves those alone. |
| `VIGIA_DIAGNOSTICOS` | `vigia-pr` | A folder with `<pr>.md` files. A diagnosis written there travels in the fixer's note. |
| `HERDR_CUOTA` | `herdr-agente` | A quota meter. `$HERDR_CUOTA --estado` prints one line with `estado=normal`, `frenar` or `parar`, and `reinicio=<time>`. |
| `HERDR_VERIF_CUPO` | `herdr-agente` | Verifiers that may work at once before a new one waits for load. Default 4. |
| `HERDR_SIN_COLA_REMOTO` | `herdr-agente` | A pattern for the git remote of the fleet's own tooling. Fixes to it skip the load queue. |
| `ESPERAS_DIR`, `ESPERAS_FOTO` | `espera-ci`, `foto-prs` | Where the waits and the snapshot live. Default `~/.local/state/esperas` and `~/.local/state/flota/foto-prs.json`. |
| `CI_STATE_NON_GATING_PATHS` | `ci-state` | Workflow files that never hold a merge, comma-separated. |
| `AGENTES_MAX`, `RESUME_C`, `CARGA_OFF` | `carga-ok` | A cap on working agents, the temperature limit in °C, and a switch that opens the gate. |

## What is not here

- The merge queue and its policy: risk tiers, two verifiers from different model families for high-risk changes, verdicts that carry over a pure rebase. `vigia-pr` has the two hooks it plugs into.
- The lane for heavy test runs, the verification skills and the memory CLI.
- The quota meter. The kit has only its contract.

`foto-prs` is the one script written for this kit. In the fleet that snapshot comes from a GitHub cache that every tool shares.

## The fleet speaks Spanish

The agents are briefed in Spanish, so names, comments and messages are Spanish too.

| Spanish | English |
| --- | --- |
| vigía | watchman |
| dueño | owner |
| arregla | fix |
| pendientes | pending launches |
| espera | wait |
| foto | snapshot |
| carga | load |
| cupo, cuota | budget, quota |
| frenar, parar | slow down, stop |
| nombre único | unique name |
| en seco | dry run |

## Credits and license

These scripts drive [herdr](https://github.com/herdrdev/herdr), a terminal multiplexer for coding agents, and [Claude Code](https://claude.com/claude-code). Neither is mine.

MIT. See [LICENSE](LICENSE).
