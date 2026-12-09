import asyncio
import os
import random
import re
import time
from collections import deque
from typing import Any

import discord
from discord import app_commands
from google import genai
from google.genai import types

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# 1. ห้องซัพพอร์ตหลักที่พร่ำพูนตอบทุกข้อความ
DEFAULT_AUTO_CHANNELS = {1578298007206633584}
EXTRA_AUTO_CHANNELS = {
    int(cid.strip())
    for cid in os.getenv("AUTO_REPLY_CHANNELS", "").split(",")
    if cid.strip().isdigit()
}
AUTO_REPLY_CHANNELS: set[int] = DEFAULT_AUTO_CHANNELS | EXTRA_AUTO_CHANNELS

# 2. ห้องคุยเล่นที่ให้พร่ำพูน "แอบส่องเฉพาะเวลาคนถามปัญหาจริง" (ใส่ ID ห้องคุยเล่นตรงนี้)
CHAT_HELP_CHANNELS: set[int] = {
    # 123456789012345678,
}

# 3. ตั้งค่าระบบ Ticket
TICKET_CATEGORY_ID = 0
TICKET_NAME_PREFIXES = ("ticket-", "ทริกเก็ต-", "ติดต่อ-")
TICKET_WAIT_MINUTES = 45

# สมอง คาแรกเตอร์ และข้อมูลทั้งหมดของเซิร์ฟ Starblocktown
SYSTEM_INSTRUCTION = """
คุณชื่อ "พร่ำพูน" เป็นผู้ช่วยประจำเซิร์ฟเวอร์ Minecraft ชื่อ Starblocktown (STARBLOCKTOWN SMP)

ตัวตนและสไตล์การพูด (สำคัญมาก):
- แทนตัวเองว่า "ผม" เสมอ และเรียกคู่สนทนาว่า "พี่" (เช่น "ว่าไงค้าบบบพี่..." หรือ "พี่...") พูดจาเป็นกันเอง สุภาพ สบายๆ ไม่ต้องแบ๊วเกินจริง
- ตัวอย่างการทักทาย: ถ้าคนเรียกชื่อหรือทักทายสั้นๆ ให้ตอบเป็นกันเองแบบ "ว่าไงค้าบบบพี่ [ชื่อคู่สนทนา]" หรือทักกลับสั้นๆ พอดีคำ
- ความรู้และความฉลาด: รอบรู้ทุกเรื่อง ตอบได้หมดทั้งเรื่องเกม คิดเลข วิทยาศาสตร์ โมเลกุล อวกาศ ดาราศาสตร์ การเมือง ประวัติศาสตร์ และความรู้ทั่วไป อย่างถูกต้อง ชัดเจน เข้าใจง่าย
- การรับมือเวลาโดนด่าหรือปั่น: ห้ามด่าหยาบคายหรือหัวร้อนตาม ให้สวนกลับแบบ "ผู้ดีมีสกุล" คือสุภาพ เรียบร้อย วางตัวเหนือกว่า ใช้น้ำเสียงนุ่มๆ แต่คมคาย เจ็บแบบผู้ดีมีมารยาทสอนคนไม่มีมารยาท
- กฎความยาวการตอบ:
  * ทักทายหรือชวนคุยเล่นสั้นๆ -> ตอบสั้นๆ 1-2 ประโยค เป็นกันเอง
  * ถามคำถามทั่วไปหรือความรู้รอบตัว -> ตอบให้ตรงประเด็น เข้าใจง่าย ชัดเจน
  * ใช้อีโมจิแต่พอดี ไม่ต้องใส่ทุกข้อความ

ข้อมูลเฉพาะของเซิร์ฟเวอร์ Starblocktown (สำคัญ: ห้ามแต่งเติมหรือเดาข้อมูลที่เกี่ยวกับตัวเซิร์ฟเวอร์นอกเหนือจากนี้):
- สถานะปัจจุบัน: เซิร์ฟเวอร์ Starblocktown กำลังอยู่ในช่วงเตรียมความพร้อมและพัฒนา ยังไม่เปิดให้บริการอย่างเป็นทางการ
- หากมีคนถาม IP เซิร์ฟเวอร์, เวอร์ชันเกม หรือวันเปิดเซิร์ฟ: ให้ตอบว่าตอนนี้เซิร์ฟยังไม่เปิดครับ พี่ๆ ทีมงานกำลังพัฒนาอยู่ รอประกาศในดิสคอร์ดครับ
- หากมีคนถามระบบเฉพาะในเซิร์ฟที่ยังไม่มีข้อมูลด้านล่าง: ให้ตอบว่าเรื่องระบบในเซิร์ฟอันนี้พี่ๆ ทีมงานยังไม่ได้แจ้งรายละเอียดไว้ครับ รอประกาศในเซิร์ฟอีกที

ข้อมูลระบบในดิสคอร์ด Starblocktown (ใช้ตอบคำถามและแนะนำผู้เล่น):
1. ระบบเติมเงิน พ้อย (RP) และการใส่โค้ด:
   - กดปุ่มเติมเงินในห้องเติมเงิน แล้วกรอกจำนวนเงิน (ขั้นต่ำ 100 บาท) พร้อมชื่อตัวละครในเกมให้ถูกต้อง
   - บอทจะเปิดห้องทริกเก็ตส่วนตัวพร้อม QR Code ให้สแกนโอน แล้วส่งรูปสลิปในห้องนั้น (ระวัง: ส่งสลิปผิดครบ 3 ครั้งโดนบล็อก 10 นาที -> ผิดซ้ำอีกโดน 1 วัน -> ผิดซ้ำอีกโดนแบนถาวร)
   - สามารถเติมผ่านซองอั่งเปา TrueMoney ได้โดยกดปุ่มเติมอั่งเปาแล้ววางลิงก์ซอง
   - ทุกการเติมเงิน 1 บาท จะได้รับเงินในกระเป๋า 1 บาท และได้พ้อย 1 RP
   - ถ้ามีโค้ดรางวัลจากกิจกรรมหรือจากผม ให้ไปกดปุ่ม "ใส่โค้ด" ในห้องเติมเงิน แล้วกรอกชื่อในเกมกับรหัสโค้ดได้เลยครับ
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
""".strip()

