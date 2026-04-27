import logging
from typing import Optional

import discord

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def safe_send_dm(user: discord.User, **kwargs) -> bool:
    try:
        await user.send(**kwargs)
        return True
    except discord.Forbidden:
        logger.warning(f"Cannot send DM to {user.id} — DMs disabled")
        return False
    except discord.HTTPException as e:
        logger.error(f"DM failed for {user.id}: {e}")
        return False


def is_moderator(member: discord.Member, mod_role_ids: list[int]) -> bool:
    return any(r.id in mod_role_ids for r in member.roles)


# ---------------------------------------------------------------------------
# ApplicationModal
# ---------------------------------------------------------------------------

class ApplicationModal(discord.ui.Modal):
    def __init__(self, category: str, handler):
        super().__init__(title="Подать заявку")
        self.category = category
        self.handler = handler

        self.game_nick = discord.ui.InputText(
            label="Ваш ник в игре",
            required=True,
            max_length=100,
        )
        self.static = discord.ui.InputText(
            label="Статик #",
            required=True,
            max_length=100,
        )
        self.age = discord.ui.InputText(
            label="Возраст ООС",
            required=True,
            max_length=10,
        )
        self.recoil = discord.ui.InputText(
            label="Откат стрельбы (без отката не принимаем!)",
            required=True,
            max_length=200,
            style=discord.InputTextStyle.long,
        )
        self.families = discord.ui.InputText(
            label="Семьи в которых вы были.",
            required=True,
            max_length=500,
            style=discord.InputTextStyle.long,
        )

        self.add_item(self.game_nick)
        self.add_item(self.static)
        self.add_item(self.age)
        self.add_item(self.recoil)
        self.add_item(self.families)

    async def callback(self, interaction: discord.Interaction):
        await self.handler.handle(interaction, self)


# ---------------------------------------------------------------------------
# CategorySelect + ApplicationView
# ---------------------------------------------------------------------------

class CategorySelect(discord.ui.Select):
    def __init__(self, categories: list[dict], handler):
        options = [
            discord.SelectOption(label=cat["label"], value=cat["value"])
            for cat in categories
        ]
        super().__init__(
            placeholder="Выберите категорию тикета",
            options=options,
            custom_id="category_select",
        )
        self.handler = handler

    async def callback(self, interaction: discord.Interaction):
        modal = ApplicationModal(category=self.values[0], handler=self.handler)
        await interaction.response.send_modal(modal)


class ApplicationView(discord.ui.View):
    def __init__(self, categories: list[dict], handler):
        super().__init__(timeout=None)
        self.add_item(CategorySelect(categories, handler))


# ---------------------------------------------------------------------------
# RejectModal
# ---------------------------------------------------------------------------

class RejectModal(discord.ui.Modal):
    def __init__(self, app_id: str, applicant_id: int, bot):
        super().__init__(title="Причина отклонения")
        self.app_id = app_id
        self.applicant_id = applicant_id
        self.bot = bot

        self.reason_input = discord.ui.InputText(
            label="Причина",
            required=True,
            style=discord.InputTextStyle.long,
            max_length=1000,
        )
        self.add_item(self.reason_input)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        reason = self.reason_input.value
        app = self.bot.storage.get_application(self.app_id)
        if not app:
            await interaction.followup.send("Заявка не найдена.", ephemeral=True)
            return

        # Update log (red)
        await self.bot.log_manager.update_log(
            log_message_id=app["log_message_id"],
            status="rejected",
            moderator=interaction.user,
            app=app,
            extra=reason,
        )

        # DM applicant
        applicant = interaction.guild.get_member(self.applicant_id)
        if applicant:
            dm_embed = discord.Embed(
                title="Отклонение заявки",
                color=0xE74C3C,
            )
            dm_embed.description = f"Ваша заявка в **GLORY** отклонена!"
            dm_embed.add_field(
                name="\u200b",
                value=f"ID Дискорд сервера: **{interaction.guild.id}**\nДата отклонения: <t:{int(discord.utils.utcnow().timestamp())}:R>",
                inline=False,
            )
            dm_embed.add_field(name="Причина", value=reason, inline=False)
            dm_embed.set_footer(text="Лог вашей заявки был записан в нашу базу данных.")
            await safe_send_dm(applicant, embed=dm_embed)

        # Update storage
        self.bot.storage.update_application(
            self.app_id, "rejected",
            moderator_id=interaction.user.id,
            reason=reason,
        )

        # Delete channel
        channel = interaction.channel
        await interaction.followup.send("Заявка отклонена.", ephemeral=True)
        await self.bot.channel_manager.delete_channel(channel)


# ---------------------------------------------------------------------------
# VoiceSelect
# ---------------------------------------------------------------------------

class VoiceSelect(discord.ui.Select):
    def __init__(self, voice_channels: list[discord.VoiceChannel], applicant_id: int):
        options = [
            discord.SelectOption(label=vc.name, value=str(vc.id))
            for vc in voice_channels
        ]
        super().__init__(placeholder="Выберите голосовой канал", options=options)
        self.applicant_id = applicant_id

    async def callback(self, interaction: discord.Interaction):
        vc_id = int(self.values[0])
        vc = interaction.guild.get_channel(vc_id)
        if vc is None:
            await interaction.response.send_message("Канал не найден.", ephemeral=True)
            return

        applicant = interaction.guild.get_member(self.applicant_id)
        mention = applicant.mention if applicant else f"<@{self.applicant_id}>"

        await interaction.response.send_message(
            f"{mention}, вас вызывают на обзвон в {vc.mention}!"
        )

        if applicant:
            dm_embed = discord.Embed(
                title="Вызов на обзвон",
                description=f"Вас вызвали на обзвон в голосовой канал **{vc.name}**!\n\nПерейдите: {vc.mention}",
                color=0x3498DB,
            )
            await safe_send_dm(applicant, embed=dm_embed)

        self.view.stop()


