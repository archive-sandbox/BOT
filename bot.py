import discord
from discord.ext import commands, tasks
from discord import app_commands
from mcstatus import JavaServer
import json, os
from datetime import datetime, timedelta
import asyncio

# ======================================
# CONFIG
# ======================================
BOT_TOKEN = "PUT_YOUR_TOKEN_HERE"  # <-- INSERT TOKEN HERE
GUILD_ID = 1440704827691765872
OWNER_ID = 1440681132340281510

SERVER_IP = "play.bramayugam.fun"

DATA_FILE = "data.json"

# Autocreate data file
if not os.path.exists(DATA_FILE):
    with open(DATA_FILE, "w") as f:
        json.dump({"admins": [OWNER_ID], "countdowns": {}, "events": {}, "analytics": {}}, f)


# ======================================
# DATA HANDLING
# ======================================
def load_data():
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)


# ======================================
# EMBED HELPERS
# ======================================
def error_embed(title, desc):
    emb = discord.Embed(title=title, description=desc, color=0xFF3A3A)
    emb.timestamp = datetime.utcnow()
    return emb

def success_embed(title, desc):
    emb = discord.Embed(title=title, description=desc, color=0x4DFF7A)
    emb.timestamp = datetime.utcnow()
    return emb


# ======================================
# BOT SETUP
# ======================================
intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree


# ======================================
# ADMIN CHECK
# ======================================
async def check_admin(interaction):
    data = load_data()
    user_id = interaction.user.id

    if user_id == OWNER_ID:
        return True

    if user_id in data["admins"]:
        return True

    await interaction.response.send_message(
        embed=error_embed(
            "❌ Access Denied",
            f"You need admin permissions to use this command.\nContact <@{OWNER_ID}> to gain access."
        ),
        ephemeral=True
    )
    return False


# ======================================
# ADMIN COMMANDS
# ======================================
@tree.command(name="admin_add", description="Add a bot admin")
async def admin_add(interaction: discord.Interaction, user: discord.User):
    if not await check_admin(interaction):
        return

    data = load_data()

    if user.id == OWNER_ID:
        return await interaction.response.send_message(
            embed=error_embed("Error", "You cannot remove or re-add the owner."),
            ephemeral=True
        )

    if user.id in data["admins"]:
        return await interaction.response.send_message(
            embed=error_embed("Already Admin", f"{user.mention} is already an admin."),
            ephemeral=True
        )

    data["admins"].append(user.id)
    save_data(data)

    await interaction.response.send_message(
        embed=success_embed("Admin Added", f"{user.mention} is now a bot admin.")
    )


@tree.command(name="admin_remove", description="Remove a bot admin")
async def admin_remove(interaction: discord.Interaction, user: discord.User):
    if not await check_admin(interaction):
        return

    data = load_data()

    if user.id == OWNER_ID:
        return await interaction.response.send_message(
            embed=error_embed("Error", "You cannot remove the main owner."),
            ephemeral=True
        )

    if user.id not in data["admins"]:
        return await interaction.response.send_message(
            embed=error_embed("Not Admin", f"{user.mention} is not an admin."),
            ephemeral=True
        )

    data["admins"].remove(user.id)
    save_data(data)

    await interaction.response.send_message(
        embed=success_embed("Admin Removed", f"{user.mention} was removed from admin list.")
    )


@tree.command(name="admin_list", description="Show all admins")
async def admin_list(interaction: discord.Interaction):
    data = load_data()
    admins = data["admins"]

    desc = "\n".join([f"<@{a}>" for a in admins])
    emb = discord.Embed(title="🔐 Bot Admins", description=desc, color=0x00A6FF)
    emb.timestamp = datetime.utcnow()

    await interaction.response.send_message(embed=emb)


# ======================================
# COUNTDOWN COMMANDS
# ======================================
def format_countdown(target):
    now = datetime.utcnow()
    diff = target - now

    if diff.total_seconds() <= 0:
        return "Expired"

    days = diff.days
    hours = diff.seconds // 3600
    minutes = (diff.seconds % 3600) // 60

    return f"{days} Days • {hours} Hours • {minutes} Minutes"


@tree.command(name="countdown_create", description="Create a countdown")
async def countdown_create(interaction: discord.Interaction, name: str, date: str):
    if not await check_admin(interaction):
        return

    try:
        target = datetime.strptime(date, "%d/%m/%Y")
    except:
        return await interaction.response.send_message(
            embed=error_embed("Invalid Format", "Use DD/MM/YYYY"),
            ephemeral=True
        )

    data = load_data()

    data["countdowns"][name] = date
    save_data(data)

    await interaction.response.send_message(
        embed=success_embed("Countdown Created", f"`{name}` set for `{date}`")
    )


@tree.command(name="countdown_delete", description="Delete a countdown")
async def countdown_delete(interaction: discord.Interaction, name: str):
    if not await check_admin(interaction):
        return

    data = load_data()

    if name not in data["countdowns"]:
        return await interaction.response.send_message(
            embed=error_embed("Not Found", f"Countdown `{name}` does not exist.")
        )

    del data["countdowns"][name]
    save_data(data)

    await interaction.response.send_message(
        embed=success_embed("Deleted", f"Countdown `{name}` removed.")
    )


