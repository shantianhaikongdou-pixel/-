import discord
from discord.ext import commands
import requests
import math
import os
import re
import sys
import time
import logging
import yt_dlp
import asyncio
from datetime import datetime

# --- Logging setup ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("efb-pro")

# --- ボット基本設定 ---
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

log_settings = {}
intro_settings = {}

@bot.event
async def on_ready():
    logger.info(f"ログイン完了: {bot.user}")

# --- Global error handler ---
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ 引数が足りません: `{error.param.name}` が必要です。")
    elif isinstance(error, commands.BadArgument):
        await ctx.send(f"❌ 引数の形式が正しくありません: {error}")
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ このコマンドには管理者権限が必要です。")
    elif isinstance(error, commands.CommandInvokeError):
        logger.error(f"Command {ctx.command} raised an error: {error.original}", exc_info=error.original)
        await ctx.send(f"⚠ コマンド実行中にエラーが発生しました: {error.original}")
    else:
        logger.error(f"Unhandled command error: {error}", exc_info=error)

# --- 🎶音楽再生 ---
@bot.command()
async def misu(ctx, url: str):
    if not ctx.author.voice:
        return await ctx.send("❌ まずはボイスチャンネルに入ってください！")
    channel = ctx.author.voice.channel
    try:
        if ctx.voice_client is None:
            await channel.connect(reconnect=True, timeout=20)
        elif ctx.voice_client.channel != channel:
            await ctx.voice_client.move_to(channel)
    except asyncio.TimeoutError:
        return await ctx.send("❌ ボイスチャンネルへの接続がタイムアウトしました。")
    except discord.ClientException as e:
        logger.error(f"Voice connection error: {e}", exc_info=True)
        return await ctx.send(f"❌ ボイス接続エラー: {e}")

    async with ctx.typing():
        try:
            ydl_opts = {'format': 'bestaudio/best', 'noplaylist': True, 'quiet': True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                url2 = info['url']
                title = info.get('title', '不明')
                if ctx.voice_client.is_playing():
                    ctx.voice_client.stop()
                source = await discord.FFmpegOpusAudio.from_probe(url2,
                    before_options='-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
                    options='-vn')
                ctx.voice_client.play(source)
                await ctx.send(f"🎶**再生中** {title}")
        except yt_dlp.utils.DownloadError as e:
            logger.warning(f"yt-dlp download error for {url}: {e}")
            await ctx.send(f"❌ 音声の取得に失敗しました: {e}")
        except Exception as e:
            logger.error(f"Music playback error: {e}", exc_info=True)
            await ctx.send(f"⚠ エラー: {e}")

@bot.command()
async def skip(ctx):
    if not ctx.voice_client:
        return await ctx.send("❌ ボイスチャンネルに接続していません。")
    if not ctx.voice_client.is_playing():
        return await ctx.send("❌ 現在再生中の曲はありません。")
    ctx.voice_client.stop()
    await ctx.send("⏭ 曲をスキップしました")

@bot.command()
async def stop(ctx):
    if not ctx.voice_client:
        return await ctx.send("❌ ボイスチャンネルに接続していません。")
    await ctx.voice_client.disconnect()
    await ctx.send("👋 バイバイ！")

# --- 📡航空情報 ---
@bot.command()
async def metar(ctx, code: str):
    try:
        res = requests.get(
            f"https://tgftp.nws.noaa.gov/data/observations/metar/stations/{code.upper()}.TXT",
            timeout=10,
        )
        if res.status_code == 200:
            await ctx.send(f"✈ **{code.upper()} METAR:**\n```{res.text}```")
        else:
            await ctx.send(f"❌ METAR取得失敗 (HTTP {res.status_code})")
    except requests.Timeout:
        await ctx.send("❌ METARリクエストがタイムアウトしました。")
    except requests.RequestException as e:
        logger.error(f"METAR request failed for {code}: {e}", exc_info=True)
        await ctx.send(f"❌ METAR取得エラー: {e}")

@bot.command()
async def plan(ctx):
    try:
        res = requests.get(
            "https://www.simbrief.com/api/xml.fetcher.php?userid=906331&json=1",
            timeout=10,
        )
        res.raise_for_status()
        data = res.json()
        tk = data.get('takeoff', {})
        general = data.get('general', {})
        route = general.get('route', 'N/A')
        await ctx.send(
            f"📋**SimBrief Plan**\n"
            f"V1: `{tk.get('v1','--')}` / VR: `{tk.get('vr','--')}` / V2: `{tk.get('v2','--')}`\n"
            f"Route: `{route}`"
        )
    except requests.Timeout:
        await ctx.send("❌ SimBriefリクエストがタイムアウトしました。")
    except requests.RequestException as e:
        logger.error(f"SimBrief request failed: {e}", exc_info=True)
        await ctx.send(f"❌ SimBrief取得エラー: {e}")
    except (KeyError, ValueError) as e:
        logger.error(f"SimBrief response parsing error: {e}", exc_info=True)
        await ctx.send(f"❌ SimBriefデータの解析に失敗しました: {e}")

@bot.command()
async def vatsim(ctx, icao: str):
    try:
        res = requests.get("https://data.vatsim.net/v3/vatsim-data.json", timeout=10)
        res.raise_for_status()
        pilots = [
            p for p in res.json().get("pilots", [])
            if (p.get("flight_plan") or {}).get("departure") == icao.upper()
            or (p.get("flight_plan") or {}).get("arrival") == icao.upper()
        ]
        msg = f"📡**VATSIM {icao.upper()}**\n" + (
            "\n".join([f"• `{p['callsign']}` {p['altitude']}ft" for p in pilots[:5]])
            if pilots else "なし"
        )
        await ctx.send(msg)
    except requests.Timeout:
        await ctx.send("❌ VATSIMリクエストがタイムアウトしました。")
    except requests.RequestException as e:
        logger.error(f"VATSIM request failed: {e}", exc_info=True)
        await ctx.send(f"❌ VATSIM取得エラー: {e}")

@bot.command()
async def flights(ctx, icao: str):
    icao = icao.upper()
    now = int(time.time())
    try:
        arr_res = requests.get(
            f"https://opensky-network.org/api/flights/arrival?airport={icao}&begin={now-3600}&end={now+3600}",
            timeout=10,
        )
        dep_res = requests.get(
            f"https://opensky-network.org/api/flights/departure?airport={icao}&begin={now-3600}&end={now+3600}",
            timeout=10,
        )
        arr_res.raise_for_status()
        dep_res.raise_for_status()
        arr = arr_res.json()
        dep = dep_res.json()
        embed = discord.Embed(title=f"✈ {icao} Board", color=0x1d2731)
        embed.add_field(
            name="Arrivals",
            value="\n".join([f"🛬`{f['callsign'].strip()}`" for f in arr[:5]]) if arr else "なし",
            inline=True,
        )
        embed.add_field(
            name="Departures",
            value="\n".join([f"🛫`{f['callsign'].strip()}`" for f in dep[:5]]) if dep else "なし",
            inline=True,
        )
        await ctx.send(embed=embed)
    except requests.Timeout:
        await ctx.send("❌ OpenSkyリクエストがタイムアウトしました。")
    except requests.RequestException as e:
        logger.error(f"OpenSky request failed for {icao}: {e}", exc_info=True)
        await ctx.send(f"❌ フライト情報取得エラー: {e}")
    except (KeyError, TypeError) as e:
        logger.error(f"OpenSky response parsing error for {icao}: {e}", exc_info=True)
        await ctx.send(f"❌ フライトデータの解析に失敗しました: {e}")

# --- 📐計算・変換 ---
@bot.command()
async def td(ctx, cur: int, tar: int, gs: int):
    if gs <= 0:
        return await ctx.send("❌ 対地速度(GS)は正の値である必要があります。")
    dist = ((cur - tar) / 1000) * 3
    rate = gs * 5
    await ctx.send(f"📉**降下計算:** `{dist:.1f} NM` 手前から `-{rate} fpm` で降下開始")

@bot.command()
async def xwind(ctx, rwy: str, w_dir: int, w_spd: int):
    match = re.search(r'\d+', rwy)
    if not match:
        return await ctx.send("❌ 滑走路番号が正しくありません。例: 27, 09L")
    try:
        r_dir = int(match.group()) * 10
        xw = abs(w_spd * math.sin(math.radians(abs(r_dir - w_dir))))
        await ctx.send(f"🌬 **RWY{rwy} 横風:** `{xw:.1f} KT`")
    except (ValueError, TypeError) as e:
        logger.error(f"Crosswind calculation error: {e}", exc_info=True)
        await ctx.send(f"❌ 計算エラー: {e}")

@bot.command()
async def unit(ctx, val: float, mode: str):
    mode = mode.lower()
    if mode == "lbkg":
        await ctx.send(f"⚖ `{val} LB` ➔ `{val / 2.20462:.1f} KG`")
    elif mode == "kglb":
        await ctx.send(f"⚖ `{val} KG` ➔ `{val * 2.20462:.1f} LB`")
    else:
        await ctx.send("❌ 対応していないモードです。`lbkg` または `kglb` を使用してください。")

# --- 🛠 管理・自己紹介 ---
async def send_intro_template(channel):
    msg = ("**📝自己紹介テンプレート**\n━━━━━━━━━━━━━━\n"
           "⚠ **読んでほしい名前：**\n🔹**年齢：**\n🔹**性別：**\n"
           "⚠ **やっているゲーム**\n🔹**趣味・好きなもの：**\n⚠ **一言：**\n"
           "━━━━━━━━━━━━━━\n※⚠は必須入力項目です")
    await channel.send(msg)

@bot.command()
async def intro(ctx):
    await send_intro_template(ctx.channel)

@bot.command()
@commands.has_permissions(administrator=True)
async def setintro(ctx):
    intro_settings[ctx.guild.id] = ctx.channel.id
    await ctx.send(f"✅ {ctx.channel.mention} を自己紹介チャンネルに設定しました")

@bot.command()
@commands.has_permissions(administrator=True)
async def removeintro(ctx):
    if ctx.guild.id in intro_settings:
        del intro_settings[ctx.guild.id]
        await ctx.send("📴 自己紹介機能を解除しました。")
    else:
        await ctx.send("❌ 自己紹介チャンネルが設定されていません。")

@bot.command()
@commands.has_permissions(administrator=True)
async def setlog(ctx):
    log_settings[ctx.guild.id] = ctx.channel.id
    await ctx.send(f"✅ {ctx.channel.mention} を削除ログチャンネルに設定しました！")

@bot.command()
@commands.has_permissions(administrator=True)
async def removelog(ctx):
    if ctx.guild.id in log_settings:
        del log_settings[ctx.guild.id]
        await ctx.send("📴 削除ログを解除しました。")
    else:
        await ctx.send("❌ 削除ログチャンネルが設定されていません。")

# --- 📩イベント ---
@bot.event
async def on_message(message):
    if message.author.bot:
        return
    if message.guild and message.guild.id in intro_settings:
        if message.channel.id == intro_settings[message.guild.id] and not message.content.startswith('!'):
            async for old in message.channel.history(limit=10):
                if old.author == bot.user and "**📝自己紹介テンプレート**" in old.content:
                    try:
                        await old.delete()
                    except discord.Forbidden:
                        logger.warning(f"Missing permissions to delete message in {message.channel}")
                    except discord.HTTPException as e:
                        logger.warning(f"Failed to delete old intro message: {e}")
            await send_intro_template(message.channel)
    await bot.process_commands(message)

@bot.event
async def on_message_delete(message):
    if message.author.bot or not message.guild:
        return
    log_id = log_settings.get(message.guild.id)
    if not log_id:
        return
    log_ch = message.guild.get_channel(log_id)
    if not log_ch:
        logger.warning(f"Log channel {log_id} not found in guild {message.guild.id}")
        return
    try:
        embed = discord.Embed(title="🗑 メッセージ削除", color=0xff0000, timestamp=datetime.now())
        embed.set_thumbnail(url="https://emojicdn.elk.sh/🤔")
        embed.add_field(name="👤ユーザー", value=f"{message.author.mention}\n({message.author.name})", inline=True)
        embed.add_field(name="📍チャンネル", value=message.channel.mention, inline=True)
        embed.add_field(name="⏰投稿時刻", value=message.created_at.strftime("%Y/%m/%d %H:%M:%S"), inline=True)
        embed.add_field(name="📝内容", value=f"```\n{message.content if message.content else 'なし'}\n```", inline=False)
        embed.set_footer(text=f"User ID: {message.author.id}")
        await log_ch.send(embed=embed)
    except discord.Forbidden:
        logger.error(f"Missing permissions to send log message in channel {log_id}")
    except discord.HTTPException as e:
        logger.error(f"Failed to send delete log: {e}", exc_info=True)

# --- 📚ヘルプ ---
@bot.command()
async def help(ctx):
    e = discord.Embed(color=0x00ff00)
    e.add_field(name="🎶音楽", value=(
        "!misu [URL]：YouTubeを再生\n"
        "!skip：曲をスキップ\n"
        "!stop：音楽停止して退出"
    ), inline=False)
    e.add_field(name="📡航空", value=(
        "!metar [ICAO]：気象情報取得\n"
        "!plan：SimBriefフライトプラン取得\n"
        "!flights [ICAO]：空港発着便一覧\n"
        "!vatsim [ICAO]：VATSIMトラフィック表示"
    ), inline=False)
    e.add_field(name="📐計算", value=(
        "!td [高度] [目標] [速度]：降下開始点計算\n"
        "!xwind [RWY] [風向] [風速]：横風成分計算\n"
        "!unit [値] [lbkg/kglb]：重さ単位変換"
    ), inline=False)
    e.add_field(name="🛠 管理", value=(
        "!intro：自己紹介テンプレート表示\n"
        "!setintro / !removeintro：自己紹介自動の設定/解除\n"
        "!setlog / !removelog：削除ログ設定/解除\n"
        "!reboot：ボットの再起動（管理者用）"
    ), inline=False)
    e.set_footer(text="EFB Pro")
    await ctx.send(embed=e)

@bot.command()
async def reboot(ctx):
    await ctx.send("🔄 終了します。")
    await bot.close()

if __name__ == "__main__":
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        logger.critical("トークンが設定されていません。環境変数 'DISCORD_BOT_TOKEN' を設定してください。")
        sys.exit(1)
    bot.run(token)
