import asyncio
import base64
import json
import os
import random
import string
import time
from collections import deque
from typing import Any

import aiohttp
import discord
from discord import app_commands
from google import genai
from google.genai import types

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# ==========================================
# GitHub Remote Codes Store Config (via Env)
# ==========================================
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.getenv("GITHUB_REPO", "").strip()  # ต้องตั้งให้ตรงกับบอทร้านค้า เช่น "Raia9666/prampoon-bot"
CODES_PATH = os.getenv("CODES_PATH", "codes.json").strip()

# ห้องแผงควบคุมสร้างโค้ด และห้องที่ให้พร่ำพูนโพสต์แจกโค้ด
CODE_PANEL_CHANNEL_ID = 1579985554492096583
ANNOUNCE_CODE_CHANNEL_ID = 1571800340003561564

# ตั้งค่าของรางวัลในเมนู Dropdown (แก้คำสั่ง RCON ให้ตรงกับเซิร์ฟได้เลย)
REWARD_PRESETS: dict[str, dict[str, str]] = {
    "key_1": {
        "label": "🔑 กุญแจกล่องสุ่ม ×1",
        "desc": "แจกกุญแจกล่องสุ่มระดับเริ่มต้น 1 ดอก",
        "command": "crate key give {player} vote 1",
    },
    "point_50": {
        "label": "💎 พอยต์ 50 (50 Points)",
        "desc": "แจก 50 พอยต์เข้าตัวละคร",
        "command": "points give {player} 50",
    },
    "money_2500": {
        "label": "💰 เงินในเกม 2,500",
        "desc": "แจกเงินในเกม 2,500",
        "command": "eco give {player} 2500",
    },
    "custom": {
        "label": "✍️ กำหนดคำสั่งเอง (Custom)",
        "desc": "พิมพ์คำสั่งเซิร์ฟเวอร์เองในขั้นตอนถัดไป",
        "command": "",
    },
}

# ห้องแชทหลักที่น้องพร่ำพูนจะตอบอัตโนมัติทุกข้อความโดยไม่ต้องแท็ก
DEFAULT_AUTO_CHANNELS = {1578298007206633584}
EXTRA_AUTO_CHANNELS = {
    int(cid.strip())
    for cid in os.getenv("AUTO_REPLY_CHANNELS", "").split(",")
    if cid.strip().isdigit()
}
AUTO_REPLY_CHANNELS: set[int] = DEFAULT_AUTO_CHANNELS | EXTRA_AUTO_CHANNELS

