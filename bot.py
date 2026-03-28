import discord
import aiohttp
import asyncio
import json
import os
import re
from discord.ext import tasks

# ==============================
# USTAWIENIA
# ==============================
DISCORD_TOKEN = "MTQ4MjI3NTM1MTg2OTY1MzA2Mw.GxZUZk.1gFjYFdOrpOauj0fARbM7CbKY0msA1ouhtB_38"
YOUTUBE_API_KEY = "AIzaSyDEucXza3NsZq13D8RGgwAL4thGKQU1MvI"
YOUTUBE_CHANNEL_ID = "UCNmyVFiChFG98Oo5HRQKF1Q"
DISCORD_CHANNEL_ID = 1481897610246754344
SPRAWDZAJ_CO_ILE_MINUT = 1
# ==============================

intents = discord.Intents.default()
client = discord.Client(intents=intents)
LAST_VIDEO_FILE = "last_video.json"

def load_last_videos():
    if os.path.exists(LAST_VIDEO_FILE):
        with open(LAST_VIDEO_FILE, "r") as f:
            return json.load(f)
    return {}

def save_last_videos(data):
    with open(LAST_VIDEO_FILE, "w") as f:
        json.dump(data, f)

async def get_video_details(session, video_id):
    url = (
        f"https://www.googleapis.com/youtube/v3/videos"
        f"?key={YOUTUBE_API_KEY}&id={video_id}"
        f"&part=snippet,contentDetails,liveStreamingDetails"
    )
    async with session.get(url) as resp:
        if resp.status == 200:
            data = await resp.json()
            items = data.get("items", [])
            if items:
                return items[0]
    return None

async def get_latest_content():
    results = []
    async with aiohttp.ClientSession() as session:
        url = (
            f"https://www.googleapis.com/youtube/v3/search"
            f"?key={YOUTUBE_API_KEY}&channelId={YOUTUBE_CHANNEL_ID}"
            f"&part=snippet,id&order=date&maxResults=5&type=video"
        )
        async with session.get(url) as resp:
            if resp.status == 200:
                data = await resp.json()
                for item in data.get("items", []):
                    video_id = item["id"]["videoId"]
                    details = await get_video_details(session, video_id)
                    if details:
                        results.append({
                            "id": video_id,
                            "title": item["snippet"]["title"],
                            "thumbnail": item["snippet"]["thumbnails"]["high"]["url"],
                            "details": details
                        })
    return results

def detect_type(details):
    snippet = details.get("snippet", {})
    live_status = snippet.get("liveBroadcastContent", "none")
    if live_status == "live":
        return "live"
    elif live_status == "upcoming":
        return "upcoming"
    duration = details.get("contentDetails", {}).get("duration", "PT0S")
    match = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', duration)
    if match:
        hours = int(match.group(1) or 0)
        minutes = int(match.group(2) or 0)
        seconds = int(match.group(3) or 0)
        total = hours * 3600 + minutes * 60 + seconds
        if total <= 60 and hours == 0:
            return "short"
    return "video"

def get_content_info(content_type, video_id):
    if content_type == "live":
        return {
            "emoji": "🔴", "label": "LIVE",
            "header": "@everyone 🔴 **BoxmerVR jest NA ŻYWO!**",
            "description": "BoxmerVR jest teraz NA ŻYWO! Wpadaj! 🔥",
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "color": 0xFF0000
        }
    elif content_type == "upcoming":
        return {
            "emoji": "⏰", "label": "Zapowiedź Live",
            "header": "@everyone ⏰ **Zapowiedź streamu!**",
            "description": "BoxmerVR zapowiedział nadchodzący stream! Ustaw przypomnienie! 🔔",
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "color": 0xFFA500
        }
    elif content_type == "short":
        return {
            "emoji": "⚡", "label": "Shorts",
            "header": "@everyone ⚡ **Nowy Short!**",
            "description": "BoxmerVR wrzucił nowego Shorta! 😄",
            "url": f"https://www.youtube.com/shorts/{video_id}",
            "color": 0xFF4444
        }
    else:
        return {
            "emoji": "🎬", "label": "Nowy Film",
            "header": "@everyone 🎬 **Nowy film na YouTube!**",
            "description": "BoxmerVR wrzucił nowy film! Leć oglądać 🔥",
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "color": 0xFF0000
        }

@tasks.loop(minutes=SPRAWDZAJ_CO_ILE_MINUT)
async def check_youtube():
    last_videos = load_last_videos()
    content_list = await get_latest_content()
    channel = client.get_channel(DISCORD_CHANNEL_ID)
    if not channel:
        print("❌ Nie znaleziono kanału Discord!")
        return

    first_run = len(last_videos) == 0

    for content in content_list:
        video_id = content["id"]
        title = content["title"]
        thumbnail = content["thumbnail"]
        content_type = detect_type(content["details"])

        if first_run:
            last_videos[video_id] = content_type
            continue

        if video_id in last_videos:
            # Sprawdź czy upcoming zmienił się w live
            if last_videos[video_id] == "upcoming" and content_type == "live":
                info = get_content_info("live", video_id)
                embed = discord.Embed(
                    title=f"🔴 {title}",
                    url=info["url"],
                    description=info["description"] + f"\n\n🔗 **Link:** {info['url']}",
                    color=info["color"]
                )
                embed.set_image(url=thumbnail)
                embed.set_author(name="BoxmerVR")
                embed.set_footer(text="YouTube • Stream się zaczął!")
                await channel.send("@everyone 🔴 **Stream się zaczął!**", embed=embed)
                last_videos[video_id] = content_type
            continue

        # Nowy content!
        last_videos[video_id] = content_type
        info = get_content_info(content_type, video_id)

        embed = discord.Embed(
            title=f"{info['emoji']} {title}",
            url=info["url"],
            description=info["description"] + f"\n\n🔗 **Link:** {info['url']}",
            color=info["color"]
        )
        embed.set_image(url=thumbnail)
        embed.set_author(name="BoxmerVR")
        embed.set_footer(text=f"YouTube • {info['label']}")
        await channel.send(info["header"], embed=embed)

    save_last_videos(last_videos)

@client.event
async def on_ready():
    print(f"✅ Zalogowano jako {client.user}")
    print(f"🔍 Sprawdzam YouTube co {SPRAWDZAJ_CO_ILE_MINUT} minut...")
    print(f"📺 Monitoruję: {YOUTUBE_CHANNEL_ID}")
    check_youtube.start()

client.run(DISCORD_TOKEN)