class VoiceSelectView(discord.ui.View):
    def __init__(self, voice_channels: list[discord.VoiceChannel], applicant_id: int):
        super().__init__(timeout=60)
        self.add_item(VoiceSelect(voice_channels, applicant_id))


# ---------------------------------------------------------------------------
# Action buttons
# ---------------------------------------------------------------------------

class AcceptButton(discord.ui.Button):
    def __init__(self, app_id: str, applicant_id: int):
        super().__init__(
            label="Принять",
            style=discord.ButtonStyle.success,
            custom_id=f"accept_{app_id}",
        )
        self.app_id = app_id
        self.applicant_id = applicant_id

    async def callback(self, interaction: discord.Interaction):
        bot = interaction.client
        if not is_moderator(interaction.user, bot.config["moderator_role_ids"]):
            await interaction.response.send_message("Нет прав.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        app = bot.storage.get_application(self.app_id)
        if not app:
            await interaction.followup.send("Заявка не найдена.", ephemeral=True)
            return

        # Update log (green)
        await bot.log_manager.update_log(
            log_message_id=app["log_message_id"],
            status="accepted",
            moderator=interaction.user,
            app=app,
        )

        # DM applicant
        applicant = interaction.guild.get_member(self.applicant_id)
        if applicant:
            dm_embed = discord.Embed(
                title="Заявка принята!",
                description=f"Ваша заявка в **GLORY** принята! Добро пожаловать!",
                color=0x2ECC71,
            )
            await safe_send_dm(applicant, embed=dm_embed)

        # Update storage
        bot.storage.update_application(self.app_id, "accepted", moderator_id=interaction.user.id)

        # Delete channel
        channel = interaction.channel
        await interaction.followup.send("Заявка принята.", ephemeral=True)
        await bot.channel_manager.delete_channel(channel)


class ReviewButton(discord.ui.Button):
    def __init__(self, app_id: str, applicant_id: int):
        super().__init__(
            label="Взять на рассмотрение",
            style=discord.ButtonStyle.primary,
            custom_id=f"review_{app_id}",
        )
        self.app_id = app_id
        self.applicant_id = applicant_id

    async def callback(self, interaction: discord.Interaction):
        bot = interaction.client
        if not is_moderator(interaction.user, bot.config["moderator_role_ids"]):
            await interaction.response.send_message("Нет прав.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        app = bot.storage.get_application(self.app_id)
        if not app:
            await interaction.followup.send("Заявка не найдена.", ephemeral=True)
            return

        # Post in channel
        await interaction.channel.send(
            f"{interaction.user.mention} взял(а) заявку на рассмотрение.\n"
            f"**На рассмотрении:** {interaction.user.name}"
        )

        # Update log (yellow)
        await bot.log_manager.update_log(
            log_message_id=app["log_message_id"],
            status="reviewing",
            moderator=interaction.user,
            app=app,
        )

        # DM applicant
        applicant = interaction.guild.get_member(self.applicant_id)
        if applicant:
            dm_embed = discord.Embed(
                title="Заявка на рассмотрении",
                description=f"Ваша заявка взята на рассмотрение модератором **{interaction.user.name}**.",
                color=0xF1C40F,
            )
            await safe_send_dm(applicant, embed=dm_embed)

        # Update storage
        bot.storage.update_application(self.app_id, "reviewing", moderator_id=interaction.user.id)
        await interaction.followup.send("Заявка взята на рассмотрение.", ephemeral=True)


class CallButton(discord.ui.Button):
    def __init__(self, app_id: str, applicant_id: int):
        super().__init__(
            label="Вызвать на обзвон",
            style=discord.ButtonStyle.secondary,
            custom_id=f"call_{app_id}",
        )
        self.app_id = app_id
        self.applicant_id = applicant_id

    async def callback(self, interaction: discord.Interaction):
        bot = interaction.client
        if not is_moderator(interaction.user, bot.config["moderator_role_ids"]):
            await interaction.response.send_message("Нет прав.", ephemeral=True)
            return

        # Collect voice channels from config
        voice_channels = []
        for vc_id in bot.config["voice_channel_ids"]:
            vc = interaction.guild.get_channel(vc_id)
            if vc and isinstance(vc, discord.VoiceChannel):
                voice_channels.append(vc)

        if not voice_channels:
            await interaction.response.send_message(
                "Голосовые каналы не найдены.", ephemeral=True
            )
            return

        view = VoiceSelectView(voice_channels, self.applicant_id)
        await interaction.response.send_message(
            "Выберите голосовой канал для обзвона:", view=view, ephemeral=True
        )


class RejectButton(discord.ui.Button):
    def __init__(self, app_id: str, applicant_id: int):
        super().__init__(
            label="Отклонить",
            style=discord.ButtonStyle.danger,
            custom_id=f"reject_{app_id}",
        )
        self.app_id = app_id
        self.applicant_id = applicant_id

    async def callback(self, interaction: discord.Interaction):
        bot = interaction.client
        if not is_moderator(interaction.user, bot.config["moderator_role_ids"]):
            await interaction.response.send_message("Нет прав.", ephemeral=True)
            return

        modal = RejectModal(self.app_id, self.applicant_id, bot)
        await interaction.response.send_modal(modal)


class ActionView(discord.ui.View):
    def __init__(self, app_id: str, applicant_id: int):
        super().__init__(timeout=None)
        self.add_item(AcceptButton(app_id, applicant_id))
        self.add_item(ReviewButton(app_id, applicant_id))
        self.add_item(CallButton(app_id, applicant_id))
        self.add_item(RejectButton(app_id, applicant_id))