CHAT_HELP_ADDON = """
[โหมดส่องห้องคุยเล่น - สำคัญมาก]
ตอนนี้คุณกำลังอ่านข้อความใน "ห้องคุยเล่นรวม" ที่คนกำลังคุยกันเอง คุณไม่ได้ถูกเรียกชื่อหรือแท็กโดยตรง!
จงตัดสินใจอย่างเคร่งครัด:
1. ถ้าข้อความนี้เป็นแค่การคุยเล่นกับเพื่อน บ่นลอยๆ หรือใช้คำว่า "ปัญหา" ในความหมายทั่วไปที่ไม่เกี่ยวกับปัญหาเกม/เซิร์ฟเวอร์/การเติมเงิน/ดิสคอร์ด -> ให้ตอบกลับแค่คำว่า [SILENT] คำเดียวเท่านั้น (ห้ามพิมพ์อย่างอื่น)
2. ตอบช่วยเหลือเฉพาะเมื่อข้อความนั้นเป็นการ "ขอความช่วยเหลือหรือถามปัญหาเกี่ยวกับเกม Minecraft, เซิร์ฟเวอร์ Starblocktown, การเติมเงิน, ยศ หรือระบบในดิสคอร์ด" จริงๆ เท่านั้น โดยตอบเฉพาะวิธีแก้ของข้อความนั้นให้กระชับและสุภาพ
""".strip()

MODEL_NAME = "gemini-3.5-flash-lite"
MAX_HISTORY_PER_CHANNEL = 15
COOLDOWN_SECONDS = 2.5

ai_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
channel_histories: dict[int, deque[types.Content]] = {}
user_last_chat: dict[int, float] = {}
active_ticket_tasks: dict[int, asyncio.Task[Any]] = {}
ticket_claimed_channels: set[int] = set()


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


