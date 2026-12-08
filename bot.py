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
