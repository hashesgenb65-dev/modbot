"""Offline tests for cogs/moderation.py. No Discord connection or token needed.

Run from the project folder:  python -m pytest -q
"""
import asyncio
import datetime
import functools
import os
import sys
from types import SimpleNamespace

import pytest
from discord import app_commands

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cogs.moderation import Moderation, hierarchy_problem, parse_duration  # noqa: E402


# ---------- tiny fakes ----------

@functools.total_ordering
class Role:
    def __init__(self, position):
        self.position = position

    def __eq__(self, other):
        return self.position == other.position

    def __lt__(self, other):
        return self.position < other.position


class Channel:
    def __init__(self):
        self.sent = []
        self.mention = "#mod-log"

    async def send(self, **kwargs):
        self.sent.append(kwargs)

    async def purge(self, limit=None, check=None):
        self.purged_with = (limit, check)
        return [object()] * 3


class Member:
    def __init__(self, uid, role_pos, name="user"):
        self.id = uid
        self.top_role = Role(role_pos)
        self.mention = f"<@{uid}>"
        self.name = name
        self.calls = []
        self.dms = []

    def __str__(self):
        return self.name

    async def send(self, text):
        self.dms.append(text)

    async def kick(self, **kw):
        self.calls.append(("kick", kw))

    async def ban(self, **kw):
        self.calls.append(("ban", kw))

    async def timeout(self, td, **kw):
        self.calls.append(("timeout", td, kw))


class Response:
    def __init__(self):
        self.messages = []
        self.deferred = False

    def is_done(self):
        return bool(self.messages) or self.deferred

    async def send_message(self, text=None, **kw):
        self.messages.append((text, kw))

    async def defer(self, **kw):
        self.deferred = True


def make_world(user_pos=10, bot_pos=50, user_is_owner=False, log_channel=True):
    channel = Channel() if log_channel else None
    bot_member = Member(1, bot_pos, "bot")
    owner = Member(99, 100, "owner")
    user = owner if user_is_owner else Member(2, user_pos, "mod")
    guild = SimpleNamespace(
        me=bot_member, owner_id=99, name="Test Server",
        get_channel=lambda cid: channel if cid == 555 else None,
    )
    chan_here = Channel()
    inter = SimpleNamespace(
        user=user, guild=guild, channel=chan_here,
        response=Response(),
        followup=SimpleNamespace(sent=[]),
    )

    async def followup_send(text, **kw):
        inter.followup.sent.append(text)
    inter.followup.send = followup_send
    bot = SimpleNamespace(config={"mod_alert_channel_id": 555})
    return SimpleNamespace(cog=Moderation(bot), inter=inter, channel=channel, guild=guild)


def run(coro):
    return asyncio.run(coro)


# ---------- parse_duration ----------

@pytest.mark.parametrize("text,expected", [
    ("30s", datetime.timedelta(seconds=30)),
    ("10m", datetime.timedelta(minutes=10)),
    ("2h", datetime.timedelta(hours=2)),
    ("1d", datetime.timedelta(days=1)),
    ("28d", datetime.timedelta(days=28)),   # upper bound allowed
    ("672h", datetime.timedelta(days=28)),  # same bound written in hours
    ("10M", datetime.timedelta(minutes=10)),  # case-insensitive
    (" 5m ", datetime.timedelta(minutes=5)),  # whitespace tolerated
])
def test_parse_duration_valid(text, expected):
    assert parse_duration(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "10", "m", "10x", "-5m", "0s", "0m", "29d", "673h", "1.5h", "5 m"])
def test_parse_duration_invalid(text):
    assert parse_duration(text) is None


# ---------- hierarchy_problem ----------

def test_cannot_act_on_self():
    w = make_world()
    assert "yourself" in hierarchy_problem(w.inter, w.inter.user)


def test_cannot_act_on_the_bot():
    w = make_world()
    assert hierarchy_problem(w.inter, w.guild.me) is not None


def test_cannot_act_on_owner():
    w = make_world()
    owner = Member(99, 100, "owner")
    assert "owner" in hierarchy_problem(w.inter, owner)


def test_mod_can_act_on_lower_role():
    w = make_world(user_pos=10, bot_pos=50)
    assert hierarchy_problem(w.inter, Member(3, 5)) is None


