import os
import discord
from discord import app_commands

from ai_chat import AUTO_REPLY_CHANNELS, handle_ai_message, register_ai_commands
from code_panel import (
    CODES_PATH,
    GITHUB_REPO,
    GITHUB_TOKEN,
    PrampoonCodePanelView,
    ensure_code_panel,
    register_code_commands,
)

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()


class PrampoonBot(discord.Client):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        register_ai_commands(self.tree)
        register_code_commands(self, self.tree)

    async def setup_hook(self) -> None:
        self.add_view(PrampoonCodePanelView())
        await self.tree.sync()

    async def on_ready(self) -> None:
        for guild in self.guilds:
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        await ensure_code_panel(self, force_recreate=False)
        token_status = "OK" if GITHUB_TOKEN else "MISSING"
        print(
            f"✅ น้องพร่ำพูนออนไลน์แล้ว: {self.user} | "
            f"ห้องแชท={AUTO_REPLY_CHANNELS} | Repo={GITHUB_REPO} ({CODES_PATH}) | GITHUB_TOKEN={token_status}"
        )

    async def on_message(self, message: discord.Message) -> None:
        await handle_ai_message(self, message)


if __name__ == "__main__":
    if not DISCORD_TOKEN:
        raise RuntimeError("Missing DISCORD_TOKEN environment variable.")
    bot = PrampoonBot()
    bot.run(DISCORD_TOKEN)
