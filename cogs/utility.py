import discord
from discord import app_commands
from discord.ext import commands


class Utility(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="ping", description="Check bot latency")
    async def ping(self, interaction: discord.Interaction):
        await interaction.response.send_message(f"Pong! {round(self.bot.latency * 1000)}ms")

    @app_commands.command(name="serverinfo", description="Show server info")
    @app_commands.guild_only()
    async def serverinfo(self, interaction: discord.Interaction):
        g = interaction.guild
        e = discord.Embed(title=g.name, color=discord.Color.blurple())
        e.add_field(name="Members", value=g.member_count)
        e.add_field(name="Channels", value=len(g.channels))
        e.add_field(name="Roles", value=len(g.roles))
        e.add_field(name="Created", value=discord.utils.format_dt(g.created_at, "D"))
        if g.icon:
            e.set_thumbnail(url=g.icon.url)
        await interaction.response.send_message(embed=e)

    @app_commands.command(name="userinfo", description="Show info about a user")
    @app_commands.guild_only()
    async def userinfo(self, interaction: discord.Interaction, member: discord.Member):
        e = discord.Embed(title=str(member), color=member.color)
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="ID", value=member.id)
        e.add_field(name="Account created", value=discord.utils.format_dt(member.created_at, "R"))
        e.add_field(name="Joined server", value=discord.utils.format_dt(member.joined_at, "R"))
        roles = [r.mention for r in member.roles[1:]]
        e.add_field(name="Roles", value=" ".join(roles) or "None", inline=False)
        await interaction.response.send_message(embed=e)


async def setup(bot):
    await bot.add_cog(Utility(bot))
