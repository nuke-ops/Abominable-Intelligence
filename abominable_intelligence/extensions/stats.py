import asyncio
import logging
from collections import Counter
from datetime import datetime
from typing import cast
from zoneinfo import ZoneInfo

import hikari
import lightbulb
from data_manager import config, data

loader = lightbulb.Loader()
logger = logging.getLogger(__name__)

# Configuration
GUILD_ID = hikari.Snowflake(config()["bot"]["guild_id"])
stats_data = data()["stats"]

CHANNELS = {
    "status": hikari.Snowflake(stats_data["status-channel"]),
    "time": hikari.Snowflake(stats_data["time-channel"]),
    "date": hikari.Snowflake(stats_data["date-channel"]),
    "users": hikari.Snowflake(stats_data["users-channel"]),
}

WARSAW_TIMEZONE = ZoneInfo("Europe/Warsaw")


async def edit_channel_name(
    app: hikari.GatewayBot,
    channel_id: hikari.Snowflake,
    channel_name: str,
) -> None:
    """Rename a channel if needed. Errors are logged, not raised."""

    channel = app.cache.get_guild_channel(channel_id)

    if channel is None:
        logger.error("Channel %s not found in cache.", channel_id)
        return

    if channel.guild_id != GUILD_ID:
        logger.error("Channel %s belongs to another guild.", channel_id)
        return

    # Avoid unnecessary Discord API requests
    if channel.name == channel_name:
        return

    try:
        await app.rest.edit_channel(channel_id, name=channel_name)
    except Exception:
        logger.exception("Failed to rename channel %s.", channel_id)
        return

    logger.info("Updated channel: %s", channel_name)


async def update_member_status(app: hikari.GatewayBot) -> None:
    """Update the status channel with member presence counts."""

    members = app.cache.get_members_view_for_guild(GUILD_ID)

    if not members:
        logger.warning("Member cache is empty; skipping status update.")
        return

    presences = app.cache.get_presences_view_for_guild(GUILD_ID)
    counts: Counter[str] = Counter()

    for member in members.values():
        if member.is_bot:
            continue

        presence = presences.get(member.id)
        status = presence.visible_status if presence else hikari.Status.OFFLINE

        match status:
            case hikari.Status.ONLINE:
                counts["online"] += 1
            case hikari.Status.DO_NOT_DISTURB:
                counts["busy"] += 1
            case hikari.Status.IDLE:
                counts["sleeping"] += 1
            case _:
                counts["offline"] += 1

    await edit_channel_name(
        app,
        CHANNELS["status"],
        f"🟢 {counts['online']} | "
        f"⛔ {counts['busy']} | "
        f"🌙 {counts['sleeping']} | "
        f"⚫ {counts['offline']}",
    )


async def update_server_info(app: hikari.GatewayBot) -> None:
    """Update the server time, date and total member count."""

    now = datetime.now(WARSAW_TIMEZONE)

    await edit_channel_name(app, CHANNELS["time"], f"Server time: {now:%H:%M}")
    await edit_channel_name(app, CHANNELS["date"], f"Date: {now:%d/%m/%Y}")

    guild = app.cache.get_guild(GUILD_ID)

    if guild is None or guild.member_count is None:
        logger.warning("Guild member count is unavailable.")
        return

    members = app.cache.get_members_view_for_guild(GUILD_ID)
    bot_count = sum(member.is_bot for member in members.values())

    await edit_channel_name(
        app,
        CHANNELS["users"],
        f"Users: {guild.member_count} | 🤖 {bot_count}",
    )


async def refresh_all(app: hikari.GatewayBot) -> None:
    """Update every stat channel, isolating failures."""

    for update in (update_member_status, update_server_info):
        try:
            await update(app)
        except Exception:
            logger.exception("%s failed.", update.__name__)


@loader.task(lightbulb.crontrigger("*/10 * * * *"), max_failures=-1)
async def update_stats(app: hikari.GatewayBot) -> None:
    """Refresh all stat channels every 10 minutes."""

    await refresh_all(app)


@loader.listener(hikari.GuildAvailableEvent)
async def update_on_startup(event: hikari.GuildAvailableEvent) -> None:
    """Refresh once the configured guild has been received."""

    if event.guild_id != GUILD_ID:
        return

    # Give member and presence chunks time to arrive
    await asyncio.sleep(10)
    await refresh_all(cast(hikari.GatewayBot, event.app))
