# BTIDE

A tmux workspace for Neovim, [Spore](https://github.com/VBenevides/spore), lazygit, a terminal, and Ranger. Each application has its own tab; only Neovim starts immediately.

## Install

Supported platforms: Linux x86_64 and aarch64, including WSL. Requires GNU Make, Bash, and Python 3.10+. Run as your normal user, not root.

### Install with curl

Requires curl, Git, GNU Make, Bash, and Python 3.10+ already installed:

```sh
curl -fsSL https://raw.githubusercontent.com/VBenevides/btide/main/get.sh | sh
```

Include Kitty and Ranger image previews:

```sh
curl -fsSL https://raw.githubusercontent.com/VBenevides/btide/main/get.sh | sh -s -- --include kitty
```

This clones into a temporary directory, runs `make install`, and removes the checkout on success or failure. It installs copies of the launcher and configuration. Installed tools and configuration remain; failed installations are not rolled back. Review remote scripts before executing them.

Run `btide --update` to reinstall from upstream `main` only when its `VERSION` is newer than the installed version. Versions use numeric `MAJOR.MINOR.PATCH` ordering; equal or newer local versions skip installation. Git, GNU Make, Bash, and Python 3.10+ are required. The remote checkout is temporary; updates run `make install`. Your original checkout is not modified. Existing configuration is backed up and previously enabled Kitty support is retained. Failed installations are reported, not rolled back; the previous version is restored so the update can be retried.

Rerun the curl command to reinstall regardless of version (existing configuration is backed up). Other installer options can follow `sh -s --`, such as `--check` for offline verification of an existing installation after fetching the checkout.

### Install from a Git checkout

```bash
git clone https://github.com/VBenevides/btide.git ~/Projects/BTIDE
cd ~/Projects/BTIDE
make install
```

The installer copies the launcher and configuration, so you can delete the checkout afterwards. To apply local changes, run `make install` again from the checkout. Both local and remote installs run the full installer, including dependency checks and editor provisioning. Pass installer options with `INSTALL_ARGS`; the underlying `./install.sh` remains supported.

`make install INSTALL_ARGS=--version` prints `VERSION` without installing anything.

The installer puts an executable `btide` at `~/.local/bin/btide` and configuration under `~/.config/btide/`. It does not replace your normal `~/.tmux.conf`, `~/.config/nvim`, or Kitty configuration. It does not modify shell startup files or your login shell. BTIDE uses your default shell without installing shell frameworks or extensions.

Kitty and Ranger image previews are opt-in:

```bash
make install INSTALL_ARGS="--include kitty"
```

Ensure `~/.local/bin` is already on your PATH, or invoke `~/.local/bin/btide` directly. The executable works from Bash, zsh, Fish, and other shells without sourcing a script.

### Existing installations and backups

Installation replaces BTIDE's active configuration and the launcher. Each existing destination is first renamed beside the original as `old_name.ext.TIMESTAMP.bak`, for example:

```text
~/.config/btide/tmux.conf.1792151943108503224.bak
~/.local/bin/btide.1792151943115442652.bak
```

Timestamps use nanoseconds; existing backup names are never reused. Symlinks are backed up as symlinks, without changing their referents. This also applies when a previously installed configuration link already matches. No backup flag is required; `--backup-existing` remains accepted for compatibility.

Symlinked installation parent directories are refused. Runtime replacements are staged and verified before the previous installation is backed up. Unchanged verified runtime downloads can be reused.

```bash
make install INSTALL_ARGS=--config-only  # Deploy configuration and launcher without downloads
make install INSTALL_ARGS=--check        # Verify installed tools, editor artifacts, and configuration
```

Old installations may have links at `~/.tmux.conf` or `~/.config/nvim`. These are not automatically removed or restored; review their backups if you want to restore your previous configuration. Old shell-function installations are not automatically removed from startup files either. In Bash/zsh, `unset -f btide btide_reload btide_close` clears functions that could shadow the executable.

### Dependencies

Every full installation installs missing system prerequisites using apt, dnf, or pacman, with sudo for package installation only. No `--install-deps` flag is needed; it remains accepted for compatibility. Dependencies include terminal/editor tools, compilers, build libraries, and Python with venv/ensurepip. Neither zsh nor Fish is required. `--include kitty` additionally installs Kitty, fontconfig, Pillow, and the bundled font. Previously enabled Kitty support is retained on reinstall. Installation failures stop the installer; missing dependencies are not silently skipped.

Full bootstrap resolves stable upstream releases for Go, Node.js, Neovim, tmux, and lazygit. Distribution tools at least as new as the current release are reused where supported; otherwise managed runtimes are installed under `~/.local/share/btide/` and linked into `~/.local/bin`. Release downloads use upstream SHA-256 checksums. Minimum versions are recorded in `versions.json`.

Full bootstrap also updates BTIDE's LazyVim plugins, configured Mason tools, and Tree-sitter parsers and initializes Ranger's text-preview script. Disabled BTIDE Neovim configurations are not provisioned. Plugin and toolchain receipts are checked before reporting success. Failed downloads, builds, and verification remain errors. `--check` is offline and does not repair or install anything. `--config-only` deploys links without installing dependencies or downloading tools.

Full bootstrap installs [Ouro](https://github.com/VBenevides/Ouro) and [Spore](https://github.com/VBenevides/spore). Ouro is built from a temporary clone that is deleted afterwards, and its skill is saved to `~/.spore/skills/ouro-quality/SKILL.md`. Spore uses its upstream `curl ... get_spore.sh | bash` installer. Ouro is built with Go and installed to `~/.local/bin/ouro`; it is skipped when `ouro version` equals the `VERSION` on the remote `main` branch.

Spore is skipped when `~/.local/bin/spore` or `~/.spore/bin/spore` already exists. Spore keeps its state in `~/.spore`; BTIDE does not redirect it into `~/.config/btide`.

## Installed paths

| Repository source | Destination |
| --- | --- |
| `config/btide.sh` | `~/.local/bin/btide` executable copy |
| `config/nvim/` | `~/.config/btide/nvim.conf` directory copy |
| `config/tmux/tmux.conf` | `~/.config/btide/tmux.conf` copy |
| `config/lazygit.yml` | `~/.config/btide/lazygit.yml` copy |
| `config/kitty/kitty.conf` | `~/.config/btide/kitty.conf` copy, only with `--include kitty` |
| `config/misc/MesloLGSNerdFontMono-Regular.ttf` | `~/.local/share/fonts/btide/`, only with `--include kitty` |

Every install copies files. `--copy-config` is still accepted and has no effect. `~/.config/btide/config.yml` holds your settings; BTIDE creates it on first launch and never overwrites it.

Edit the installed copies, then run `update-project.py` to capture them, or edit the checkout and run `make install` again. Runtime, editor cache, and integrity receipts stay machine-local. BTIDE Neovim uses `NVIM_APPNAME=btide/nvim.conf`, keeping its data, cache, and state separate from normal Neovim.

### Settings

All user-facing settings live in one file, created on first launch:

```yaml
# BTIDE settings, applied on the next launch.
# One "key: value" per line; blank lines and # comments are ignored.
open_separate_window: false
llm_command: spore
tmux_config: true
nvim_config: true
```

| Setting | Default | Effect |
| --- | --- | --- |
| `open_separate_window` | `false` | Open BTIDE in its own Kitty window in graphical sessions (needs `--include kitty`) |
| `llm_command` | `spore` | Command the LLM tab runs |
| `tmux_config` | `true` | Load `~/.config/btide/tmux.conf`; `false` loads `~/.tmux.conf` instead |
| `nvim_config` | `true` | Use the bundled Neovim configuration; `false` uses `~/.config/nvim` |

On/off keys accept `true` or `false` and may carry a trailing comment. `llm_command` takes the rest of the line verbatim, so a `#` in it belongs to the command. Values are trimmed. Unknown keys, duplicates, and invalid values stop the launch instead of being ignored, and the file itself is never rewritten.

- `tmux_config: false` loads `~/.tmux.conf` on the next server start.
- `nvim_config: false` makes the next managed Neovim launch use `~/.config/nvim`.
- Reinstallation skips disabled configurations instead of recreating them, and `--check` accepts the result.

Older versions disabled a configuration by renaming it to `*.nouse`. Those choices are migrated into `config.yml` by the next installation, and the renamed files can then be deleted.

BTIDE uses its own tmux server (`tmux -L btide`), leaving ordinary tmux sessions alone. tmux reads its startup configuration only when the server starts. To change configuration sources, save your work, then run `btide kill-server`. This command stops **all BTIDE sessions and their running applications**, including sessions for other projects. The next `btide` launch loads the current configuration. Disabling the tmux config also disables its styling and extra bindings; the launcher still installs its managed-tab bindings.

## Launch and shortcuts

```bash
cd /path/to/project
btide
```

| Shortcut | Tab | Startup |
| --- | --- | --- |
| Alt+1 | Code: Neovim only, explorer closed | Immediate |
| Alt+2 | LLM | First selection |
| Alt+3 | Git: lazygit | First selection |
| Alt+4 | Shell: user's default (`$SHELL`, or `/bin/sh` if unset) | First selection |
| Alt+5 | Ranger | First selection |

The LLM tab runs `llm_command`, which defaults to `spore`. Set it to any shell command, for example:

```yaml
llm_command: claude --model sonnet
```

Commands run with `/bin/sh` in the project directory and support arguments and shell quoting. Only put trusted commands in this setting. Restart the LLM pane with prefix + `x` after a change. Successful exits restart the custom command; failures stay visible until you restart the pane. An empty `llm_command`, or an unparseable settings file, stops the launch. Custom commands never install Spore automatically. The older `~/.config/btide/config/llm-command` file is read only when `llm_command` is absent; move that value into `config.yml` when convenient.

With the default `spore` command, BTIDE checks executable paths in order:

1. `~/.local/bin/spore`
2. `~/.spore/bin/spore`
3. If neither exists, download and run `https://raw.githubusercontent.com/VBenevides/spore/main/scripts/get_spore.sh` with `bash`, then check both paths again.

The download must succeed before execution. Installation failures remain visible in the LLM pane; restart it with prefix + `x` to retry explicitly. Review the upstream installer before first use.

Managed applications restart when they exit. The configured tmux prefix is Ctrl+b, which shows hints and enters prefix mode. Prefix + `x` restarts the current pane, `d` detaches, and `X` confirms closing the whole session. Alt+g and Alt+s open temporary lazygit and shell popups; Alt+z zooms a pane.

In the LLM tab, Alt+Left, Alt+Right, Alt+h, and Alt+l reach the harness for interaction navigation. In other tabs, these shortcuts select panes, and the status line says so when there is no pane in that direction. BTIDE starts every tab with a single pane, so split first with prefix + `%` (side by side) or prefix + `"` (stacked) before pane navigation does anything.

On WSL, Windows Terminal keeps Alt+arrows for its own panes by default. Use Alt+h and Alt+l there, or remove the Alt+arrow bindings from Windows Terminal's settings.

```bash
btide --reload  # Inside tmux: restore missing tabs without restarting live applications
btide --close   # Inside tmux: destroy the current session
btide kill-server  # Stop all BTIDE sessions; load current config on the next launch
btide --help
```

Existing sessions keep their running layout. BTIDE renames an existing PiG tab to LLM on the next launch or `--reload` without restarting its application. Start a fresh session to apply other layout changes or to use the configurable command in an older pane. Project session names derive from the sanitized directory basename, so projects with the same basename share a session.

By default BTIDE attaches in the current terminal. Set `open_separate_window: true` in `~/.config/btide/config.yml` (see [Settings](#settings)) to open a separate Kitty window in graphical sessions. Inside the BTIDE tmux server, BTIDE switches sessions instead. From another tmux server, it attaches to BTIDE's separate server. Headless sessions attach in the current terminal.

Ranger image previews are disabled by default, even if your personal Ranger config enables them. `--include kitty` enables them; they need a Kitty-compatible terminal and tmux 3.3+ passthrough. Ordinary browsing supports tmux 3.2a. Optional PDF/archive/media preview helpers are not installed.

## Neovim

Neo-tree stays closed on startup. Use `Space e` to toggle the explorer panel. Inside Neo-tree, `Space ]` expands the selected folder. `Space [` collapses it, or moves to its parent if it is already collapsed. Dotfiles and Git-ignored files are initially visible; `H` toggles them. `Space r` in Neo-tree navigates an idle managed Ranger pane in tab 5; start Ranger once with Alt+5 first.

Middle-click (M3) a Neovim buffer tab to close that buffer. Unsaved changes use the normal save/discard/cancel prompt.

Included language servers: `bashls`, `gopls`, `jsonls`, `lua_ls`, `marksman`, `pyright`, and `ruff`. Go and Python debugging use Delve and debugpy. Formatters and other tools are listed in `config/nvim-tools.json`. Inspect them with `:Lazy`, `:Mason`, `:LspInfo`, and `:ConformInfo`; add extras with `:LazyExtras`.

Ctrl+a in normal mode copies the entire buffer to the system clipboard using `:%y+`. Ctrl+f searches the current buffer; Ctrl+h opens a whole-buffer substitution with confirmation.

The `d` operator discards deleted text in normal and visual modes, including `dd` for a line. It leaves the clipboard and yank registers unchanged. Use `y` or `"+y` to copy text before deletion.

Ctrl+Shift+f opens project-wide find. Ctrl+Shift+h opens project-wide replace through Grug Far, without a file-type restriction. Both shortcuts work in normal and insert modes.

In Grug Far, enter the search and replacement text. Review the matches before you press `\r` to replace them. These shortcuts require a terminal that sends distinct Ctrl+Shift key sequences. The bundled Kitty configuration provides these sequences. See `config/nvim/README.md` for explorer actions.

### Git diffs and hunk actions

In normal mode (the leader key is Space):

| Shortcut | Action |
| --- | --- |
| `Space gd` | Compare the current tracked file against HEAD in vertical splits |
| `Space gD` | Turn off diff mode; close the old-version split with `:q` |
| `Space gp` | Preview the hunk under the cursor |
| `Space gr` | Discard the current unstaged hunk after confirmation |

Edit the working-file split, not the Git snapshot; save with `:w`. Use `Ctrl+w h/l` or click to switch splits, and `[c` / `]c` to navigate changes. In the working-file pane, `do` restores the hunk from the old version immediately (`u` undoes it). The comparison includes staged changes, but hunk preview/discard uses the index: staged changes are not discarded. These Git comparisons require a tracked file and an existing commit.

### Lazygit

BTIDE's Git tab and Alt+g popup use `~/.config/btide/lazygit.yml`, without changing your personal lazygit configuration.

1. Select an existing, modified tracked file and press `D` to open a side-by-side Neovim diff against HEAD. The left pane is a temporary old version; edit only the right (working-file) pane. Click a changed block and use `do` to restore its old version (`u` undoes it). Save with `:w`, then `:qa` to return to lazygit. This also shows staged changes but does not stage your edits.
2. For hunk actions inside lazygit, select a file and press Enter to focus its diff. Click a hunk or use `h` / `l` to navigate; `a` toggles hunk/line selection. Space stages or unstages the selection. `d` discards an unstaged selection with confirmation (on staged changes it unstages instead).
3. Press `e` on a diff line to open that location in BTIDE's Neovim. Save and quit to return. Text editing is in Neovim, not directly in lazygit's diff pane.

Untracked files have no HEAD version: use `e` rather than `D`. The `D` comparison is for working files, not directory or historical commit selections. See upstream [lazygit keybindings](https://github.com/jesseduffield/lazygit/blob/master/docs/keybindings/Keybindings_en.md) for more actions.

## Capture local configuration

```bash
./update-project.py --dry-run
./update-project.py
```

Use `--home /path/to/home` for another home directory. The command copies mapped configuration and launcher changes back to the checkout, skipping unchanged content and common private/runtime paths. Symlinked source parents and nested configuration links are rejected. Independent valid changes still proceed if another item fails; failures return a nonzero status. Review the diff before distributing changes.

## Disk use

```bash
btide --size           # Disk use of BTIDE data, cache and state per component
btide --prune          # Delete old backups and files left by other versions
btide --prune --dry-run
```

`--prune` keeps only the newest backup of each path and deletes any backup older than 7 days. It also deletes entries in `~/.local/share/btide` that the current version does not use, but it keeps any entry that a shell startup file refers to. Every `btide` launch runs the same pruning quietly in the background. It skips itself while an installation runs and writes any errors to `~/.cache/btide/prune.log`. A full install also prunes backups when it finishes.

`./uninstall.sh --purge` also deletes `~/.local/share/btide`, `~/.cache/btide` and `~/.local/state/btide`. Configuration and other tools in `~/.local/bin` stay.

## Uninstall

```bash
./uninstall.sh
```

This removes `~/.local/bin/btide` when it is a link to this checkout or an identical copy of `config/btide.sh`. Backups, tools, configuration, private data, shell startup files, and running tmux sessions are retained. Repeating uninstall is safe. Foreign launcher files or links and symlinked launcher parent directories are refused.

## Validation

```bash
python3 -m unittest discover -s tests -v
bash -n bootstrap.sh install.sh uninstall.sh config/btide.sh
shellcheck -S warning config/btide.sh
```

Tests use isolated homes and mocked downloads; tmux/editor integration tests run when prerequisites are available. Full network provisioning, real distribution package transactions, authenticated Spore sessions, and aarch64 execution require separate validation.

## License

[MIT](LICENSE). Third-party components retain their licenses; see [THIRD-PARTY-NOTICE.md](THIRD-PARTY-NOTICE.md).