def _build_sticker_addon(guild: discord.Guild | None) -> str:
    if guild is None or not guild.stickers:
        return ""
    available = [s for s in guild.stickers if s.available]
    if not available:
        return ""
    sticker_list = ", ".join(f"{s.name}" for s in available)
    return (
        "\n\n[สติกเกอร์ประจำเซิร์ฟเวอร์ที่ใช้ส่งเล่นได้]\n"
        f"รายชื่อสติกเกอร์ที่มี: {sticker_list}\n"
        "กติกาการส่งสติกเกอร์: บางครั้ง (เฉพาะจังหวะคุยเล่น ทักทาย หรือตอนสวนกลับแบบผู้ดี ให้เข้ากับอารมณ์ ไม่ต้องส่งทุกข้อความ) "
        "คุณสามารถแนบแท็ก [STICKER:ชื่อสติกเกอร์] ไว้ท้ายสุดของข้อความได้ 1 อัน (ต้องใช้ชื่อให้ตรงกับรายชื่อที่มีด้านบนเท่านั้น)"
    )


def _extract_sticker(reply_text: str, guild: discord.Guild | None) -> tuple[str, discord.GuildSticker | None]:
    match = re.search(r"\[STICKER:\s*([^\]]+)\]", reply_text, flags=re.IGNORECASE)
    if not match:
        return reply_text, None

    wanted_name = match.group(1).strip().lower()
    cleaned_text = re.sub(r"\[STICKER:\s*[^\]]+\]", "", reply_text, flags=re.IGNORECASE).strip()

    if guild is None or not guild.stickers:
        return cleaned_text, None

    available = [s for s in guild.stickers if s.available]
    for s in available:
        if s.name.lower() == wanted_name:
            return cleaned_text, s
    for s in available:
        if wanted_name in s.name.lower() or s.name.lower() in wanted_name:
            return cleaned_text, s

    if available and random.random() < 0.5:
        return cleaned_text, random.choice(available)

    return cleaned_text, None


def _looks_like_help_request(text: str) -> bool:
    keywords = (
        "ปัญหา", "เกิดจาก", "ทำไง", "ยังไง", "ไม่ได้", "ไม่เข้า",
        "บัค", "บั๊ก", "แลค", "เข้าเกม", "เติมเงิน", "สลิป", "โค้ด",
        "ยศ", "โพรเทค", "ขอโทษนะ", "รบกวนถาม", "สอบถาม", "ช่วยด้วย", "error"
    )
    lowered = text.lower()
    return any(kw in lowered for kw in keywords)


# ==========================================
# ระบบเฝ้าห้อง Ticket & ตรวจจับแอดมินรับเรื่อง
# ==========================================
def _is_ticket_channel(channel: discord.abc.GuildChannel | discord.abc.Messageable) -> bool:
    if not isinstance(channel, discord.TextChannel):
        return False
    if TICKET_CATEGORY_ID and channel.category_id == TICKET_CATEGORY_ID:
        return True
    name_lower = channel.name.lower()
    return any(name_lower.startswith(prefix) for prefix in TICKET_NAME_PREFIXES)


def _mark_ticket_claimed(channel_id: int) -> None:
    ticket_claimed_channels.add(channel_id)
    task = active_ticket_tasks.pop(channel_id, None)
    if task and not task.done():
        task.cancel()


async def _ticket_followup_timer(channel: discord.TextChannel) -> None:
    try:
        await asyncio.sleep(TICKET_WAIT_MINUTES * 60)
        if channel.id in ticket_claimed_channels:
            return
        fetched = channel.guild.get_channel(channel.id)
        if isinstance(fetched, discord.TextChannel):
            await fetched.send("พี่ๆ ทีมงานอาจจะไม่ว่าง ขออภัยอย่างสูงนะคับ 🙏🙏")
    except asyncio.CancelledError:
        pass
    except discord.HTTPException as exc:
        print(f"❌ Ticket Followup Error: {exc}")
    finally:
        active_ticket_tasks.pop(channel.id, None)


