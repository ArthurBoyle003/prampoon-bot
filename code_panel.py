import asyncio
import base64
import json
import os
import random
import string
import time
from typing import Any

import aiohttp
import discord
from discord import app_commands

# ==========================================
# GitHub Remote Codes Store Config (via Env)
# ==========================================
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.getenv("GITHUB_REPO", "Raia9666/starblock-data").strip()
CODES_PATH = os.getenv("CODES_PATH", "codes.json").strip()

# ห้องแผงควบคุมสร้างโค้ด และห้องที่ให้พร่ำพูนโพสต์แจกโค้ด
CODE_PANEL_CHANNEL_ID = 1579985554492096583
ANNOUNCE_CODE_CHANNEL_ID = 1571800340003561564

# ตั้งค่าหมวดของรางวัลในเมนู Dropdown
REWARD_CATEGORIES: dict[str, dict[str, Any]] = {
    "key_furniture": {
        "label": "🪑 กุญแจสุ่มเฟอร์นิเจอร์",
        "desc": "แจกกุญแจสุ่มเฟอร์นิเจอร์ตามจำนวนที่ระบุ",
        "unit": "ดอก",
        "default_amount": "1",
        "command_template": "crate key give {player} furniture {amount}",
    },
    "key_fashion": {
        "label": "👗 กุญแจสุ่มแฟชั่น",
        "desc": "แจกกุญแจสุ่มแฟชั่นตามจำนวนที่ระบุ",
        "unit": "ดอก",
        "default_amount": "1",
        "command_template": "crate key give {player} fashion {amount}",
    },
    "key_gear_skin": {
        "label": "⚔️ กุญแจสุ่มสกินอุปกรณ์",
        "desc": "แจกกุญแจสุ่มสกินอุปกรณ์ตามจำนวนที่ระบุ",
        "unit": "ดอก",
        "default_amount": "1",
        "command_template": "crate key give {player} gearskin {amount}",
    },
    "points": {
        "label": "💎 พอยต์ (RP)",
        "desc": "แจกพอยต์เข้าตัวละครตามจำนวนที่ระบุ",
        "unit": "พอยต์",
        "default_amount": "50",
        "command_template": "points give {player} {amount}",
    },
    "money": {
        "label": "💰 เงินในเกม",
        "desc": "แจกเงินในเกมตามจำนวนที่ระบุ",
        "unit": "บาท/เหรียญ",
        "default_amount": "2500",
        "command_template": "eco give {player} {amount}",
    },
    "custom": {
        "label": "✍️ กำหนดคำสั่งเอง (Custom)",
        "desc": "พิมพ์คำสั่งเซิร์ฟเวอร์เองในขั้นตอนถัดไป",
        "unit": "",
        "default_amount": "1",
        "command_template": "",
    },
}

codes_store_lock = asyncio.Lock()


async def _fetch_remote_codes() -> tuple[dict[str, Any], str | None]:
    if not GITHUB_TOKEN or not GITHUB_REPO:
        raise RuntimeError("Missing GITHUB_TOKEN or GITHUB_REPO environment variables")

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{CODES_PATH}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
    }
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as resp:
            if resp.status == 404:
                return {}, None
            resp.raise_for_status()
            payload = await resp.json()
            raw_b64 = payload.get("content", "")
            decoded = base64.b64decode(raw_b64).decode("utf-8").strip()
            parsed = json.loads(decoded) if decoded else {}
            if not isinstance(parsed, dict):
                parsed = {}
            return parsed, payload.get("sha")


async def _push_remote_codes(codes_data: dict[str, Any], sha: str | None, commit_msg: str) -> None:
    if not GITHUB_TOKEN or not GITHUB_REPO:
        raise RuntimeError("Missing GITHUB_TOKEN or GITHUB_REPO environment variables")

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{CODES_PATH}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
    }
    encoded = base64.b64encode(
        json.dumps(codes_data, ensure_ascii=False, indent=2).encode("utf-8")
    ).decode("utf-8")

    body: dict[str, Any] = {
        "message": commit_msg,
        "content": encoded,
    }
    if sha:
        body["sha"] = sha

    async with aiohttp.ClientSession() as session:
        async with session.put(url, headers=headers, json=body) as resp:
            resp.raise_for_status()


