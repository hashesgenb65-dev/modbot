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

COGS = ["cogs.utility", "cogs.security", "cogs.moderation", "cogs.admin", "cogs.warns"]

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
