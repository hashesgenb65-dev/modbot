import logging
import re
import datetime
import discord
from discord import app_commands
from discord.ext import commands

DUR_RE = re.compile(r"^(\d+)([smhd])$", re.I)
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
MAX_TIMEOUT = datetime.timedelta(days=28)


def parse_duration(text: str):
    m = DUR_RE.match(text.strip())
    if not m:
        return None
    td = datetime.timedelta(seconds=int(m.group(1)) * UNITS[m.group(2).lower()])
    return td if datetime.timedelta(seconds=1) <= td <= MAX_TIMEOUT else None


def hierarchy_problem(interaction: discord.Interaction, target: discord.Member):
    g = interaction.guild
    if target.id == interaction.user.id:
        return "You can't do that to yourself."
    if target.id == g.me.id:
        return "I won't do that to myself."
    if target.id == g.owner_id:
        return "You can't act on the server owner."
    if interaction.user.id != g.owner_id and target.top_role >= interaction.user.top_role:
        return "Their top role is equal to or higher than yours."
    if target.top_role >= g.me.top_role:
        return "My role is below theirs. Move my role higher in Server Settings > Roles."
    return None


def audit_reason(user, reason):
    """Discord caps audit log reasons at 512 characters."""
    return f"{user}: {reason or 'no reason given'}"[:500]


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def log(self, guild, action, moderator, target, reason, color=discord.Color.red(), extra=None):
        cid = self.bot.config.get("mod_log_channel_id") or self.bot.config.get("mod_alert_channel_id")
        ch = guild.get_channel(cid) if cid else None
        if not ch:
            return
        e = discord.Embed(title=action, color=color, timestamp=discord.utils.utcnow())
        e.add_field(name="Moderator", value=f"{moderator.mention} (`{moderator.id}`)")
        e.add_field(name="Target", value=f"{target.mention} (`{target.id}`)" if hasattr(target, "mention") else str(target))
        if extra:
            e.add_field(name="Details", value=extra, inline=False)
        e.add_field(name="Reason", value=reason or "No reason given", inline=False)
        await ch.send(embed=e)

    async def dm(self, member, text):
        try:
            await member.send(text)
        except (discord.Forbidden, discord.HTTPException):
            pass

    @app_commands.command(name="kick", description="Kick a member")
    @app_commands.guild_only()
    @app_commands.default_permissions(kick_members=True)
    @app_commands.checks.has_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str = None):
        problem = hierarchy_problem(interaction, member)
        if problem:
            return await interaction.response.send_message(problem, ephemeral=True)
        await self.dm(member, f"You were kicked from **{interaction.guild.name}**. Reason: {reason or 'none given'}")
        await member.kick(reason=audit_reason(interaction.user, reason))
        await interaction.response.send_message(f"Kicked {member}.", ephemeral=True)
        await self.log(interaction.guild, "Member kicked", interaction.user, member, reason, discord.Color.orange())

    @app_commands.command(name="ban", description="Ban a member")
    @app_commands.guild_only()
    @app_commands.default_permissions(ban_members=True)
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, member: discord.Member, reason: str = None,
                  delete_days: app_commands.Range[int, 0, 7] = 0):
        problem = hierarchy_problem(interaction, member)
        if problem:
            return await interaction.response.send_message(problem, ephemeral=True)
        await self.dm(member, f"You were banned from **{interaction.guild.name}**. Reason: {reason or 'none given'}")
        await member.ban(reason=audit_reason(interaction.user, reason), delete_message_seconds=delete_days * 86400)
        await interaction.response.send_message(f"Banned {member}.", ephemeral=True)
        await self.log(interaction.guild, "Member banned", interaction.user, member, reason,
                       extra=f"Deleted {delete_days} day(s) of messages")

    @app_commands.command(name="unban", description="Unban a user by ID")
    @app_commands.guild_only()
    @app_commands.default_permissions(ban_members=True)
    @app_commands.checks.has_permissions(ban_members=True)
    async def unban(self, interaction: discord.Interaction, user_id: str, reason: str = None):
        if not user_id.isdigit():
            return await interaction.response.send_message("Give a numeric user ID.", ephemeral=True)
        try:
            user = await self.bot.fetch_user(int(user_id))
            await interaction.guild.unban(user, reason=audit_reason(interaction.user, reason))
        except discord.NotFound:
            return await interaction.response.send_message("That user isn't banned (or doesn't exist).", ephemeral=True)
        await interaction.response.send_message(f"Unbanned {user}.", ephemeral=True)
        await self.log(interaction.guild, "Member unbanned", interaction.user, user, reason, discord.Color.green())

    @app_commands.command(name="timeout", description="Timeout a member (e.g. 10m, 2h, 1d, max 28d)")
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.checks.has_permissions(moderate_members=True)
    async def timeout(self, interaction: discord.Interaction, member: discord.Member, duration: str, reason: str = None):
        problem = hierarchy_problem(interaction, member)
        if problem:
            return await interaction.response.send_message(problem, ephemeral=True)
        td = parse_duration(duration)
        if not td:
            return await interaction.response.send_message("Use a duration like `30s`, `10m`, `2h`, `1d` (max 28d).", ephemeral=True)
        await member.timeout(td, reason=audit_reason(interaction.user, reason))
        await interaction.response.send_message(f"Timed out {member} for {duration}.", ephemeral=True)
        await self.log(interaction.guild, "Member timed out", interaction.user, member, reason,
                       discord.Color.orange(), extra=f"Duration: {duration}")

    @app_commands.command(name="untimeout", description="Remove a member's timeout")
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.checks.has_permissions(moderate_members=True)
    async def untimeout(self, interaction: discord.Interaction, member: discord.Member, reason: str = None):
        problem = hierarchy_problem(interaction, member)
        if problem:
            return await interaction.response.send_message(problem, ephemeral=True)
        await member.timeout(None, reason=audit_reason(interaction.user, reason))
        await interaction.response.send_message(f"Removed timeout from {member}.", ephemeral=True)
        await self.log(interaction.guild, "Timeout removed", interaction.user, member, reason, discord.Color.green())

    @app_commands.command(name="purge", description="Delete recent messages in this channel")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.checks.has_permissions(manage_messages=True)
    async def purge(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100],
                    member: discord.Member = None):
        await interaction.response.defer(ephemeral=True)
        check = (lambda m: m.author.id == member.id) if member else None
        deleted = await interaction.channel.purge(limit=amount, check=check)
        await interaction.followup.send(f"Deleted {len(deleted)} message(s).", ephemeral=True)
        await self.log(interaction.guild, "Messages purged", interaction.user, interaction.user, None,
                       discord.Color.blurple(),
                       extra=f"{len(deleted)} in {interaction.channel.mention}" + (f" from {member}" if member else ""))

    async def cog_app_command_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            msg = "You don't have permission to use that."
        elif isinstance(error, app_commands.BotMissingPermissions):
            msg = "I'm missing permissions for that."
        elif isinstance(getattr(error, "original", None), discord.Forbidden):
            msg = "Discord blocked that action. Check my role position and permissions."
        else:
            logging.getLogger("modbot").error("moderation error", exc_info=error)
            msg = "Something went wrong. Check the bot's console."
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Moderation(bot))
