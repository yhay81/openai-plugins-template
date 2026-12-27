# Try a local session hook

This opt-in example is separate from every plugin package and the marketplace. It targets a manually installed Codex desktop plugin with a POSIX shell and `python3` on the host. Leave it out of public directory submissions. Cloud tasks cannot rely on locally installed hook scripts.

A trusted hook runs a command with local permissions. Read [the configuration](hooks.json) and [the script](session_start.py) before enabling it. This command adds a fixed reminder to model context on **every matching session** while the plugin is enabled, even when nobody requests Project Brief. It ignores event input, performs no project file operations and makes no network requests.

## Preview the output

From the repository root, run the script without installing anything.

```sh
python3 -I examples/hooks/session_start.py
```

Check the JSON for `hookEventName` set to `SessionStart` and a single `additionalContext` reminder about proposed dates. That text becomes developer context when the trusted hook runs.

## Test locally

1. Use an isolated local copy of this repository. Keep the test off any branch used for workspace sync.
2. In the copy, put `hooks.json` and `session_start.py` from this directory in `plugins/advanced-plugin/hooks/`. Codex discovers `hooks/hooks.json` automatically. If you specify `hooks` under `extensions["com.openai"]`, that setting replaces automatic discovery.
3. Increase the local plugin version, check the package and [install that copy manually](../../docs/authoring.md#try-an-example-locally). The quoted `PLUGIN_ROOT` points to the installed plugin directory. The working directory can be anywhere.
4. Review the installed command and script under **Settings > Hooks**. Trust the hook only if the host allows it and you accept its behavior. Start a fresh session. The matcher excludes resumed sessions.
5. Revoke trust and uninstall the test plugin after the trial. To remove the hook from a retained local copy, remove both files and any explicit hook entry, increase the version and reinstall.

See [OpenAI plugin packaging](https://developers.openai.com/plugins/build/plugins#bundled-mcp-servers-and-lifecycle-hooks) and [Codex hook events and trust](https://learn.chatgpt.com/docs/hooks#plugin-bundled-hooks).
