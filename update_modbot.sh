#!/usr/bin/env bash
# Run from inside the modbot folder:  bash update_modbot.sh
set -e

if [ ! -f bot.py ] || [ ! -d cogs ]; then
  echo "Run this from inside the modbot folder (bot.py and cogs/ must be here)."
  exit 1
fi

# 1. back up the old bot.py (moved, not deleted)
mkdir -p .backup
mv bot.py ".backup/bot.py.$(date +%Y%m%d-%H%M%S).bak"

# 2. new bot.py
cat > bot.py << 'EOF'
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

import discord
from discord.ext import commands
from dotenv import load_dotenv

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("modbot")

COGS = ["cogs.utility", "cogs.security", "cogs.moderation", "cogs.admin"]

intents = discord.Intents.default()
intents.members = True
intents.message_content = True  # drop this if you only use slash commands


class Bot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=commands.when_mentioned_or("!"),
            intents=intents,
        )
        self.config = json.loads((BASE / "config.json").read_text())

    async def setup_hook(self):
        for cog in COGS:
            await self.load_extension(cog)
            log.info("Loaded %s", cog)

    async def on_ready(self):
        log.info("Logged in as %s (%s)", self.user, self.user.id)

    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You don't have permission to do that.")
            return
        log.error("Error in command %s", ctx.command, exc_info=error)


async def main():
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token:
        log.error("No DISCORD_TOKEN found. Add DISCORD_TOKEN=... to .env")
        sys.exit(1)
    async with Bot() as bot:
        await bot.start(token)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Bot stopped.")
EOF

# 3. owner-only admin cog (sync slash commands, reload cogs)
cat > cogs/admin.py << 'EOF'
import logging

from discord.ext import commands

log = logging.getLogger("modbot")


class Admin(commands.Cog):
    """Owner-only maintenance commands."""

    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.is_owner()
    async def sync(self, ctx):
        """Sync slash commands with Discord."""
        synced = await self.bot.tree.sync()
        await ctx.send(f"Synced {len(synced)} commands.")

    @commands.command()
    @commands.is_owner()
    async def reload(self, ctx, cog: str):
        """Reload a cog, e.g. !reload moderation"""
        try:
            await self.bot.reload_extension(f"cogs.{cog}")
        except Exception as exc:
            log.error("Reload failed for %s", cog, exc_info=exc)
            await ctx.send(f"Could not reload `{cog}`: {exc}")
            return
        await ctx.send(f"Reloaded `{cog}`.")


async def setup(bot):
    await bot.add_cog(Admin(bot))
EOF

# 4. .gitignore (adds only the missing lines)
touch .gitignore
for line in ".env" "__pycache__/" "*.pyc" ".venv/" ".backup/"; do
  grep -qxF "$line" .gitignore || echo "$line" >> .gitignore
done

# 5. clean compiled files
rm -f cogs/__init__.pyc
find . -name "__pycache__" -type d -prune -exec rm -rf {} +

# 6. syntax check
python3 -m py_compile bot.py cogs/admin.py && echo "Syntax OK"
find . -name "__pycache__" -type d -prune -exec rm -rf {} +

echo "Done. Old bot.py saved in .backup/. Start the bot, then run !sync once in Discord."