def build_code_panel_embed() -> discord.Embed:
    return discord.Embed(
        title="🌱 แผงสร้างโค้ดรางวัล — พร่ำพูน",
        description=(
            "กดปุ่ม **➕ สร้างโค้ดใหม่** ด้านล่างเพื่อสร้างโค้ดรางวัล:\n"
            "• เลือกหมวดของรางวัล (กุญแจสุ่มเฟอร์นิเจอร์ / แฟชั่น / สกินอุปกรณ์ / พอยต์ / เงิน / กำหนดเอง)\n"
            "• ระบุจำนวนของรางวัล จำนวนคนใช้ และเวลาหมดอายุได้\n"
            f"• เลือกได้ว่าจะ **คัดลอกเอง** หรือ **ให้พร่ำพูนโพสต์แจก** ลงห้อง <#{ANNOUNCE_CODE_CHANNEL_ID}>"
        ),
        color=0x57F287,
    )


def _format_amount(val: float) -> str:
    return str(int(val)) if val.is_integer() else f"{val:g}"


class CreateCodeModal(discord.ui.Modal, title="➕ ตั้งค่าโค้ดรางวัลใหม่"):
    def __init__(self, category_key: str) -> None:
        super().__init__()
        self.category_key = category_key
        cat = REWARD_CATEGORIES[category_key]

        amount_label = (
            f"จำนวนที่แจก ({cat['unit']}, เช่น 1-5 หรือระบุเอง)"
            if cat["unit"]
            else "จำนวน/ตัวแปรเพิ่มเติม (ถ้ามี)"
        )
        self.amount_input = discord.ui.TextInput(
            label=amount_label,
            placeholder="เช่น 1, 3, 5 หรือ 100",
            default=str(cat.get("default_amount", "1")),
            required=True,
            max_length=15,
        )
        self.add_item(self.amount_input)

        self.code_input = discord.ui.TextInput(
            label="รหัสโค้ด (เว้นว่าง = สุ่มอัตโนมัติ)",
            placeholder="เช่น PRAMPUN2026",
            required=False,
            max_length=30,
        )
        self.add_item(self.code_input)

        self.max_uses_input = discord.ui.TextInput(
            label="จำกัดจำนวนคนใช้ (0 = ไม่จำกัด)",
            placeholder="เช่น 50",
            default="50",
            required=True,
            max_length=6,
        )
        self.add_item(self.max_uses_input)

        self.expire_hours_input = discord.ui.TextInput(
            label="หมดอายุกี่ชั่วโมง (0 = ถาวร)",
            placeholder="เช่น 24",
            default="24",
            required=True,
            max_length=6,
        )
        self.add_item(self.expire_hours_input)

        self.custom_cmd_input = discord.ui.TextInput(
            label="คำสั่งเซิร์ฟ (เฉพาะโหมดกำหนดคำสั่งเอง)",
            placeholder="เช่น give {player} diamond {amount}",
            required=False,
            max_length=150,
        )
        self.add_item(self.custom_cmd_input)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        code = self.code_input.value.strip().upper()
        if not code:
            rand_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
            code = f"PRAMPUN-{rand_part}"

        try:
            amount_val = float(self.amount_input.value.strip())
            max_uses = int(self.max_uses_input.value.strip())
            expire_hours = float(self.expire_hours_input.value.strip())
            if amount_val <= 0 or max_uses < 0 or expire_hours < 0:
                raise ValueError
        except ValueError:
            await interaction.response.send_message(
                "❌ กรุณากรอกจำนวนรางวัลมากกว่า 0 ส่วนจำนวนคนใช้และชั่วโมงเป็นตัวเลข 0 ขึ้นไปครับ",
                ephemeral=True,
            )
            return

        amount_str = _format_amount(amount_val)
        cat = REWARD_CATEGORIES[self.category_key]

        if self.category_key == "custom":
            raw_cmd = self.custom_cmd_input.value.strip()
            if not raw_cmd:
                await interaction.response.send_message(
                    "❌ เลือกกำหนดคำสั่งเอง กรุณาพิมพ์คำสั่งเซิร์ฟเวอร์ด้วยครับ (ใช้ `{player}` แทนชื่อผู้เล่น)",
                    ephemeral=True,
                )
                return
            cmd = raw_cmd.replace("{amount}", amount_str)
            reward_name = f"✍️ ของรางวัลพิเศษ ({amount_str})" if amount_str != "1" else "✍️ ของรางวัลพิเศษ"
        else:
            cmd = cat["command_template"].format(player="{player}", amount=amount_str)
            unit_suffix = f" {cat['unit']}" if cat["unit"] else ""
            reward_name = f"{cat['label']} ×{amount_str}{unit_suffix}"

        expire_at = int(time.time() + (expire_hours * 3600)) if expire_hours > 0 else 0

        await interaction.response.defer(ephemeral=True)

        async with codes_store_lock:
            try:
                codes_data, sha = await _fetch_remote_codes()
                codes_data[code] = {
                    "reward_name": reward_name,
                    "command": cmd,
                    "max_uses": max_uses,
                    "expire_at": expire_at,
                    "used_by": [],
                    "created_by": interaction.user.id,
                    "created_at": int(time.time()),
                }
                await _push_remote_codes(codes_data, sha, f"Create code {code} via Prampoon")
            except Exception as e:
                await interaction.followup.send(
                    f"❌ บันทึกโค้ดขึ้นตัวกลางไม่สำเร็จ (เช็ก `GITHUB_TOKEN` / `GITHUB_REPO`): `{e}`",
                    ephemeral=True,
                )
                return

        limit_desc = "ไม่จำกัด" if max_uses == 0 else f"{max_uses} คน"
        expire_desc = "ถาวร" if expire_at == 0 else f"<t:{expire_at}:R>"

        view = CodeDeliveryChoiceView(
            code=code,
            reward_name=reward_name,
            max_uses=max_uses,
            expire_at=expire_at,
        )
        await interaction.followup.send(
            f"✅ **สร้างโค้ด `{code}` เรียบร้อยแล้วฮับ!**\n"
            f"🎁 **ของรางวัล:** {reward_name}\n"
            f"👥 **จำกัดสิทธิ์:** {limit_desc} | ⏳ **หมดอายุ:** {expire_desc}\n\n"
            f"👇 **เลือกได้เลยว่าจะให้ป๋มโพสต์แจก หรือพี่จะคัดลอกไปแจกเองคับ:**",
            view=view,
            ephemeral=True,
        )


