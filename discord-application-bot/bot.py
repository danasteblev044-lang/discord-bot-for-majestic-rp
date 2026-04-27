import logging
import os
import ssl
import sys

import discord

from channel_manager import ChannelManager
from config_loader import load_config
from handlers import ApplicationHandler
from log_manager import LogManager
from storage import StorageManager
from views import ApplicationView

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

# Fix SSL certificate verification on macOS
try:
    import certifi
    ssl_context = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    # Fallback: disable SSL verification (not recommended for production)
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


class BotClient(discord.Bot):
    def __init__(self, config: dict):
        intents = discord.Intents.default()
        intents.members = True
        
        super().__init__(intents=intents)

        self.config = config
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.storage = StorageManager(os.path.join(base_dir, "data", "applications.json"))
        self.log_manager = LogManager(self, config["log_channel_id"])
        self.channel_manager = ChannelManager(self, config)
        self.app_handler = ApplicationHandler(self)
        
    async def setup_hook(self):
        # Override HTTP connector with SSL context after event loop starts
        import aiohttp
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        self.http.connector = connector

    async def on_ready(self):
        logger.info(f"Logged in as {self.user} (ID: {self.user.id})")

        guild = self.get_guild(self.config["guild_id"])
        if guild is None:
            logger.error(f"Guild {self.config['guild_id']} not found")
            return

        # Check permissions
        await self._check_permissions(guild)

        # Clean up old bot messages and post fresh embed
        app_channel = guild.get_channel(self.config["application_channel_id"])
        if app_channel:
            await self.channel_manager.cleanup_bot_messages(app_channel, self.user.id)
            await self._send_application_embed(app_channel)
        else:
            logger.error(f"Application channel {self.config['application_channel_id']} not found")

    async def _send_application_embed(self, channel: discord.TextChannel):
        embed = discord.Embed(
            title="Заявки",
            description="Выберите категорию ниже, чтобы открыть форму заявки.",
            color=0x2F3136,
        )

        view = ApplicationView(
            categories=self.config["categories"],
            handler=self.app_handler,
        )

        logo = self.config.get("glory_logo_url", "")
        file = None

        # Support local file from assets/ folder
        if logo and not logo.startswith("http"):
            local_path = os.path.join(ASSETS_DIR, logo)
            if os.path.exists(local_path):
                file = discord.File(local_path, filename=os.path.basename(local_path))
                embed.set_image(url=f"attachment://{os.path.basename(local_path)}")
            else:
                logger.warning(f"Local asset not found: {local_path}")
        elif logo:
            embed.set_image(url=logo)

        try:
            if file:
                await channel.send(embed=embed, view=view, file=file)
            else:
                await channel.send(embed=embed, view=view)
        except discord.Forbidden:
            logger.error(f"No permission to send message in {channel.id}")
        except discord.HTTPException as e:
            logger.error(f"Failed to send application embed: {e}")

    async def _check_permissions(self, guild: discord.Guild):
        me = guild.me
        perms = me.guild_permissions
        needed = {
            "manage_channels": perms.manage_channels,
            "manage_roles": perms.manage_roles,
            "send_messages": perms.send_messages,
            "manage_messages": perms.manage_messages,
            "read_message_history": perms.read_message_history,
        }
        for perm, has in needed.items():
            if not has:
                logger.warning(f"Missing permission: {perm}")


def main():
    # Always resolve config.json relative to this file's directory
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    config = load_config(config_path)
    bot = BotClient(config)
    bot.run(config["token"])


if __name__ == "__main__":
    main()