@tree.command(name="countdown_list", description="List countdowns")
async def countdown_list(interaction: discord.Interaction):
    data = load_data()

    if not data["countdowns"]:
        return await interaction.response.send_message(
            embed=error_embed("None", "No countdowns available.")
        )

    desc = ""
    for name, date in data["countdowns"].items():
        target = datetime.strptime(date, "%d/%m/%Y")
        desc += f"**{name}** → `{format_countdown(target)}`\n"

    emb = discord.Embed(title="⏳ Active Countdowns", description=desc, color=0xF7D84B)
    emb.timestamp = datetime.utcnow()

    await interaction.response.send_message(embed=emb)


# ======================================
# ANNOUNCEMENT BUILDER
# ======================================
@tree.command(name="announce", description="Send a custom announcement")
async def announce(
    interaction: discord.Interaction,
    channel: discord.TextChannel,
    title: str,
    description: str,
    color: str,
    image: str = None,
    thumbnail: str = None,
    footer: str = None,
    timestamp: bool = True
):
    if not await check_admin(interaction):
        return

    try:
        color_hex = int(color.replace("#", ""), 16)
    except:
        return await interaction.response.send_message(
            embed=error_embed("Invalid Color", "Use HEX like #00A6FF")
        )

    emb = discord.Embed(title=title, description=description, color=color_hex)

    if image:
        emb.set_image(url=image)
    if thumbnail:
        emb.set_thumbnail(url=thumbnail)
    if footer:
        emb.set_footer(text=footer)
    if timestamp:
        emb.timestamp = datetime.utcnow()

    await channel.send(embed=emb)
    await interaction.response.send_message(embed=success_embed("Sent", "Announcement delivered!"))


# ======================================
# EVENT SYSTEM
# ======================================
@tree.command(name="event_create", description="Create an event")
async def event_create(interaction: discord.Interaction, name: str, time: str, reward: str):
    if not await check_admin(interaction):
        return

    data = load_data()

    data["events"][name] = {
        "time": time,
        "reward": reward
    }

    save_data(data)

    await interaction.response.send_message(
        embed=success_embed("Event Created", f"Event `{name}` created successfully.")
    )


@tree.command(name="event_delete", description="Delete an event")
async def event_delete(interaction: discord.Interaction, name: str):
    if not await check_admin(interaction):
        return

    data = load_data()

    if name not in data["events"]:
        return await interaction.response.send_message(
            embed=error_embed("Not Found", f"Event `{name}` does not exist.")
        )

    del data["events"][name]
    save_data(data)

    await interaction.response.send_message(
        embed=success_embed("Event Removed", f"Event `{name}` deleted.")
    )


@tree.command(name="event_announce", description="Announce an event")
async def event_announce(interaction: discord.Interaction, channel: discord.TextChannel, name: str):
    if not await check_admin(interaction):
        return

    data = load_data()

    if name not in data["events"]:
        return await interaction.response.send_message(
            embed=error_embed("Not Found", f"Event `{name}` does not exist.")
        )

    ev = data["events"][name]

    emb = discord.Embed(
        title=f"🎉 Event: {name}",
        description=f"**Time:** {ev['time']}\n**Reward:** {ev['reward']}",
        color=0xFFB700
    )
    emb.timestamp = datetime.utcnow()

    await channel.send(embed=emb)
    await interaction.response.send_message(embed=success_embed("Announced", "Event announcement sent!"))


# ======================================
# MESSAGE BUILDER
# ======================================
@tree.command(name="msg", description="Send a custom embed")
async def msg(
    interaction: discord.Interaction,
    channel: discord.TextChannel,
    title: str,
    desc: str,
    color: str = "00A6FF"
):
    if not await check_admin(interaction):
        return

    c = int(color.replace("#", ""), 16)
    emb = discord.Embed(title=title, description=desc, color=c)
    emb.timestamp = datetime.utcnow()

    await channel.send(embed=emb)
    await interaction.response.send_message(
        embed=success_embed("Success", "Message sent successfully!")
    )


# ======================================
# SERVER STATUS AUTO-UPDATER
# ======================================
player_history = []

def generate_graph():
    if not player_history:
        return "No data."
    bars = ""
    for n in player_history[-20:]:
        bars += "▇" * max(1, n) + "\n"
    return bars

@tasks.loop(seconds=60)
async def update_status():
    for guild in bot.guilds:
        channel = discord.utils.get(guild.channels, name="status")
        if channel is None:
            continue

        try:
            status = JavaServer.lookup(SERVER_IP).status()
            players = status.players.online
        except:
            players = None

        if players is not None:
            player_history.append(players)
            if len(player_history) > 40:
                player_history.pop(0)

        emb = discord.Embed(
            title="🟢 BramayugamMC Status",
            color=0x00FFB3
        )
        emb.add_field(name="Server IP", value=f"`{SERVER_IP}`", inline=False)
        emb.add_field(name="Status", value="🟢 Online" if players is not None else "🔴 Offline", inline=True)
        emb.add_field(name="Players", value=str(players) if players else "0", inline=True)

        graph = generate_graph()
        emb.add_field(name="Player Graph", value=f"```\n{graph}\n```", inline=False)
        emb.timestamp = datetim

        await channel.purge(limit=1)
        await channel.send(embed=emb)


# ======================================
# BOT READY
# ======================================
@bot.event
async def on_ready():
    await tree.sync(guild=discord.Object(id=GUILD_ID))
    update_status.start()
    print(f"Logged in as {bot.user}")


# ======================================
# RUN BOT
# ======================================
bot.run(BOT_TOKEN)