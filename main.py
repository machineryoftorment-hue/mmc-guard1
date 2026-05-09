import discord
from discord.ext import commands
from discord import app_commands
import os
import json
import asyncio
from keep_alive import keep_alive
keep_alive()


TOKEN = os.getenv("TOKEN")

# ----------------- NORMALIZATION -----------------
def normalize_username(name):
    name = name.replace("*", "")
    name = name.replace("_", "")
    name = name.replace("\\", "")
    name = name.strip()
    name = name.split()[0]
    return name.lower()

# SERVER + CHANNEL CONFIG
GUILD_ID = 1404279040893911103
PROTECTED_CHANNEL_ID = 1490141035979079783
BAN_REASON = "Typing in a restricted channel."
ADMIN_ROLE_ID = 1419520911471542413  # <-- YOUR ADMIN ROLE

PLACE_WEBHOOK_ID = 1457602771619680287
CONNECT_WEBHOOK_ID = 1457640511803232355
DISCONNECT_WEBHOOK_ID = 1457640583836471543

bot = commands.Bot(command_prefix="!", intents=discord.Intents.all())
tree = bot.tree

# ----------------- FILE HELPERS -----------------
JOINED_USERS_FILE = "joined_users.json"
EXPLOSIVE_FILE = "explosives.json"
ECON_FILE = "economy.json"
ORDERS_FILE = "orders.json"

for path, default in [
    (JOINED_USERS_FILE, []),
    (EXPLOSIVE_FILE, []),
    (ECON_FILE, {}),
    (ORDERS_FILE, {}),
]:
    if not os.path.exists(path):
        with open(path, "w") as f:
            json.dump(default, f, indent=4)

def load_joined_users():
    with open(JOINED_USERS_FILE, "r") as f:
        return json.load(f)

def save_joined_user(username):
    users = load_joined_users()
    if username not in users:
        users.append(username)
        with open(JOINED_USERS_FILE, "w") as f:
            json.dump(users, f, indent=4)
        return True
    return False

def save_explosive(username, item):
    with open(EXPLOSIVE_FILE, "r") as f:
        data = json.load(f)
    entry = {"username": username, "item": item}
    if entry not in data:
        data.append(entry)
        with open(EXPLOSIVE_FILE, "w") as f:
            json.dump(data, f, indent=4)

def load_orders():
    with open(ORDERS_FILE, "r") as f:
        return json.load(f)

def save_order(username, message_text):
    orders = load_orders()
    if username not in orders:
        orders[username] = []
    orders[username].append(message_text)
    with open(ORDERS_FILE, "w") as f:
        json.dump(orders, f, indent=4)

# ----------------- SETUP HOOK (CLEAN GUILD SYNC) -----------------
@bot.event
async def setup_hook():
    guild = discord.Object(id=GUILD_ID)

    # 1. Clean old commands
    try:
        old = await tree.sync(guild=guild)
        print(f"🧹 Removed old guild commands ({len(old)}).")
    except Exception as e:
        print(f"Cleanup error: {e}")

    # 2. Force all commands to be guild-only
    for cmd in tree.get_commands():
        cmd.guild_ids = [GUILD_ID]

    # 3. Fresh sync
    synced = await tree.sync(guild=guild)
    print(f"⚙️ Fresh guild sync complete ({len(synced)} commands).")