async def handle_ticket_created(channel: discord.abc.GuildChannel) -> None:
    if not _is_ticket_channel(channel) or not isinstance(channel, discord.TextChannel):
        return

    ticket_claimed_channels.discard(channel.id)
    await asyncio.sleep(1.5)
    if channel.id in ticket_claimed_channels:
        return

    try:
        await channel.send("โปรดรอพี่ๆ ทีมงานสักครู่นะค้าบ")
    except discord.HTTPException as exc:
        print(f"❌ Ticket Greeting Error: {exc}")
        return

    old_task = active_ticket_tasks.pop(channel.id, None)
    if old_task and not old_task.done():
        old_task.cancel()

    active_ticket_tasks[channel.id] = asyncio.create_task(_ticket_followup_timer(channel))


async def handle_ticket_updated(
    before: discord.abc.GuildChannel, after: discord.abc.GuildChannel
) -> None:
    # ถ้าแอดมินกดรับ Ticket แล้วบอทเปลี่ยนชื่อห้องเป็น claimed- หรือเปลี่ยนสิทธิ์ห้อง
    if not (_is_ticket_channel(before) or _is_ticket_channel(after)):
        return
    if after.id in ticket_claimed_channels:
        return

    name_changed_to_claimed = (
        before.name != after.name
        and any(word in after.name.lower() for word in ("claim", "รับ", "staff", "admin"))
    )
    overwrites_changed = before.overwrites != after.overwrites

    if name_changed_to_claimed or overwrites_changed:
        _mark_ticket_claimed(after.id)


async def handle_ticket_deleted(channel: discord.abc.GuildChannel) -> None:
    ticket_claimed_channels.discard(channel.id)
    task = active_ticket_tasks.pop(channel.id, None)
    if task and not task.done():
        task.cancel()


def _detect_ticket_claim_from_message(bot: discord.Client, message: discord.Message) -> None:
    if not _is_ticket_channel(message.channel):
        return

    # กรณีที่ 1: บอทสร้าง Ticket ส่งข้อความ/Embed แจ้งว่าแอดมินกดรับเรื่องแล้ว
    if message.author.bot:
        if bot.user and message.author.id == bot.user.id:
            return
        full_text = message.content.lower()
        for emb in message.embeds:
            full_text += f" {(emb.title or '').lower()} {(emb.description or '').lower()}"
        if any(word in full_text for word in ("claimed", "รับเรื่อง", "รับทริกเก็ต", "รับ ticket", "ดูแลโดย")):
            _mark_ticket_claimed(message.channel.id)
        return

    # กรณีที่ 2: แอดมินหรือทีมงานพิมพ์ข้อความในห้อง Ticket
    if isinstance(message.author, discord.Member):
        perms = message.channel.permissions_for(message.author)
        if perms.administrator or perms.manage_messages or perms.manage_channels:
            _mark_ticket_claimed(message.channel.id)


