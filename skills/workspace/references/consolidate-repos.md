[← References](INDEX.md)

# Consolidating existing repositories into a workspace

**The answer:** bare `mv` of an active repository silently breaks five things: git linked worktrees, Python `.venv` shebangs, running containers/supervisors (`launchd`/`systemd`/Docker bind mounts), agent auto-memory paths, and hardcoded paths in scripts or extensions. Run this sequence instead, from a shell **outside** the folders being moved.

## Preflight → move → repair → verify

| # | Phase | Check / command | Why |
|---|---|---|---|
| 1 | **Preflight (read-only)** | Confirm same filesystem (`stat -f %d` on macOS, `stat -c %d` on Linux), destination free, and no open shells/editors inside source dirs (`lsof +D <old>` or cwd scan) | Cross-disk moves copy gigabytes slowly; open shells keep writing to old inodes |
| 2 | **Snapshot state** | Record `git -C <old> worktree list > worktrees-before.txt`, `git -C <old> status --porcelain > status-before.txt`, DB backup if local prod runs there, and live health output | Gives an exact before/after baseline and rollback map |
| 3 | **Stop runtimes first** | Stop `docker compose down` (without `-v`), `launchctl bootout` / `systemctl --user stop`, background workers and dev servers; confirm ports are free (`lsof -nP -iTCP:<port> -sTCP:LISTEN`) | Moving a folder under a live bind mount or supervisor wedges the mount or respawns from a missing path |
| 4 | **Move folders** | `mv <old-repo> <workspace>/<new-name>` | Same-disk `mv` is an atomic rename and preserves uncommitted files |
| 5 | **Repair git worktrees** | `git -C <workspace>/<repo> worktree repair <each-worktree-path>` then assert `! git -C <workspace>/<repo> worktree list --porcelain \| grep -q '^prunable'` | Both internal (`.claude/worktrees/*`) and external worktrees store absolute back-pointers to `.git` |
| 6 | **Rebuild virtualenvs** | Move `.venv` aside to `.venv.pre-move` (kept until verified) and run `uv sync --frozen` / `poetry install` / `python3 -m venv .venv` | Python console-script shebangs hardcode the old absolute directory |
| 7 | **Re-point supervisors, IDEs & memory** | Update `launchd` plists / `systemd` units, unpacked browser extensions, IDE/T3 project paths, and copy agent memory (`~/.claude/projects/<encoded-old>/memory/` → `<encoded-new>`) updating old paths inside | Prevents background daemons failing at reboot or sessions losing prior memory |
| 8 | **Scaffold & audit workspace** | `100x workspace init <workspace>` then `100x workspace check <workspace>` | Ensures `.gitignore` covers moved repos before any `git add` in `<workspace>` |
| 9 | **Grep for leftover old paths** | `! grep -rIl --exclude-dir={.git,.venv,node_modules,dist,build,logs} '<old-path>' <workspace>` | Catches stale wrapper scripts, `.env` paths and docs |

## Rollback contract

Keep `.venv.pre-move`, plist backups and `worktrees-before.txt` until step 9 passes and every service health check matches step 2's snapshot. If any step fails:

1. Stop any process started from the new path.
2. `mv <workspace>/<repo> <old-repo>` and restore `.venv.pre-move` → `.venv`.
3. Restore supervisor config and run `git -C <old-repo> worktree repair` using `worktrees-before.txt`.
4. Restart the service and re-verify health against the step 2 baseline.