class CodeDeliveryChoiceView(discord.ui.View):
    def __init__(self, code: str, reward_name: str, max_uses: int, expire_at: int) -> None:
        super().__init__(timeout=300)
        self.code = code
        self.reward_name = reward_name
        self.max_uses = max_uses
        self.expire_at = expire_at

    @discord.ui.button(label="📋 เก็บไว้คัดลอกเอง", style=discord.ButtonStyle.secondary)
    async def copy_only(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.edit_message(
            content=f"📋 **ก๊อปปี้โค้ดไปแจกเองได้เลยคับ (ป๋มไม่ได้โพสต์ลงห้องสาธารณะนะ):**\n```{self.code}```",
            view=None,
        )

    @discord.ui.button(label="🌱 ให้พร่ำพูนโพสต์แจก", style=discord.ButtonStyle.success)
    async def post_by_prampoon(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.defer(ephemeral=True)
        channel = interaction.client.get_channel(ANNOUNCE_CODE_CHANNEL_ID)
        if channel is None:
            try:
                channel = await interaction.client.fetch_channel(ANNOUNCE_CODE_CHANNEL_ID)
            except discord.HTTPException:
                channel = None

        if not isinstance(channel, discord.abc.Messageable):
            await interaction.followup.send(
                f"❌ ป๋มหาห้อง <#{ANNOUNCE_CODE_CHANNEL_ID}> ไม่เจอหรือไม่มีสิทธิ์ส่งข้อความคับ",
                ephemeral=True,
            )
            return

        limit_text = f"{self.max_uses} คนแรกเท่านั้น!" if self.max_uses > 0 else "ไม่จำกัดจำนวนคน"
        expire_text = f"<t:{self.expire_at}:R>" if self.expire_at > 0 else "ไม่มีวันหมดอายุ"

        embed = discord.Embed(
            title="🌱 พร่ำพูนแจกโค้ดค้าบ!",
            description=(
                "แง้วว~ ป๋มเอาโค้ดมาแจกฮับ! รีบเอาไปกรอกที่ห้องช่องทางเติมเงิน กดปุ่ม **[ 🎁 ใส่โค้ด ]** ก่อนหมดเวลาหรือสิทธิ์เต็มน้า~\n\n"
                f"🎟️ **โค้ด:** `{self.code}`\n"
                f"🎁 **ของรางวัล:** {self.reward_name}\n"
                f"👥 **จำนวนจำกัด:** {limit_text}\n"
                f"⏳ **หมดเขต:** {expire_text}"
            ),
            color=0x57F287,
        )
        embed.set_footer(text="STARBLOCKTOWN SMP • พร่ำพูนแจกโค้ดค้าบ")

        await channel.send(embed=embed)
        await interaction.edit_original_response(
            content=f"✅ **ป๋มโพสต์แจกโค้ด `{self.code}` ลงห้อง <#{ANNOUNCE_CODE_CHANNEL_ID}> เรียบร้อยแล้วฮับ!**",
            view=None,
        )


class RewardCategorySelect(discord.ui.Select):
    def __init__(self) -> None:
        options = [
            discord.SelectOption(label=v["label"], description=v["desc"], value=k)
            for k, v in REWARD_CATEGORIES.items()
        ]
        super().__init__(
            placeholder="🎁 เลือกหมวดของรางวัลที่จะใส่ในโค้ด...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(CreateCodeModal(category_key=self.values[0]))


class PrampoonCodePanelView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(
        label="➕ สร้างโค้ดใหม่",
        style=discord.ButtonStyle.success,
        custom_id="prampoon:admin_create_code_btn",
    )
    async def open_reward_picker(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ เฉพาะพี่แอดมินเท่านั้นที่กดสร้างโค้ดได้นะคับ!", ephemeral=True)
            return

        picker_view = discord.ui.View(timeout=120)
        picker_view.add_item(RewardCategorySelect())
        await interaction.response.send_message(
            "🎁 **เลือกหมวดของรางวัลที่อยากให้คนใส่โค้ดได้รับได้เลยคับ:**",
            view=picker_view,
            ephemeral=True,
        )


async def ensure_code_panel(bot: discord.Client, force_recreate: bool = False) -> None:
    if not CODE_PANEL_CHANNEL_ID:
        return
    ch = bot.get_channel(CODE_PANEL_CHANNEL_ID)
    if ch is None:
        try:
            ch = await bot.fetch_channel(CODE_PANEL_CHANNEL_ID)
        except discord.HTTPException:
            ch = None
    if not isinstance(ch, discord.abc.Messageable):
        return

    if bot.user and hasattr(ch, "history"):
        try:
            async for msg in ch.history(limit=15):
                if msg.author.id == bot.user.id and msg.components:
                    has_btn = any(
                        getattr(comp, "custom_id", None) == "prampoon:admin_create_code_btn"
                        for row in msg.components
                        for comp in getattr(row, "children", [])
                    )
                    if has_btn:
                        if not force_recreate:
                            return
                        try:
                            await msg.delete()
                        except discord.HTTPException:
                            pass
        except discord.HTTPException:
            pass

    await ch.send(embed=build_code_panel_embed(), view=PrampoonCodePanelView())


def register_code_commands(bot: discord.Client, tree: app_commands.CommandTree) -> None:
    @tree.command(name="setup_code_panel", description="ส่งแผงสร้างโค้ดรางวัลของพร่ำพูนลงห้องแผงควบคุม (เฉพาะแอดมิน)")
    @app_commands.default_permissions(administrator=True)
    async def setup_code_panel(interaction: discord.Interaction) -> None:
        if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ เฉพาะพี่แอดมินเท่านั้นที่ใช้คำสั่งนี้ได้นะคับ!", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        await ensure_code_panel(bot, force_recreate=True)
        await interaction.followup.send(
            f"✅ ส่งแผงสร้างโค้ดไปที่ <#{CODE_PANEL_CHANNEL_ID}> เรียบร้อยแล้วฮับ!",
            ephemeral=True,
        )
