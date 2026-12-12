import re
import discord
from discord import app_commands
from discord.ext import commands

# Patterns for leaked secrets
SECRETS = {
    "Discord bot token": re.compile(r"[MNO][A-Za-z\d_-]{23,25}\.[\w-]{6}\.[\w-]{27,38}"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "Private key block": re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "Generic secret assign": re.compile(r"(?i)\b(api[_-]?key|secret|passwd|password|token)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"),
}

DANGEROUS_PERMS = [
    "administrator", "manage_guild", "manage_roles", "manage_channels",
    "manage_webhooks", "ban_members", "kick_members", "mention_everyone",
    "manage_messages", "moderate_members",
]
RISKY_FILES = (".exe", ".scr", ".bat", ".cmd", ".msi", ".jar", ".ps1", ".vbs", ".apk", ".lnk")


class Security(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def alert(self, guild, embed):
        cid = self.bot.config.get("mod_alert_channel_id")
        ch = guild.get_channel(cid) if cid else None
        if ch:
            await ch.send(embed=embed)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        findings = []
        secret_found = False
        for name, pat in SECRETS.items():
            if pat.search(message.content):
                findings.append(f"Possible **{name}** posted")
                secret_found = True
        for a in message.attachments:
            if a.filename.lower().endswith(RISKY_FILES):
                findings.append(f"Risky attachment: `{a.filename}`")

        if findings:
            e = discord.Embed(title="Security finding", color=discord.Color.red(),
                              timestamp=discord.utils.utcnow())
            e.add_field(name="User", value=f"{message.author.mention} (`{message.author.id}`)")
            e.add_field(name="Channel", value=message.channel.mention)
            e.add_field(name="Findings", value="\n".join(f"• {f}" for f in findings), inline=False)
            e.add_field(name="Jump", value=f"[Go to message]({message.jump_url})", inline=False)
            await self.alert(message.guild, e)  # message content is NOT echoed, to avoid re-leaking secrets
            if secret_found and self.bot.config.get("delete_leaked_secrets"):
                try:
                    await message.delete()
                except (discord.Forbidden, discord.NotFound):
                    pass

    @app_commands.command(name="audit", description="Audit server security settings (admins only)")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.checks.has_permissions(administrator=True)
    async def audit(self, interaction: discord.Interaction):
        g = interaction.guild
        issues = []

        if g.verification_level < discord.VerificationLevel.medium:
            issues.append(f"Verification level is **{g.verification_level.name}** (consider medium or higher)")
        if g.explicit_content_filter == discord.ContentFilter.disabled:
            issues.append("Explicit content filter is **disabled**")
        if g.mfa_level is discord.MFALevel.disabled:
            issues.append("2FA is **not required** for moderator actions")

        everyone = g.default_role.permissions
        for p in ("administrator", "mention_everyone", "manage_webhooks", "manage_roles", "manage_channels"):
            if getattr(everyone, p):
                issues.append(f"`@everyone` has **{p}**")

        for role in g.roles:
            if role.is_default() or role.managed:
                continue
            perms = [p for p in DANGEROUS_PERMS if getattr(role.permissions, p)]
            if "administrator" in perms:
                issues.append(f"Role {role.mention} has **Administrator** ({len(role.members)} members)")
            elif len(perms) >= 4:
                issues.append(f"Role {role.mention} has many powerful perms: {', '.join(perms)}")

        try:
            hooks = await g.webhooks()
            if hooks:
                issues.append(f"{len(hooks)} webhook(s) exist, so review who owns them: "
                              + ", ".join(f"`{h.name}`" for h in hooks[:8]))
        except discord.Forbidden:
            issues.append("Couldn't list webhooks (bot needs Manage Webhooks)")

        admin_bots = [m for m in g.members if m.bot and m.guild_permissions.administrator and m != g.me]
        if admin_bots:
            issues.append("Other bots with Administrator: " + ", ".join(b.mention for b in admin_bots[:8]))

        e = discord.Embed(title="Server security audit",
                          color=discord.Color.red() if issues else discord.Color.green())
        e.description = "\n".join(f"⚠️ {i}" for i in issues) or "No obvious issues found."
        await interaction.response.send_message(embed=e, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Security(bot))
