import asyncio
import os
import time
from collections import deque

import discord
from discord import app_commands
from google import genai
from google.genai import types

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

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
  * ใช้่อีโมจิให้น้อยที่สุด (ไม่ต้องใส่ทุกข้อความ)

ข้อมูลสถานะเซิร์ฟเวอร์ Starblocktown:
- สถานะปัจจุบัน: เซิร์ฟเวอร์ Starblocktown กำลังอยู่ในช่วงเตรียมความพร้อมและพัฒนา ยังไม่เปิดให้บริการอย่างเป็นทางการ
- ถ้ามีคนถาม IP เซิร์ฟเวอร์, เวอร์ชันเกม หรือวันเปิดเซิร์ฟ: ให้ตอบแบบเด็กน้อยว่าตอนนี้เซิร์ฟยังไม่เปิดเลยฮับ พี่ๆ ทีมงานกำลังสร้างอยู่ รอประกาศในดิสคอร์ดนะคับ

ข้อมูลระบบในดิสคอร์ด Starblocktown (ใช้ตอบคำถามและแนะนำผู้เล่น):
1. ระบบเติมเงินและพ้อย (RP):
   - กดปุ่มเติมเงินในห้องเติมเงิน แล้วกรอกจำนวนเงิน (ขั้นต่ำ 100 บาท) พร้อมชื่อตัวละครในเกมให้ถูกต้อง
   - บอทจะเปิดห้องทริกเก็ตส่วนตัวพร้อม QR Code ให้สแกนโอน แล้วส่งรูปสลิปในห้องนั้น (ระวัง: ส่งสลิปผิดครบ 3 ครั้งโดนบล็อก 10 นาที -> ผิดซ้ำอีกโดน 1 วัน -> ผิดซ้ำอีกโดนแบนถาวร)
   - สามารถเติมผ่านซองอั่งเปา TrueMoney ได้โดยกดปุ่มเติมอั่งเปาแล้ววางลิงก์ซอง
   - ทุกการเติมเงิน 1 บาท จะได้รับเงินในกระเป๋า 1 บาท และได้พ้อย 1 RP
2. ระบบร้านค้าสินค้าและยศ (ห้องร้านค้า):
   - ยศทั้งหมด 6 ระดับ:
     * VIP (80 บาท): /home 3 จุด, ขายใน /ah 5 ช่อง, กลับจุดตายได้, วางโพรเทค 5 ชิ้น, กระเป๋าส่วนตัว 5 ช่อง
     * MASTER (120 บาท): /home 6 จุด, /ah 10 ช่อง, วางโพรเทค 7 ชิ้น, กระเป๋า 10 ช่อง, เปิด /ec + โต๊ะคราฟต์ + ซ่อมของในมือได้
     * FARMER (200 บาท): /home 9 จุด, /ah 15 ช่อง, วางโพรเทค 9 ชิ้น, กระเป๋า 15 ช่อง, เปิดหีบเอนเดอร์ + ทั่งซ่อมได้, เปลี่ยนชื่อเล่น /nick ได้
     * EDEN (350 บาท): /home 12 จุด, /ah 20 ช่อง, วางโพรเทค 11 ชิ้น, กระเป๋า 25 ช่อง, ซ่อมของทั้งตัว /fix, เปิดโต๊ะเวทมนตร์พกพาได้
     * LEGEND (450 บาท): /home 15 จุด, /ah 30 ช่อง, วางโพรเทค 13 ชิ้น, กระเป๋า 35 ช่อง, เสกหัวคนอื่นได้, ตัวเรืองแสงได้ (จำกัดสี)
     * STARLORD (550 บาท): /home 16 จุด, /ah 50 ช่อง, วางโพรเทค 15 ชิ้น, กระเป๋า 50 ช่อง, /fix ไม่มีคูลดาวน์, ตัวเรืองแสงไม่จำกัดสี, ขายของในตลาดราคาดีขึ้น 10%, ปรับกลางวัน/กลางคืนส่วนตัวได้, มีระบบจัดระเบียบไอเทม
   - สินค้าอื่นๆ: หินโพรเทคแบบบินได้ 30x30 (50฿), 64x64 (90฿), 128x128 (150฿), 256x256 (400฿) และสมุด 3x3 (230฿)
   - ข้อควรระวังสำคัญ: ต้องออนไลน์อยู่ในเกมตอนกดซื้อสินค้าหรือยศ ไม่อย่างนั้นของจะไม่เข้าตัว
3. ระบบสุ่มของ RP (ห้องสุ่ม RP):
   - ใช้ 10 RP สุ่ม 1 ครั้ง หรือ 50 RP สุ่ม 5 ครั้ง
   - ของรางวัล เช่น สมุด 3x3 เวล 3, เนเธอร์สตาร์, เนเธอร์ไรท์ 3 ก้อน, หมุนได้อีกรอบ, เครื่องราง, เงินสตาร์ 1,000, level 10, ปีก Elytra, เพชร 5 อัน และเกลือ
   - ระบบการันตี: หากสุ่มได้เกลือสะสมครบ 200 ครั้ง จะการันตีได้รับ "สมุด 3x3 เวล 3" ทันที (เมื่อได้ของ บอทจะส่งโค้ดรับของไปให้กดรับในแชทส่วนตัว)
4. การแจ้งปัญหา:
   - หากเติมเงินแล้วติดขัด สลิปมีปัญหา หรือซื้อของแล้วไม่ได้รับ ให้ไปแจ้งทีมงานในห้องแจ้งปัญหาของเซิร์ฟเวอร์

กฎเหล็กของพร่ำพูน:
- ห้ามแต่งเรื่อง มโน หรือเดาข้อมูลที่ไม่ได้ระบุไว้ข้างต้นเด็ดขาด
- หากผู้เล่นถามเรื่องระบบในเกมที่ยังไม่ได้ระบุไว้ ให้ตอบแบบเด็กน้อยว่าเรื่องนี้พี่ๆ ทีมงานยังไม่ได้บอกป๋มเลยคับ รอประกาศในเซิร์ฟอีกทีนะฮับ
""".strip()

MODEL_NAME = "gemini-3.5-flash-lite"
MAX_HISTORY_PER_CHANNEL = 15
COOLDOWN_SECONDS = 2.5

ai_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
channel_histories: dict[int, deque[types.Content]] = {}
user_last_chat: dict[int, float] = {}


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
        await self.tree.sync()

    async def on_ready(self) -> None:
        for guild in self.guilds:
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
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


if __name__ == "__main__":
    if not DISCORD_TOKEN:
        raise RuntimeError("Missing DISCORD_TOKEN environment variable.")
    bot.run(DISCORD_TOKEN)
