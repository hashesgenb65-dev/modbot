# Hashes Mod

A Discord moderation and security bot built with discord.py. Slash commands, a clean cog layout, and safety checks that stop moderators from acting above their own role.

> This repository is a public sample of my work. Want a bot like this built for your server? See [Contact](#contact).

## Features

### Moderation
- `/kick`, `/ban`, `/unban`, `/timeout`, `/untimeout`, `/purge`
- `/warn`, `/warnings`, `/delwarn`, `/clearwarnings`: warnings stored in SQLite, with an automatic timeout after a set number of warnings
- **Role hierarchy protection**: nobody can act on themselves, the bot, the server owner, or anyone whose top role is equal to or above theirs
- Permission checks on every command, enforced in code and hidden from members who lack the permission
- Members get a DM with the reason before a kick or ban
- Every action posts an embed to your mod-log channel and records the reason in Discord's audit log
- Timeouts accept friendly durations like `30s`, `10m`, `2h`, `1d` (max 28 days)

### Security
- **Secret leak detection**: flags Discord bot tokens, GitHub tokens, AWS keys, Google API keys, private key blocks, and generic `password = "..."` style secrets
- Flags risky attachments (`.exe`, `.bat`, `.ps1`, `.jar`, `.apk` and more)
- Alerts never repeat the leaked secret back into chat
- Optional auto-delete of messages that contain a leaked secret
- `/audit` (admins only) reviews your server settings: verification level, content filter, 2FA requirement, dangerous `@everyone` permissions, roles with Administrator, overly powerful roles, webhooks, and other bots with Administrator

### Owner tools
- `!sync` and `!reload <cog>` for the bot owner only

## Setup

1. Create an application at the [Discord Developer Portal](https://discord.com/developers/applications), open the **Bot** tab, copy the token, and turn on **Server Members Intent** and **Message Content Intent**.
2. Clone the repo and install dependencies (Python 3.10+):
   ```
   pip install -r requirements.txt
   ```
3. Create a `.env` file next to `bot.py`:
   ```
   DISCORD_TOKEN=your_token_here
   ```
4. Edit `config.json` with your channel IDs:
   - `mod_log_channel_id`: where moderation actions are logged
   - `mod_alert_channel_id`: where security alerts are sent
   - `delete_leaked_secrets` (optional, `true` or `false`): delete messages that contain a leaked secret
   - `warn_timeout_threshold` (optional, default `3`): warnings before an automatic timeout, `0` to disable
   - `warn_timeout_minutes` (optional, default `60`): length of that timeout
5. Invite the bot with the `bot` and `applications.commands` scopes and these permissions: View Channels, Send Messages, Embed Links, Manage Messages, Kick Members, Ban Members, Moderate Members, Manage Webhooks.
6. Drag the bot's role above the roles it should moderate, then run:
   ```
   python3 bot.py
   ```
7. In your server, send `!sync` once as the bot owner.

## Tests

```
pip install -r requirements-dev.txt
pytest
```

## Contact

Need a custom Discord bot, a moderation setup, or a FiveM script? I take commissions.

- Email: hashesgenb65@gmail.com
- Discord: hashes00
- More of my work: [hashes-fivem-scripts](https://github.com/hashesgenb65-dev/hashes-fivem-scripts)

## License

Copyright (c) 2026 hashes. All rights reserved. This code is published for viewing and evaluation only. See [LICENSE](LICENSE).
