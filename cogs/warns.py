import asyncio
import datetime
import logging

import discord
from discord import app_commands
from discord.ext import commands

from cogs.moderation import audit_reason, hierarchy_problem
from warnings_store import WarningStore

log = logging.getLogger("modbot")
MAX_TIMEOUT_MINUTES = 28 * 24 * 60


class Warns(commands.Cog):
    """Warnings with an automatic timeout after a set number of strikes."""

    def __init__(self, bot):
        self.bot = bot
        self.store = WarningStore()

    @app_commands.command(name="warn", description="Warn a member")
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warn(self, interaction: discord.Interaction, member: discord.Member,
                   reason: app_commands.Range[str, 1, 400]):
        problem = hierarchy_problem(interaction, member)
        if problem:
            return await interaction.response.send_message(problem, ephemeral=True)
        await interaction.response.defer(ephemeral=True)

        count = await asyncio.to_thread(
            self.store.add, interaction.guild.id, member.id, interaction.user.id, reason
        )

        note = ""
        threshold = int(self.bot.config.get("warn_timeout_threshold", 3))
        minutes = min(int(self.bot.config.get("warn_timeout_minutes", 60)), MAX_TIMEOUT_MINUTES)
        if threshold > 0 and count % threshold == 0:
            try:
                await member.timeout(
                    datetime.timedelta(minutes=minutes),
                    reason=audit_reason(interaction.user, f"{count} warnings reached"),
                )
                note = f" They reached {count} warnings and were timed out for {minutes} minutes."
            except discord.HTTPException:
                note = " Auto-timeout failed. Check my permissions and role position."

        try:
            await member.send(f"You were warned in **{interaction.guild.name}**. Reason: {reason}")
        except (discord.Forbidden, discord.HTTPException):
            pass

        await interaction.followup.send(f"Warned {member} (warning #{count}).{note}", ephemeral=True)
        mod = self.bot.get_cog("Moderation")
        if mod:
            await mod.log(interaction.guild, "Member warned", interaction.user, member, reason,
                          discord.Color.yellow(), extra=f"Total warnings: {count}")

    @app_commands.command(name="warnings", description="List a member's warnings")
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warnings(self, interaction: discord.Interaction, member: discord.Member):
        rows = await asyncio.to_thread(self.store.list, interaction.guild.id, member.id)
        if not rows:
            return await interaction.response.send_message(f"{member} has no warnings.", ephemeral=True)

        lines = []
        for warning_id, moderator_id, reason, created in rows[:10]:
            short = reason if len(reason) <= 150 else reason[:147] + "..."
            lines.append(f"`#{warning_id}` {created[:10]} by <@{moderator_id}>: {short}")

        embed = discord.Embed(title=f"Warnings for {member}", description="\n".join(lines),
                              color=discord.Color.yellow())
        embed.set_footer(text=f"{len(rows)} total" + (", showing the latest 10" if len(rows) > 10 else ""))
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="delwarn", description="Delete one warning by its number")
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.checks.has_permissions(moderate_members=True)
    async def delwarn(self, interaction: discord.Interaction, warning_id: int):
        removed = await asyncio.to_thread(self.store.remove, interaction.guild.id, warning_id)
        msg = f"Deleted warning #{warning_id}." if removed else "No warning with that number in this server."
        await interaction.response.send_message(msg, ephemeral=True)

    @app_commands.command(name="clearwarnings", description="Delete all of a member's warnings")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.checks.has_permissions(manage_guild=True)
    async def clearwarnings(self, interaction: discord.Interaction, member: discord.Member):
        count = await asyncio.to_thread(self.store.clear, interaction.guild.id, member.id)
        await interaction.response.send_message(f"Cleared {count} warning(s) for {member}.", ephemeral=True)

    async def cog_app_command_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            msg = "You don't have permission to use that."
        else:
            log.error("warns error", exc_info=error)
            msg = "Something went wrong. Check the bot's console."
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Warns(bot))
