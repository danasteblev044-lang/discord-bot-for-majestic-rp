import logging
import uuid
from datetime import datetime, timezone

import discord

from models import ApplicationFields, ApplicationRecord
from validator import DataValidator
from views import ActionView, safe_send_dm

logger = logging.getLogger(__name__)


class ApplicationHandler:
    def __init__(self, bot):
        self.bot = bot

    async def handle(self, interaction: discord.Interaction, modal) -> None:
        await interaction.response.defer(ephemeral=True)

        user = interaction.user
        guild = interaction.guild

        # Check for existing open application
        open_app = self.bot.storage.get_open_application(user.id)
        if open_app:
            channel = guild.get_channel(open_app["channel_id"])
            if channel:
                await interaction.followup.send(
                    f"У вас уже есть открытая заявка: {channel.mention}",
                    ephemeral=True,
                )
                return

        # Validate & sanitize fields
        game_nick = DataValidator.sanitize_field(modal.game_nick.value)
        static = DataValidator.sanitize_field(modal.static.value)
        age_raw = DataValidator.sanitize_field(modal.age.value, max_length=10)
        recoil = DataValidator.sanitize_field(modal.recoil.value, max_length=200)
        families = DataValidator.sanitize_field(modal.families.value, max_length=500)

        age_valid, age_val = DataValidator.validate_age(age_raw)
        if not age_valid:
            logger.info(f"Non-numeric age from {user.id}: {age_raw}")

        # Create application channel
        member = guild.get_member(user.id) or await guild.fetch_member(user.id)
        channel = await self.bot.channel_manager.create_application_channel(guild, member)
        if channel is None:
            await interaction.followup.send(
                "Не удалось создать канал заявки. Обратитесь к администратору.",
                ephemeral=True,
            )
            return

        # Build application record (temp log_message_id=0, updated after log)
        app_id = f"app_{int(datetime.now(timezone.utc).timestamp())}_{user.id}"
        fields = ApplicationFields(
            game_nick=game_nick,
            static=static,
            age=age_val,
            recoil=recoil,
            families=families,
        )
        record = ApplicationRecord(
            id=app_id,
            user_id=user.id,
            username=str(user),
            category=modal.category,
            created_at=datetime.now(timezone.utc).isoformat(),
            status="pending",
            channel_id=channel.id,
            log_message_id=0,
            fields=fields,
        )

        # Build previous applications text
        prev_apps = self.bot.storage.get_user_applications(user.id)
        if prev_apps:
            lines = []
            for pa in prev_apps:
                icon = "✅" if pa["status"] == "accepted" else "❌"
                log_ch = self.bot.get_channel(self.bot.config["log_channel_id"])
                log_msg_id = pa.get("log_message_id", 0)
                if log_ch and log_msg_id:
                    link = f"https://discord.com/channels/{guild.id}/{log_ch.id}/{log_msg_id}"
                    # Use clickable link format without markdown
                    lines.append(f"{link} - {icon}")
                else:
                    lines.append(f"Заявка - {icon}")
            prev_text = "\n".join(lines)
        else:
            prev_text = "Нет"

        # Mention moderator roles
        mod_mentions = " ".join(
            f"<@&{rid}>" for rid in self.bot.config["moderator_role_ids"]
        )

        # Build embed
        embed = discord.Embed(title="Заявление", color=0x3498DB, timestamp=discord.utils.utcnow())
        embed.add_field(name="Ваш ник в игре", value=game_nick, inline=False)
        embed.add_field(name="Статик #", value=static, inline=False)
        embed.add_field(name="Возраст ООС", value=age_val, inline=False)
        embed.add_field(name="Откат стрельбы (без отката не принимаем!)", value=recoil, inline=False)
        embed.add_field(name="Семьи в которых вы были.", value=families, inline=False)
        embed.add_field(name="Пользователь", value=user.mention, inline=False)
        embed.add_field(name="Username", value=str(user.name), inline=True)
        embed.add_field(name="ID", value=str(user.id), inline=True)
        
        # Add previous applications to embed
        if prev_text != "Нет":
            embed.add_field(name="Предыдущие заявки", value=prev_text, inline=False)

        action_view = ActionView(app_id=app_id, applicant_id=user.id)

        # Send to application channel
        await channel.send(
            f"{mod_mentions}",
            embed=embed,
            view=action_view,
        )

        # Log to log channel
        log_msg = await self.bot.log_manager.log_new_application(
            app=record.to_dict(),
            app_channel=channel,
        )
        if log_msg:
            record.log_message_id = log_msg.id

        # Save to storage
        self.bot.storage.add_application(record)

        await interaction.followup.send(
            f"Ваша заявка подана! Канал: {channel.mention}",
            ephemeral=True,
        )