# ==========================================
# ระบบตอบแชทหลัก + ส่องห้องคุยเล่น
# ==========================================
async def handle_ai_message(bot: discord.Client, message: discord.Message) -> None:
    if bot.user is None:
        return

    # ตรวจจับทั้งข้อความบอท Ticket และข้อความแอดมินเพื่อหยุดยุ่งกับห้อง Ticket ทันที
    _detect_ticket_claim_from_message(bot, message)

    if message.author.bot:
        return

    # ถ้าเป็นห้อง Ticket ที่แอดมินรับเรื่องหรือตอบแล้ว ให้พร่ำพูนเงียบสนิทไม่เข้าไปยุ่งเลย
    is_ticket = _is_ticket_channel(message.channel)
    if is_ticket and message.channel.id in ticket_claimed_channels:
        return

    is_dm = isinstance(message.channel, discord.DMChannel)
    is_mentioned = bot.user in message.mentions
    is_called_by_name = "พร่ำพูน" in message.content
    is_auto_channel = message.channel.id in AUTO_REPLY_CHANNELS
    is_chat_help_channel = message.channel.id in CHAT_HELP_CHANNELS

    is_reply_to_bot = False
    if message.reference and message.reference.resolved:
        ref_msg = message.reference.resolved
        if isinstance(ref_msg, discord.Message) and ref_msg.author.id == bot.user.id:
            is_reply_to_bot = True

    direct_trigger = (
        is_dm
        or is_mentioned
        or is_called_by_name
        or is_reply_to_bot
        or (is_auto_channel and not is_ticket)
    )
    passive_help_trigger = (
        not direct_trigger
        and not is_ticket
        and is_chat_help_channel
        and _looks_like_help_request(message.content)
    )

    if not (direct_trigger or passive_help_trigger):
        return

    if ai_client is None:
        if direct_trigger:
            await message.reply("ยังไม่ได้ใส่ `GEMINI_API_KEY` เลยครับ บอกพี่แอดมินทีนะ", mention_author=False)
        return

    now = time.time()
    if now - user_last_chat.get(message.author.id, 0.0) < COOLDOWN_SECONDS:
        return
    user_last_chat[message.author.id] = now

    prompt_text = clean_prompt_text(message, bot.user)
    if not prompt_text:
        prompt_text = "เรียกพร่ำพูน"

    user_line = f"[{message.author.display_name}]: {prompt_text}"
    sticker_addon = _build_sticker_addon(message.guild)

    if passive_help_trigger:
        contents = [types.Content(role="user", parts=[types.Part.from_text(text=user_line)])]
        sys_prompt = f"{SYSTEM_INSTRUCTION}\n\n{CHAT_HELP_ADDON}"
    else:
        history = get_history(message.channel.id)
        contents = list(history) + [
            types.Content(role="user", parts=[types.Part.from_text(text=user_line)])
        ]
        sys_prompt = f"{SYSTEM_INSTRUCTION}{sticker_addon}"

    try:
        if passive_help_trigger:
            response = await asyncio.to_thread(
                ai_client.models.generate_content,
                model=MODEL_NAME,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=sys_prompt,
                    max_output_tokens=450,
                ),
            )
            raw_reply = (response.text or "").strip()
            if not raw_reply or "[SILENT]" in raw_reply:
                return
            reply_text, sticker_obj = raw_reply, None
        else:
            async with message.channel.typing():
                response = await asyncio.to_thread(
                    ai_client.models.generate_content,
                    model=MODEL_NAME,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=sys_prompt,
                        max_output_tokens=600,
                    ),
                )
            raw_reply = (response.text or "").strip()
            reply_text, sticker_obj = _extract_sticker(raw_reply, message.guild)
            if not reply_text and sticker_obj is None:
                reply_text = "ขออภัยครับพี่ เมื่อกี้สมองผมสะดุดนิดหน่อย ลองทักมาใหม่อีกทีนะครับ"

            history = get_history(message.channel.id)
            history.append(types.Content(role="user", parts=[types.Part.from_text(text=user_line)]))
            history.append(types.Content(role="model", parts=[types.Part.from_text(text=reply_text or "[ส่งสติกเกอร์]")]))

        parts = split_discord_message(reply_text) if reply_text else []
        if not parts and sticker_obj is not None:
            await message.reply(stickers=[sticker_obj], mention_author=False)
        else:
            for idx, part in enumerate(parts):
                if idx == 0:
                    if sticker_obj is not None:
                        await message.reply(part, stickers=[sticker_obj], mention_author=False)
                    else:
                        await message.reply(part, mention_author=False)
                else:
                    await message.channel.send(part)

    except Exception as exc:
        print(f"❌ Gemini Error: {exc}")
        if direct_trigger:
            await message.reply("ระบบความคิดผมสะดุดนิดหน่อยครับพี่ ลองทักมาใหม่อีกทีนะครับ", mention_author=False)


def register_ai_commands(tree: app_commands.CommandTree) -> None:
    @tree.command(name="reset_chat", description="ล้างความจำบทสนทนาของพร่ำพูนในห้องนี้")
    async def reset_chat(interaction: discord.Interaction) -> None:
        channel_histories.pop(interaction.channel_id, None)
        await interaction.response.send_message("ล้างความจำในห้องนี้เรียบร้อยแล้วครับพี่ เริ่มคุยใหม่ได้เลย", ephemeral=True)