@pytest.mark.parametrize("target_pos", [10, 11, 30])  # equal and higher than the moderator
def test_mod_cannot_act_on_equal_or_higher_role(target_pos):
    w = make_world(user_pos=10, bot_pos=50)
    assert "equal to or higher" in hierarchy_problem(w.inter, Member(3, target_pos))


def test_bot_role_must_be_above_target():
    # target is below the moderator but not below the bot's own role
    w = make_world(user_pos=20, bot_pos=6)
    assert "My role is below" in hierarchy_problem(w.inter, Member(3, 8))


def test_bot_role_equal_to_target_is_not_enough():
    # Discord requires the bot's role to be strictly above the target's
    w = make_world(user_pos=20, bot_pos=8)
    assert "My role is below" in hierarchy_problem(w.inter, Member(3, 8))
    assert hierarchy_problem(w.inter, Member(3, 7)) is None


# ---------- commands ----------

def test_kick_happy_path():
    w = make_world()
    target = Member(3, 5, "target")
    run(Moderation.kick.callback(w.cog, w.inter, target, "spamming"))
    assert [c[0] for c in target.calls] == ["kick"]
    assert target.dms and "kicked" in target.dms[0]
    assert "Kicked" in w.inter.response.messages[0][0]
    assert w.inter.response.messages[0][1].get("ephemeral") is True
    assert len(w.channel.sent) == 1  # logged


def test_kick_blocked_by_hierarchy():
    w = make_world(user_pos=10)
    target = Member(3, 30, "boss")
    run(Moderation.kick.callback(w.cog, w.inter, target, None))
    assert target.calls == []
    assert target.dms == []
    assert w.channel.sent == []
    assert "equal to or higher" in w.inter.response.messages[0][0]


def test_ban_passes_delete_days():
    w = make_world()
    target = Member(3, 5)
    run(Moderation.ban.callback(w.cog, w.inter, target, "raid", 3))
    kind, kw = target.calls[0]
    assert kind == "ban" and kw["delete_message_seconds"] == 3 * 86400


def test_owner_can_act_on_higher_role_if_bot_is_higher():
    w = make_world(user_is_owner=True, bot_pos=200)
    target = Member(3, 150)
    run(Moderation.kick.callback(w.cog, w.inter, target, None))
    assert target.calls and target.calls[0][0] == "kick"


def test_timeout_rejects_bad_duration():
    w = make_world()
    target = Member(3, 5)
    run(Moderation.timeout.callback(w.cog, w.inter, target, "forever", None))
    assert target.calls == []
    assert "duration" in w.inter.response.messages[0][0].lower()


def test_timeout_applies_duration():
    w = make_world()
    target = Member(3, 5)
    run(Moderation.timeout.callback(w.cog, w.inter, target, "10m", "calm down"))
    assert target.calls[0][1] == datetime.timedelta(minutes=10)


def test_untimeout_clears_timeout():
    w = make_world()
    target = Member(3, 5)
    run(Moderation.untimeout.callback(w.cog, w.inter, target, None))
    assert target.calls[0][1] is None


def test_unban_rejects_non_numeric_id():
    w = make_world()
    run(Moderation.unban.callback(w.cog, w.inter, "not-an-id", None))
    assert "numeric" in w.inter.response.messages[0][0]


def test_purge_limits_and_logs():
    w = make_world()
    run(Moderation.purge.callback(w.cog, w.inter, 25, None))
    assert w.inter.channel.purged_with[0] == 25
    assert w.inter.followup.sent == ["Deleted 3 message(s)."]
    assert len(w.channel.sent) == 1


def test_purge_filters_by_member():
    w = make_world()
    target = Member(3, 5)
    run(Moderation.purge.callback(w.cog, w.inter, 10, target))
    check = w.inter.channel.purged_with[1]
    assert check(SimpleNamespace(author=SimpleNamespace(id=3))) is True
    assert check(SimpleNamespace(author=SimpleNamespace(id=4))) is False


def test_missing_log_channel_does_not_crash():
    w = make_world(log_channel=False)
    target = Member(3, 5)
    run(Moderation.kick.callback(w.cog, w.inter, target, None))
    assert target.calls  # action still happened


# ---------- error handler ----------

def test_error_handler_missing_permissions():
    w = make_world()
    err = app_commands.MissingPermissions(["kick_members"])
    run(w.cog.cog_app_command_error(w.inter, err))
    assert "permission" in w.inter.response.messages[0][0].lower()
