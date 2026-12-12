import logging

from discord.ext import commands

log = logging.getLogger("modbot")


class Admin(commands.Cog):
    """Owner-only maintenance commands."""

    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.is_owner()
    async def sync(self, ctx, scope: str = "guild"):
        """!sync = this server (instant), !sync global = all servers."""
        if scope == "global":
            synced = await self.bot.tree.sync()
            await ctx.send(f"Synced {len(synced)} commands globally.")
            return
        self.bot.tree.copy_global_to(guild=ctx.guild)
        synced = await self.bot.tree.sync(guild=ctx.guild)
        await ctx.send(f"Synced {len(synced)} commands to this server.")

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
