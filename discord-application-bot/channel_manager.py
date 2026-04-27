import logging
from typing import Optional

import discord

logger = logging.getLogger(__name__)


class ChannelManager:
    def __init__(self, bot: discord.Bot, config: dict):
        self.bot = bot
        self.config = config

    async def create_application_channel(
        self,
        guild: discord.Guild,
        applicant: discord.Member,
    ) -> Optional[discord.TextChannel]:
        category = guild.get_channel(self.config["application_category_id"])
        if category is None:
            logger.error(f"Category {self.config['application_category_id']} not found")
            return None

        # Build permission overwrites
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            applicant: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
            ),
        }
        for role_id in self.config["moderator_role_ids"]:
            role = guild.get_role(role_id)
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                    manage_messages=True,
                )

        channel_name = f"👀заявление-{applicant.name}"

        try:
            channel = await guild.create_text_channel(
                name=channel_name,
                category=category,
                overwrites=overwrites,
            )
            return channel
        except discord.Forbidden:
            logger.error(f"No permission to create channel for {applicant}")
            return None
        except discord.HTTPException as e:
            logger.error(f"Failed to create channel: {e}")
            return None

    async def delete_channel(self, channel: discord.TextChannel) -> None:
        try:
            await channel.delete()
        except discord.Forbidden:
            logger.warning(f"No permission to delete channel {channel.id}")
        except discord.HTTPException as e:
            logger.error(f"Failed to delete channel {channel.id}: {e}")

    async def cleanup_bot_messages(
        self, channel: discord.TextChannel, bot_id: int
    ) -> None:
        try:
            async for message in channel.history(limit=100):
                if message.author.id == bot_id:
                    try:
                        await message.delete()
                    except discord.Forbidden:
                        logger.warning("No permission to delete message")
                    except discord.HTTPException as e:
                        logger.warning(f"Failed to delete message: {e}")
        except discord.Forbidden:
            logger.warning(f"No permission to read history in {channel.id}")
        except discord.HTTPException as e:
            logger.error(f"Failed to cleanup messages: {e}")
