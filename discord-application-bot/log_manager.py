import logging
from typing import Optional

import discord

logger = logging.getLogger(__name__)

COLORS = {
    "pending": 0x3498DB,
    "reviewing": 0xF1C40F,
    "accepted": 0x2ECC71,
    "rejected": 0xE74C3C,
}


class LogManager:
    def __init__(self, bot: discord.Bot, log_channel_id: int):
        self.bot = bot
        self.log_channel_id = log_channel_id

    async def _get_channel(self) -> Optional[discord.TextChannel]:
        ch = self.bot.get_channel(self.log_channel_id)
        if ch is None:
            try:
                ch = await self.bot.fetch_channel(self.log_channel_id)
            except discord.HTTPException as e:
                logger.error(f"Cannot fetch log channel: {e}")
        return ch

    async def log_new_application(
        self,
        app: dict,
        app_channel: discord.TextChannel,
    ) -> Optional[discord.Message]:
        ch = await self._get_channel()
        if ch is None:
            return None

        fields_data = app["fields"]
        embed = discord.Embed(
            title="Заявление",
            color=COLORS["pending"],
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(name="Ваш ник в игре", value=fields_data["game_nick"], inline=False)
        embed.add_field(name="Статик #", value=fields_data["static"], inline=False)
        embed.add_field(name="Возраст ООС", value=fields_data["age"], inline=False)
        embed.add_field(name="Откат стрельбы (без отката не принимаем!)", value=fields_data["recoil"], inline=False)
        embed.add_field(name="Семьи в которых вы были.", value=fields_data["families"], inline=False)
        embed.add_field(name="Пользователь", value=f"<@{app['user_id']}>", inline=False)
        embed.add_field(name="Username", value=app["username"], inline=True)
        embed.add_field(name="ID", value=str(app["user_id"]), inline=True)
        embed.add_field(name="Канал заявки", value=app_channel.mention, inline=False)

        try:
            msg = await ch.send(embed=embed)
            return msg
        except discord.HTTPException as e:
            logger.error(f"Failed to send log: {e}")
            return None

    async def update_log(
        self,
        log_message_id: int,
        status: str,
        moderator: discord.Member,
        app: dict,
        extra: str = "",
    ) -> None:
        ch = await self._get_channel()
        if ch is None:
            return

        try:
            msg = await ch.fetch_message(log_message_id)
        except discord.HTTPException as e:
            logger.error(f"Cannot fetch log message {log_message_id}: {e}")
            return

        fields_data = app["fields"]
        embed = discord.Embed(
            title="Заявление",
            color=COLORS.get(status, 0x3498DB),
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(name="Ваш ник в игре", value=fields_data["game_nick"], inline=False)
        embed.add_field(name="Статик #", value=fields_data["static"], inline=False)
        embed.add_field(name="Возраст ООС", value=fields_data["age"], inline=False)
        embed.add_field(name="Откат стрельбы (без отката не принимаем!)", value=fields_data["recoil"], inline=False)
        embed.add_field(name="Семьи в которых вы были.", value=fields_data["families"], inline=False)
        embed.add_field(name="Пользователь", value=f"<@{app['user_id']}>", inline=False)
        embed.add_field(name="Username", value=app["username"], inline=True)
        embed.add_field(name="ID", value=str(app["user_id"]), inline=True)
        embed.add_field(name="Кого", value=f"<@{app['user_id']}>", inline=False)
        embed.add_field(name="Отклонил" if status == "rejected" else "Модератор",
                        value=moderator.mention, inline=True)
        if extra:
            embed.add_field(name="Причина", value=extra, inline=True)

        try:
            await msg.edit(embed=embed)
        except discord.HTTPException as e:
            logger.error(f"Failed to update log message: {e}")
