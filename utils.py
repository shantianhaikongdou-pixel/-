import requests
import logging

logger = logging.getLogger(__name__)


def fetch_url(url, as_json=False):
    """Perform an HTTP GET and return (ok, data).

    Returns ``(True, data)`` on a 200 response – where *data* is parsed JSON
    when *as_json* is True, otherwise the raw response text.  Returns
    ``(False, None)`` on any failure.
    """
    try:
        res = requests.get(url, timeout=15)
        if res.status_code != 200:
            return False, None
        return True, res.json() if as_json else res.text
    except Exception:
        logger.exception("fetch_url failed for %s", url)
        return False, None


async def ensure_voice(ctx):
    """Connect the bot to the author's voice channel.

    Returns ``True`` when the bot is connected (or already was), ``False``
    after sending an error message to *ctx*.
    """
    if not ctx.author.voice:
        await ctx.send("❌まずはボイスチャンネルに入ってね！")
        return False
    channel = ctx.author.voice.channel
    if ctx.voice_client is None:
        await channel.connect(reconnect=True, timeout=20)
    elif ctx.voice_client.channel != channel:
        await ctx.voice_client.move_to(channel)
    return True


async def send_error(ctx, detail=None):
    """Send a generic error reply, optionally appending *detail*."""
    msg = f"⚠ エラー: {detail}" if detail else "❌エラー"
    await ctx.send(msg)


def set_channel_setting(settings, guild_id, channel_id):
    """Store a guild → channel mapping and return the channel id."""
    settings[guild_id] = channel_id
    return channel_id


def remove_channel_setting(settings, guild_id):
    """Remove a guild mapping.  Returns ``True`` if it existed."""
    if guild_id in settings:
        del settings[guild_id]
        return True
    return False