# ----------------- EVENTS -----------------
@bot.event
async def on_ready():
    print(f"MMC Guard is online as {bot.user}")

    await asyncio.sleep(1)

    print(f"Loaded commands: {[cmd.name for cmd in tree.get_commands()]}")

    for guild in bot.guilds:
        print(f"Connected to guild: {guild.name} ({guild.id})")

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot and message.webhook_id is None:
        return

    if message.channel.id == PROTECTED_CHANNEL_ID:
        try:
            await message.author.ban(reason=BAN_REASON)
        except Exception as e:
            print(f"[ERROR] Failed to ban {message.author}: {e}")
        return

    if message.webhook_id is not None:
        embed_text = ""
        if message.embeds:
            embed = message.embeds[0]
            if embed.description:
                embed_text = embed.description.strip()
            elif embed.title:
                embed_text = embed.title.strip()

        # CONNECT
        if message.webhook_id == CONNECT_WEBHOOK_ID:
            try:
                lines = embed_text.split("\n")
                last_line = lines[-1].strip()
                clean = last_line.replace(".", "")
                words = clean.split()
                username = "Unknown"
                for i, w in enumerate(words):
                    if w.lower() == "connected":
                        if i > 0:
                            username = words[i - 1]
                        break
                username = normalize_username(username)
                is_new = save_joined_user(username)
                if is_new:
                    await message.channel.send(f"<@&{ADMIN_ROLE_ID}> **{username} connected to the server.**")
            except Exception as e:
                print(f"CONNECT ERROR: {e}")
            return

        # DISCONNECT
        if message.webhook_id == DISCONNECT_WEBHOOK_ID:
            try:
                lines = embed_text.split("\n")
                last_line = lines[-1].strip()
                clean = last_line.replace(".", "")
                words = clean.split()
                username = "Unknown"
                for i, w in enumerate(words):
                    if w.lower() == "disconnected":
                        if i > 0:
                            username = words[i - 1]
                        break
                username = normalize_username(username)
                await message.channel.send(f"**{username} disconnected from the server.**")
            except Exception as e:
                print(f"DISCONNECT ERROR: {e}")
            return

        # PLACE (EXPLOSIVE)
        if message.webhook_id == PLACE_WEBHOOK_ID:
            try:
                lines = embed_text.split("\n")
                last_line = lines[-1].strip()
                clean = last_line.replace(".", "")
                words = clean.split()
                username = "Unknown"
                item = "Unknown"
                action_words = ["placed", "laced", "armed", "deployed", "set", "activated"]
                explosive_names = ["claymore", "plastic", "mine", "tripwire", "ied", "grenade"]

                for i, w in enumerate(words):
                    lw = w.lower()
                    if lw in action_words:
                        if i > 0:
                            username = words[i - 1]
                        if i < len(words) - 1:
                            item = words[i + 1]
                        break

                if item == "Unknown":
                    for name in explosive_names:
                        if name in clean.lower():
                            item = name
                            break

                username = normalize_username(username)
                save_explosive(username, item)
                await message.channel.send(
                    f"<@&{ADMIN_ROLE_ID}> **Explosive placed!**\nPlayer: **{username}**\nItem: **{item}**"
                )
            except Exception as e:
                print(f"EXPLOSIVE ERROR: {e}")
            return

    await bot.process_commands(message)

# ----------------- SLASH COMMANDS -----------------
@tree.command(name="ping", description="Check if MMC Guard is active.")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message("MMC Guard is active.")

@tree.command(name="addorder", description="Save a trader order message to the database.")
@app_commands.describe(message_id="The ID of the message to save", username="The player this order belongs to")
async def addorder(interaction: discord.Interaction, message_id: str, username: str):
    try:
        role = interaction.guild.get_role(ADMIN_ROLE_ID)
        if role not in interaction.user.roles:
            await interaction.response.send_message("You don't have permission to use this command.", ephemeral=True)
            return

        msg = await interaction.channel.fetch_message(int(message_id))
        content = msg.content.strip()
        if not content:
            await interaction.response.send_message("That message has no text content.", ephemeral=True)
            return

        username = normalize_username(username)
        save_order(username, content)

        await interaction.response.send_message(
            f"Order saved under **{username}**:\n```\n{content}\n```",
            ephemeral=True
        )

    except Exception as e:
        await interaction.response.send_message(f"⚠️ Error: {e}", ephemeral=True)

@tree.command(name="orders", description="View all saved orders for a player.")
@app_commands.describe(username="The player whose orders you want to view")
async def orders(interaction: discord.Interaction, username: str):
    try:
        role = interaction.guild.get_role(ADMIN_ROLE_ID)
        if role not in interaction.user.roles:
            await interaction.response.send_message("You don't have permission to use this command.", ephemeral=True)
            return

        data = load_orders()
        username = normalize_username(username)

        if username not in data or len(data[username]) == 0:
            await interaction.response.send_message(f"No orders found for **{username}**.", ephemeral=True)
            return

        text = f"Orders for **{username}**:\n\n"
        for order in reversed(data[username]):
            text += f"• {order}\n"

        await interaction.response.send_message(text, ephemeral=True)

    except Exception as e:
        await interaction.response.send_message(f"⚠️ Error: {e}", ephemeral=True)

print("Starting Discord bot...")
bot.run(TOKEN)
