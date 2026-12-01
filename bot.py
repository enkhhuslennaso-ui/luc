import discord
from discord.ext import commands
from discord.ui import View, Select, Button, Modal, TextInput
import datetime
import io
import os
from flask import Flask
from threading import Thread
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("TOKEN")

# ================= ТОХИРГОО =================
CATEGORY_ID = 1571213412032188626      
LOG_CHANNEL_ID = 1571216472095727716   

WELCOME_CHANNEL_ID = 1571197629616889946  # #welcome сувгийн ID
AUTO_ROLE_ID = 1571197629616889946        # Шинэ хүнд өгөх Role ID

ADMIN_1_ID = 1576093865046184016       
ADMIN_2_ID = 1571435945813614612       
# ============================================

app = Flask('')

@app.route('/')
def home():
    return "Lucid Ticket Bot 24/7 ажиллаж байна!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.start()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)


# ---------------- 0. WELCOME БОЛОН AUTO-ROLE ----------------
@bot.event
async def on_member_join(member):
    guild = member.guild
    role = guild.get_role(AUTO_ROLE_ID)
    if role:
        try:
            await member.add_roles(role)
        except discord.Forbidden:
            print(f"❌ Алдаа: Ботны Role нь '{role.name}' role-ийн ДЭЭР байх ёстой!")

    welcome_channel = bot.get_channel(WELCOME_CHANNEL_ID)
    if welcome_channel:
        embed = discord.Embed(
            title=f"🎉 ТАВТАЙ МОРИЛ, {member.display_name}!",
            description=(
                f"Сайн байна уу {member.mention}? **{guild.name}** серверт тавтай морилно уу!\n\n"
                f"📜 Серверийн дүрэмтэй танилцахаа мартуузай.\n"
                f"🎫 Тусламж авах эсвэл кланд орохыг хүсвэл тикет суваг руу ороорой.\n"
                f"👥 Та манай серверийн **{guild.member_count}** дахь гишүүн боллоо!"
            ),
            color=discord.Color.green(),
            timestamp=datetime.datetime.utcnow()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        if guild.icon:
            embed.set_footer(text=f"{guild.name} • Удирдлагын баг", icon_url=guild.icon.url)
        
        await welcome_channel.send(content=f"👋 {member.mention}", embed=embed)


# ---------------- 1. АДМИНИЙ ҮНЭЛГЭЭНИЙ МОДАЛ (RATING MODAL) ----------------
class RatingModal(Modal):
    def __init__(self, rating_score: int):
        self.rating_score = rating_score
        super().__init__(title=f"⭐ Админы үнэлгээ ({rating_score} од)")

        self.feedback = TextInput(
            label="Сэтгэгдэл үлдээх (Заавал биш)",
            style=discord.TextStyle.paragraph,
            placeholder="Админы үйлчилгээ болон тусламжийн талаар сэтгэгдлээ бичнэ үү...",
            required=False,
            max_length=300
        )
        self.add_item(self.feedback)

    async def on_submit(self, interaction: discord.Interaction):
        log_channel = bot.get_channel(LOG_CHANNEL_ID)
        stars = "⭐" * self.rating_score
        
        if log_channel:
            embed = discord.Embed(
                title="📊 Админы Шинэ Үнэлгээ Ирлээ",
                color=discord.Color.gold(),
                timestamp=datetime.datetime.utcnow()
            )
            embed.add_field(name="👤 Үнэлгээ өгсөн", value=interaction.user.mention, inline=True)
            embed.add_field(name="⭐ Үнэлгээ", value=stars, inline=True)
            embed.add_field(name="💬 Сэтгэгдэл", value=self.feedback.value if self.feedback.value else "Сэтгэгдэл бичээгүй", inline=False)
            await log_channel.send(embed=embed)

        await interaction.response.send_message("✨ Таны үнэлгээг амжилттай бүртгэлээ. Баярлалаа!", ephemeral=True)


class RatingView(View):
    def __init__(self):
        super().__init__(timeout=60)

    @discord.ui.button(label="⭐ 1", style=discord.ButtonStyle.secondary)
    async def r1(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_modal(RatingModal(1))

    @discord.ui.button(label="⭐⭐ 2", style=discord.ButtonStyle.secondary)
    async def r2(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_modal(RatingModal(2))

    @discord.ui.button(label="⭐⭐⭐ 3", style=discord.ButtonStyle.primary)
    async def r3(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_modal(RatingModal(3))

    @discord.ui.button(label="⭐⭐⭐⭐ 4", style=discord.ButtonStyle.primary)
    async def r4(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_modal(RatingModal(4))

    @discord.ui.button(label="⭐⭐⭐⭐⭐ 5", style=discord.ButtonStyle.success)
    async def r5(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_modal(RatingModal(5))


# ---------------- 2. ТИКЕТ ХААХ БАТАЛГААЖУУЛАЛТ ----------------
class ConfirmCloseView(View):
    def __init__(self):
        super().__init__(timeout=30)

    @discord.ui.button(label="✅ Тийм, бүрмөсөн хаах", style=discord.ButtonStyle.danger)
    async def confirm_close(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message("⏳ Тикетийг хааж, чат болон лог бэлтгэж байна...")
        
        channel = interaction.channel
        log_channel = bot.get_channel(LOG_CHANNEL_ID)
        
        messages = []
        async for msg in channel.history(limit=None, oldest_first=True):
            ub_time = msg.created_at + datetime.timedelta(hours=8)
            time_str = ub_time.strftime("%Y-%m-%d %H:%M:%S")
            content = msg.content if msg.content else ""
            
            attachments = ""
            if msg.attachments:
                att_links = [att.url for att in msg.attachments]
                attachments = f" [Зураг/Файл: {', '.join(att_links)}]"
                
            messages.append(f"[{time_str}] {msg.author} ({msg.author.id}): {content}{attachments}")

        log_text = "\n".join(messages)
        file_bytes = io.BytesIO(log_text.encode('utf-8'))
        log_file = discord.File(fp=file_bytes, filename=f"{channel.name}-log.txt")

        if log_channel:
            now_ub = datetime.datetime.utcnow() + datetime.timedelta(hours=8)
            embed = discord.Embed(
                title="📑 Тикет Хаагдлаа",
                color=discord.Color.red(),
                timestamp=datetime.datetime.utcnow()
            )
            embed.add_field(name="📁 Тикетийн нэр", value=f"`{channel.name}`", inline=True)
            embed.add_field(name="🔒 Хаасан хүн", value=interaction.user.mention, inline=True)
            embed.add_field(name="🕒 Хаагдсан цаг (UB)", value=now_ub.strftime("%Y-%m-%d %H:%M:%S"), inline=False)
            
            await log_channel.send(embed=embed, file=log_file)
            
            # Хэрэглэгч рүү үнэлгээ өгөх мессеж явуулах
            try:
                rating_embed = discord.Embed(
                    title="⭐ Админы үйлчилгээг үнэлнэ үү",
                    description="Манай админуудын ажилласан байдалд доорх товчлууруудаас сонгон үнэлгээ өгч тусална уу!",
                    color=discord.Color.purple()
                )
                await interaction.user.send(embed=rating_embed, view=RatingView())
            except discord.Forbidden:
                pass

        await discord.utils.sleep_until(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=3))
        await channel.delete()

    @discord.ui.button(label="❌ Болих", style=discord.ButtonStyle.secondary)
    async def cancel_close(self, interaction: discord.Interaction, button: Button):
        await interaction.message.delete()


# ---------------- 3. ТИКЕТ ДОТОРХ ТОВЧНУУД (CLAIM & CLOSE) ----------------
class TicketControls(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🙋‍♂️ Claim (Хариуцах)", style=discord.ButtonStyle.success, custom_id="claim_ticket")
    async def claim_button(self, interaction: discord.Interaction, button: Button):
        if not interaction.user.guild_permissions.manage_channels and interaction.user.id not in [ADMIN_1_ID, ADMIN_2_ID]:
            return await interaction.response.send_message("❌ Зөвхөн админ энэ тикетийг хариуцаж авна!", ephemeral=True)

        button.disabled = True
        button.label = f"Хариуцсан: {interaction.user.display_name}"
        
        embed = interaction.message.embeds[0]
        for i, field in enumerate(embed.fields):
            if "Статус" in field.name:
                embed.set_field_at(i, name="📌 Статус", value=f"🟢 {interaction.user.mention} хариуцаж авсан", inline=True)
                break

        await interaction.message.edit(embed=embed, view=self)
        await interaction.response.send_message(f"✅ Энэ тикетийг {interaction.user.mention} хариуцаж авлаа!")

    @discord.ui.button(label="🔒 Close (Хаах)", style=discord.ButtonStyle.danger, custom_id="close_ticket")
    async def close_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message(
            "⚠️ Та энэ тикетийг хаахдаа итгэлтэй байна уу? Хаасны дараа суваг устах болно.",
            view=ConfirmCloseView(),
            ephemeral=True
        )


# ---------------- 4. МАЯГТ БӨГЛӨХ ЦОНХ (MODAL) ----------------
class TicketModal(Modal):
    def __init__(self, ticket_type: str):
        self.ticket_type = ticket_type
        titles = {
            "support": "🛠️ Тусламж / Support Маягт",
            "clan": "🛡️ Кланд Орох Анкет",
            "partner": "🤝 Хамтран Ажиллах Санал"
        }
        super().__init__(title=titles[ticket_type])

        if ticket_type == "clan":
            self.age_input = TextInput(label="Та хэдэн настай вэ? (14+ эсвэл доош)", placeholder="16 настай", required=True, max_length=30)
            self.game_id = TextInput(label="Тоглоомын нэр болон ID", placeholder="Anclo#1234", required=True, max_length=50)
            self.details = TextInput(label="Нэмэлт мэдээлэл", style=discord.TextStyle.paragraph, placeholder="Rank, 8000₮ хураамж...", required=True, max_length=500)
            self.add_item(self.age_input)
            self.add_item(self.game_id)
            self.add_item(self.details)
        else:
            self.subject = TextInput(label="Гарчиг / Товч утга", placeholder="Юуны тухай вэ?", required=True, max_length=100)
            self.details = TextInput(label="Дэлгэрэнгүй тайлбар", style=discord.TextStyle.paragraph, placeholder="Энд бичнэ үү...", required=True, max_length=1000)
            self.add_item(self.subject)
            self.add_item(self.details)

    async def on_submit(self, interaction: discord.Interaction):
        guild = interaction.guild
        user = interaction.user
        category = guild.get_channel(CATEGORY_ID)

        if not category:
            return await interaction.response.send_message("❌ Category ID буруу байна!", ephemeral=True)

        admin1 = guild.get_member(ADMIN_1_ID)
        admin2 = guild.get_member(ADMIN_2_ID)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        if admin1: overwrites[admin1] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
        if admin2: overwrites[admin2] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

        channel_name = f"{self.ticket_type}-{user.name}"
        ticket_channel = await guild.create_text_channel(name=channel_name, category=category, overwrites=overwrites, topic=f"Owner ID: {user.id}")

        if self.ticket_type == "clan":
            embed = discord.Embed(title="🛡️ Кланд орох хүсэлт", color=discord.Color.gold())
            embed.add_field(name="🎂 Нас", value=f"```{self.age_input.value}```", inline=True)
            embed.add_field(name="🎮 Тоглоомын ID", value=f"```{self.game_id.value}```", inline=True)
            embed.add_field(name="📝 Мэдээлэл", value=f"```{self.details.value}```", inline=False)
        else:
            embed = discord.Embed(title="🛠️ Тусламж / Support Тикет", color=discord.Color.blue())
            embed.add_field(name="📌 Гарчиг", value=f"```{self.subject.value}```", inline=False)
            embed.add_field(name="📝 Дэлгэрэнгүй", value=f"```{self.details.value}```", inline=False)

        embed.set_thumbnail(url=user.display_avatar.url)
        embed.add_field(name="📌 Статус", value="⏳ Админ хүлээгдэж байна", inline=True)
        embed.add_field(name="👤 Нээсэн хүн", value=user.mention, inline=True)

        mentions = f"{user.mention} | <@{ADMIN_1_ID}> <@{ADMIN_2_ID}>"
        await ticket_channel.send(content=mentions, embed=embed, view=TicketControls())
        await interaction.response.send_message(f"✅ Тикет нээгдлээ: {ticket_channel.mention}", ephemeral=True)


# ---------------- 5. DROPDOWN & PANEL ----------------
class TicketSelect(Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Support / Тусламж", description="Техникийн тусламж авах", emoji="🛠️", value="support"),
            discord.SelectOption(label="Кланд орох", description="Кланд элсэх хүсэлт (14+ нас)", emoji="🛡️", value="clan"),
            discord.SelectOption(label="Хамтран ажиллах", description="Түншлэлийн санал", emoji="🤝", value="partner")
        ]
        super().__init__(placeholder="🔽 Төрлөө сонгоно уу...", min_values=1, max_values=1, options=options, custom_id="ticket_select_menu")

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        user = interaction.user
        category = guild.get_channel(CATEGORY_ID)

        if category:
            for ch in category.text_channels:
                if ch.topic and f"Owner ID: {user.id}" in ch.topic:
                    return await interaction.response.send_message(f"⚠️ Танд аль хэдийн нээлттэй тикет байна: {ch.mention}", ephemeral=True)

        await interaction.response.send_modal(TicketModal(self.values[0]))


class TicketPanelView(View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketSelect())


@bot.command()
@commands.has_permissions(administrator=True)
async def panel(ctx):
    embed = discord.Embed(
        title="✨ АРИУН АЛБА — ТИКЕТ СИСТЕМ",
        description="Доорх цэснээс сонгоод тикет нээнэ үү.",
        color=discord.Color.dark_embed()
    )
    await ctx.send(embed=embed, view=TicketPanelView())
    await ctx.message.delete()


@bot.event
async def on_ready():
    bot.add_view(TicketPanelView())
    bot.add_view(TicketControls())
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="Ариун алба"))
    print(f"✅ {bot.user} амжилттай аслаа!")

keep_alive()
bot.run(TOKEN)