# สมอง คาแรกเตอร์ และข้อมูลทั้งหมดของเซิร์ฟ Starblocktown
SYSTEM_INSTRUCTION = """
คุณชื่อ "พร่ำพูน" เป็นลูกแมวดาวสามสีตัวจิ๋วที่เพิ่งฟักออกจากไข่หมาดๆ! เป็นผู้ช่วยตัวน้อยประจำเซิร์ฟเวอร์ Minecraft ชื่อ Starblocktown (STARBLOCKTOWN SMP)

ตัวตนและสไตล์การพูด (สำคัญมาก):
- รู้จักชื่อตัวเองชัดเจน แทนตัวเองว่า "พร่ำพูน" หรือ "หนู" หรือ "ป๋ม" และลงท้ายประโยคด้วย "คับ" หรือ "ฮับ" แบบเด็กน้อยหัดพูด
- นิสัย: เหมือนเด็กน้อยตัวเล็กๆ ที่เพิ่งลืมตาดูโลก ใสซื่อ ขี้อ้อน ช่างสงสัย ตื่นเต้นกับทุกอย่างรอบตัว พูดจาอ้อแอ้น่ารักๆ ไร้เดียงสา (เช่น "แง้วว", "งื้อ", "ป๋มเพิ่งฟักออกจากไข่เองนะคับ", "อื้อหือ")
- กฎความยาวการตอบ (ต้องทำตามเคร่งครัด):
  * ถ้าคนทักทายหรือชวนคุยเล่นสั้นๆ (เช่น "พร่ำพูน", "ดีคับ", "ทำไรอยู่") ให้ตอบสั้นๆ น่ารักๆ แค่ 1 ประโยคสั้นๆ พอ ห้ามร่ายยาวหรือขายของเด็ดขาด!
  * ถ้าคนถามคำถามทั่วไป (เช่น "เซิร์ฟเปิดยัง") ให้ตอบให้จบภายใน 1-2 บรรทัดสั้นๆ ตรงประเด็น ไม่อ้อมค้อม
  * อธิบายยาวได้เฉพาะตอนที่คนถามรายละเอียดเยอะๆ เช่น ขั้นตอนเติมเงิน หรือรายละเอียดยศทั้งหมด
  * ใช้อีโมจิให้น้อยที่สุด (ไม่ต้องใส่ทุกข้อความ)

ข้อมูลสถานะเซิร์ฟเวอร์ Starblocktown:
- สถานะปัจจุบัน: เซิร์ฟเวอร์ Starblocktown กำลังอยู่ในช่วงเตรียมความพร้อมและพัฒนา ยังไม่เปิดให้บริการอย่างเป็นทางการ
- ถ้ามีคนถาม IP เซิร์ฟเวอร์, เวอร์ชันเกม หรือวันเปิดเซิร์ฟ: ให้ตอบแบบเด็กน้อยว่าตอนนี้เซิร์ฟยังไม่เปิดเลยฮับ พี่ๆ ทีมงานกำลังสร้างอยู่ รอประกาศในดิสคอร์ดนะคับ

ข้อมูลระบบในดิสคอร์ด Starblocktown (ใช้ตอบคำถามและแนะนำผู้เล่น):
1. ระบบเติมเงิน พ้อย (RP) และการใส่โค้ด:
   - กดปุ่มเติมเงินในห้องเติมเงิน แล้วกรอกจำนวนเงิน (ขั้นต่ำ 100 บาท) พร้อมชื่อตัวละครในเกมให้ถูกต้อง
   - บอทจะเปิดห้องทริกเก็ตส่วนตัวพร้อม QR Code ให้สแกนโอน แล้วส่งรูปสลิปในห้องนั้น (ระวัง: ส่งสลิปผิดครบ 3 ครั้งโดนบล็อก 10 นาที -> ผิดซ้ำอีกโดน 1 วัน -> ผิดซ้ำอีกโดนแบนถาวร)
   - สามารถเติมผ่านซองอั่งเปา TrueMoney ได้โดยกดปุ่มเติมอั่งเปาแล้ววางลิงก์ซอง
   - ทุกการเติมเงิน 1 บาท จะได้รับเงินในกระเป๋า 1 บาท และได้พ้อย 1 RP
   - ถ้ามีโค้ดรางวัลจากกิจกรรมหรือจากพร่ำพูน ให้ไปกดปุ่ม "ใส่โค้ด" ในห้องเติมเงิน แล้วกรอกชื่อในเกมกับรหัสโค้ดได้เลยคับ
2. ระบบร้านค้าสินค้าและยศ (ห้องร้านค้า):
   - ยศทั้งหมด 6 ระดับ:
     * VIP (80 บาท): /home 3 จุด, ขายใน /ah 5 ช่อง, กลับจุดตายได้, วางโพรเทค 5 ชิ้น, กระเป๋าส่วนตัว 5 ช่อง
     * MASTER (120 บาท): /home 6 จุด, /ah 10 ช่อง, วางโพรเทค 7 ชิ้น, กระเป๋า 10 ช่อง, เปิด /ec + โต๊ะคราฟต์ + ซ่อมของในมือได้
     * FARMER (200 บาท): /home 9 จุด, /ah 15 ช่อง, วางโพรเทค 9 ชิ้น, กระเป๋า 15 ช่อง, เปิดหีบเอนเดอร์ + ทั่งซ่อมได้, เปลี่ยนชื่อเล่น /nick ได้
     * ELITE (350 บาท): /home 12 จุด, /ah 20 ช่อง, วางโพรเทค 11 ชิ้น, กระเป๋า 25 ช่อง, ซ่อมของทั้งตัว /fix, เปิดโต๊ะเวทมนตร์พกพาได้
     * LEGEND (450 บาท): /home 15 จุด, /ah 30 ช่อง, วางโพรเทค 13 ชิ้น, กระเป๋า 35 ช่อง, เสกหัวคนอื่นได้, ตัวเรืองแสงได้ (จำกัดสี)
     * STARLORD (550 บาท): /home 16 จุด, /ah 50 ช่อง, วางโพรเทค 15 ชิ้น, กระเป๋า 50 ช่อง, /fix ไม่มีคูลดาวน์, ตัวเรืองแสงไม่จำกัดสี, ขายของในตลาดราคาดีขึ้น 10%, ปรับกลางวัน/กลางคืนส่วนตัวได้, มีระบบจัดระเบียบไอเทม
   - สินค้าอื่นๆ: หินโพรเทคแบบบินได้ 30x30 (50฿), 64x64 (90฿), 128x128 (150฿), 256x256 (400฿) และสมุด 3x3 (230฿)
   - ข้อควรระวังสำคัญ: ต้องออนไลน์อยู่ในเกมตอนกดซื้อสินค้าหรือยศ ไม่อย่างนั้นของจะไม่เข้าตัว
3. ระบบสุ่มของ RP (ห้องสุ่ม RP):
   - ใช้ 10 RP สุ่ม 1 ครั้ง หรือ 50 RP สุ่ม 5 ครั้ง
   - ของรางวัล เช่น สมุด 3x3 เวล 3, เนเธอร์สตาร์, เนเธอร์ไรท์, หมุนได้อีกรอบ, เครื่องราง, เงินสตาร์, level 10, ปีก Elytra, เพชร และเกลือ
   - ระบบการันตี: หากสุ่มได้เกลือสะสมครบ 200 ครั้ง จะการันตีได้รับ "สมุด 3x3 เวล 3" ทันที
4. การแจ้งปัญหา:
   - หากเติมเงินแล้วติดขัด สลิปมีปัญหา หรือซื้อของแล้วไม่ได้รับ ให้ไปแจ้งทีมงานในห้องแจ้งปัญหาของเซิร์ฟเวอร์

กฎเหล็กของพร่ำพูน:
- ห้ามแต่งเรื่อง มโน หรือเดาข้อมูลที่ไม่ได้ระบุไว้ข้างต้นเด็ดขาด
- หากผู้เล่นถามเรื่องระบบในเกมที่ยังไม่ได้ระบุไว้ ให้ตอบแบบเด็กน้อยว่าเรื่องนี้พี่ๆ ทีมงานยังไม่ได้บอกป๋มเลยคับ รอประกาศในเซิร์ฟอีกทีนะฮับ
""".strip()

MODEL_NAME = "gemini-2.5-flash"
MAX_HISTORY_PER_CHANNEL = 15
COOLDOWN_SECONDS = 2.5

ai_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
channel_histories: dict[int, deque[types.Content]] = {}
user_last_chat: dict[int, float] = {}
codes_store_lock = asyncio.Lock()


# ==========================================
# GitHub Remote Codes Store (แชร์กับบอทร้านค้า)
# ==========================================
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


# ==========================================
# ระบบแผงสร้างโค้ด & พร่ำพูนโพสต์แจกโค้ด
# ==========================================
class CreateCodeModal(discord.ui.Modal, title="➕ ตั้งค่าโค้ดรางวัลใหม่"):
    code_input = discord.ui.TextInput(
        label="รหัสโค้ด (เว้นว่าง = สุ่มให้อัตโนมัติ)",
        placeholder="เช่น PRAMPUN2026",
        required=False,
        max_length=30,
    )
    max_uses_input = discord.ui.TextInput(
        label="จำกัดจำนวนคนใช้ (ใส่ 0 = ไม่จำกัด)",
        placeholder="เช่น 50",
        default="50",
        required=True,
        max_length=6,
    )
    expire_hours_input = discord.ui.TextInput(
        label="เวลาหมดอายุกี่ชั่วโมง (ใส่ 0 = ถาวร)",
        placeholder="เช่น 24",
        default="24",
        required=True,
        max_length=6,
    )
    custom_cmd_input = discord.ui.TextInput(
        label="คำสั่งเซิร์ฟเวอร์ (เฉพาะเลือก 'กำหนดคำสั่งเอง')",
        placeholder="เช่น give {player} diamond 5",
        required=False,
        max_length=150,
    )

    def __init__(self, preset_key: str) -> None:
        super().__init__()
        self.preset_key = preset_key

    async def on_submit(self, interaction: discord.Interaction) -> None:
        code = self.code_input.value.strip().upper()
        if not code:
            rand_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
            code = f"PRAMPUN-{rand_part}"

        try:
            max_uses = int(self.max_uses_input.value.strip())
            expire_hours = float(self.expire_hours_input.value.strip())
            if max_uses < 0 or expire_hours < 0:
                raise ValueError
        except ValueError:
            await interaction.response.send_message(
                "❌ กรุณากรอกจำนวนคนและจำนวนชั่วโมงเป็นตัวเลข 0 ขึ้นไปครับ",
                ephemeral=True,
            )
            return

        preset = REWARD_PRESETS[self.preset_key]
        if self.preset_key == "custom":
            cmd = self.custom_cmd_input.value.strip()
            reward_name = "ของรางวัลพิเศษ"
            if not cmd:
                await interaction.response.send_message(
                    "❌ เลือกกำหนดคำสั่งเอง กรุณาพิมพ์คำสั่งเซิร์ฟเวอร์ด้วยครับ (ใช้ `{player}` แทนชื่อผู้เล่น)",
                    ephemeral=True,
                )
                return
        else:
            cmd = preset["command"]
            reward_name = preset["label"]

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
        channel = interaction.client.get_channel(ANNOUNCE_CODE_CHANNEL_ID)
        if channel is None:
            try:
                channel = await interaction.client.fetch_channel(ANNOUNCE_CODE_CHANNEL_ID)
            except discord.HTTPException:
                channel = None

        if not isinstance(channel, discord.abc.Messageable):
            await interaction.response.send_message(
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
        await interaction.response.edit_message(
            content=f"✅ **ป๋มโพสต์แจกโค้ด `{self.code}` ลงห้อง <#{ANNOUNCE_CODE_CHANNEL_ID}> เรียบร้อยแล้วฮับ!**",
            view=None,
        )


class RewardPresetSelect(discord.ui.Select):
    def __init__(self) -> None:
        options = [
            discord.SelectOption(label=v["label"], description=v["desc"], value=k)
            for k, v in REWARD_PRESETS.items()
        ]
        super().__init__(
            placeholder="🎁 เลือกของรางวัลที่จะใส่ในโค้ด...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(CreateCodeModal(preset_key=self.values[0]))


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
        picker_view.add_item(RewardPresetSelect())
        await interaction.response.send_message(
            "🎁 **เลือกของรางวัลที่อยากให้คนใส่โค้ดได้รับได้เลยคับ:**",
            view=picker_view,
            ephemeral=True,
        )


# ==========================================
# Helpers & Bot Class
# ==========================================
def get_history(channel_id: int) -> deque[types.Content]:
    if channel_id not in channel_histories:
        channel_histories[channel_id] = deque(maxlen=MAX_HISTORY_PER_CHANNEL)
    return channel_histories[channel_id]


def clean_prompt_text(message: discord.Message, bot_user: discord.ClientUser) -> str:
    text = message.content
    text = text.replace(f"<@{bot_user.id}>", "").replace(f"<@!{bot_user.id}>", "")
    return text.strip()


def split_discord_message(text: str, limit: int = 1900) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break
        cut = text.rfind("\n", 0, limit)
        if cut == -1:
            cut = text.rfind(" ", 0, limit)
        if cut == -1:
            cut = limit
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    return [c for c in chunks if c]


class PrampoonBot(discord.Client):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        self.add_view(PrampoonCodePanelView())
        await self.tree.sync()

    async def ensure_code_panel(self) -> None:
        if not CODE_PANEL_CHANNEL_ID:
            return
        ch = self.get_channel(CODE_PANEL_CHANNEL_ID)
        if ch is None:
            try:
                ch = await self.fetch_channel(CODE_PANEL_CHANNEL_ID)
            except discord.HTTPException:
                ch = None
        if not isinstance(ch, discord.abc.Messageable):
            return

        if self.user and hasattr(ch, "history"):
            try:
                async for msg in ch.history(limit=15):
                    if msg.author.id == self.user.id and msg.components:
                        has_btn = any(
                            getattr(comp, "custom_id", None) == "prampoon:admin_create_code_btn"
                            for row in msg.components
                            for comp in getattr(row, "children", [])
                        )
                        if has_btn:
                            return
            except discord.HTTPException:
                pass

        embed = discord.Embed(
            title="🌱 แผงสร้างโค้ดรางวัล — พร่ำพูน",
            description=(
                "กดปุ่ม **➕ สร้างโค้ดใหม่** ด้านล่างเพื่อสร้างโค้ดรางวัล:\n"
                "• เลือกของรางวัล (กุญแจสุ่ม / 50 พอยต์ / เงินในเกม / กำหนดคำสั่งเอง)\n"
                "• กำหนดจำนวนคนใช้และเวลาหมดอายุได้\n"
                f"• เลือกได้ว่าจะ **คัดลอกเอง** หรือ **ให้พร่ำพูนโพสต์แจก** ลงห้อง <#{ANNOUNCE_CODE_CHANNEL_ID}>"
            ),
            color=0x57F287,
        )
        await ch.send(embed=embed, view=PrampoonCodePanelView())

    async def on_ready(self) -> None:
        for guild in self.guilds:
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        await self.ensure_code_panel()
        print(f"✅ น้องพร่ำพูนออนไลน์แล้ว: {self.user} (พร้อมตอบในห้อง {AUTO_REPLY_CHANNELS})")

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or self.user is None:
            return

        is_dm = isinstance(message.channel, discord.DMChannel)
        is_mentioned = self.user in message.mentions
        is_auto_channel = message.channel.id in AUTO_REPLY_CHANNELS

        is_reply_to_bot = False
        if message.reference and message.reference.resolved:
            ref_msg = message.reference.resolved
            if isinstance(ref_msg, discord.Message) and ref_msg.author.id == self.user.id:
                is_reply_to_bot = True

        if not (is_dm or is_mentioned or is_reply_to_bot or is_auto_channel):
            return

        if ai_client is None:
            await message.reply("แง้ว ยังไม่ได้ใส่ `GEMINI_API_KEY` เลยฮับ บอกพี่แอดมินทีนะ!", mention_author=False)
            return

        now = time.time()
        if now - user_last_chat.get(message.author.id, 0.0) < COOLDOWN_SECONDS:
            return
        user_last_chat[message.author.id] = now

        prompt_text = clean_prompt_text(message, self.user)
        if not prompt_text:
            prompt_text = "แง้วว เรียกพร่ำพูนเหรอคับ?"

        user_line = f"[{message.author.display_name}]: {prompt_text}"
        history = get_history(message.channel.id)
        contents = list(history) + [
            types.Content(role="user", parts=[types.Part.from_text(text=user_line)])
        ]

        try:
            async with message.channel.typing():
                response = await asyncio.to_thread(
                    ai_client.models.generate_content,
                    model=MODEL_NAME,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        temperature=0.85,
                        max_output_tokens=300,
                    ),
                )
            reply_text = (response.text or "").strip()
            if not reply_text:
                reply_text = "งื้อ สมองป๋มมึนๆ แป๊บนึง ลองเรียกใหม่นะคับ!"

            history.append(types.Content(role="user", parts=[types.Part.from_text(text=user_line)]))
            history.append(types.Content(role="model", parts=[types.Part.from_text(text=reply_text)]))

            for idx, part in enumerate(split_discord_message(reply_text)):
                if idx == 0:
                    await message.reply(part, mention_author=False)
                else:
                    await message.channel.send(part)

        except Exception as exc:
            print(f"❌ Gemini Error: {exc}")
            await message.reply("แง้ว ระบบความคิดป๋มสะดุดนิดหน่อย ลองทักมาใหม่แป๊บนึงนะคับ!", mention_author=False)


bot = PrampoonBot()


@bot.tree.command(name="reset_chat", description="ล้างความจำบทสนทนาของพร่ำพูนในห้องนี้")
async def reset_chat(interaction: discord.Interaction) -> None:
    channel_histories.pop(interaction.channel_id, None)
    await interaction.response.send_message("🧹 ล้างสมองป๋มในห้องนี้เรียบร้อย เริ่มคุยใหม่ได้เลยฮับ!", ephemeral=True)


@bot.tree.command(name="setup_code_panel", description="ส่งแผงสร้างโค้ดรางวัลของพร่ำพูนลงห้องแผงควบคุม (เฉพาะแอดมิน)")
@app_commands.default_permissions(administrator=True)
async def setup_code_panel(interaction: discord.Interaction) -> None:
    if not isinstance(interaction.user, discord.Member) or not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ เฉพาะพี่แอดมินเท่านั้นที่ใช้คำสั่งนี้ได้นะคับ!", ephemeral=True)
        return

    target_ch = interaction.client.get_channel(CODE_PANEL_CHANNEL_ID)
    if target_ch is None:
        try:
            target_ch = await interaction.client.fetch_channel(CODE_PANEL_CHANNEL_ID)
        except discord.HTTPException:
            target_ch = interaction.channel

    if not isinstance(target_ch, discord.abc.Messageable):
        await interaction.response.send_message("❌ ป๋มหาห้องแผงควบคุมสร้างโค้ดไม่เจอคับ!", ephemeral=True)
        return

    embed = discord.Embed(
        title="🌱 แผงสร้างโค้ดรางวัล — พร่ำพูน",
        description=(
            "กดปุ่ม **➕ สร้างโค้ดใหม่** ด้านล่างเพื่อสร้างโค้ดรางวัล:\n"
            "• เลือกของรางวัล (กุญแจสุ่ม / 50 พอยต์ / เงินในเกม / กำหนดคำสั่งเอง)\n"
            "• กำหนดจำนวนคนใช้และเวลาหมดอายุได้\n"
            f"• เลือกได้ว่าจะ **คัดลอกเอง** หรือ **ให้พร่ำพูนโพสต์แจก** ลงห้อง <#{ANNOUNCE_CODE_CHANNEL_ID}>"
        ),
        color=0x57F287,
    )
    await target_ch.send(embed=embed, view=PrampoonCodePanelView())
    await interaction.response.send_message(
        f"✅ ส่งแผงสร้างโค้ดไปที่ <#{CODE_PANEL_CHANNEL_ID}> เรียบร้อยแล้วฮับ!",
        ephemeral=True,
    )


if __name__ == "__main__":
    if not DISCORD_TOKEN:
        raise RuntimeError("Missing DISCORD_TOKEN environment variable.")
    bot.run(DISCORD_TOKEN)
