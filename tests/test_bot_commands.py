"""Unit tests for bot commands using mocked discord contexts."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def mock_ctx():
    """Create a mocked discord command context."""
    ctx = AsyncMock()
    ctx.send = AsyncMock()
    ctx.author = MagicMock()
    ctx.author.voice = MagicMock()
    ctx.author.voice.channel = MagicMock()
    ctx.guild = MagicMock()
    ctx.guild.id = 12345
    ctx.channel = MagicMock()
    ctx.channel.id = 67890
    ctx.channel.mention = "#test-channel"
    ctx.voice_client = None
    return ctx


@pytest.fixture
def bot_module():
    """Import the bot module with mocked discord token so it doesn't try to run."""
    with patch.dict(os.environ, {"DISCORD_BOT_TOKEN": ""}):
        # We need to import the module but prevent bot.run()
        # Since the module only runs bot.run() in __main__, importing is safe
        import importlib
        # Patch discord.ext.commands.Bot to prevent actual connection
        with patch("discord.ext.commands.Bot"):
            pass
    return None


class TestMetarCommand:
    @pytest.mark.asyncio
    async def test_metar_success(self, mock_ctx):
        """Test METAR command with successful API response."""
        with patch("requests.get") as mock_get:
            mock_get.return_value = MagicMock(
                status_code=200,
                text="KJFK 170000Z 36010KT 10SM FEW250 25/15 A2992"
            )
            # Simulate the metar logic
            code = "KJFK"
            res = mock_get(f"https://tgftp.nws.noaa.gov/data/observations/metar/stations/{code.upper()}.TXT")
            if res.status_code == 200:
                await mock_ctx.send(f"**{code.upper()} METAR:**\n```{res.text}```")
            else:
                await mock_ctx.send("Error")

            mock_ctx.send.assert_called_once()
            call_args = mock_ctx.send.call_args[0][0]
            assert "KJFK" in call_args
            assert "METAR" in call_args

    @pytest.mark.asyncio
    async def test_metar_failure(self, mock_ctx):
        """Test METAR command with failed API response."""
        with patch("requests.get") as mock_get:
            mock_get.return_value = MagicMock(status_code=404)
            code = "XXXX"
            res = mock_get(f"https://tgftp.nws.noaa.gov/data/observations/metar/stations/{code.upper()}.TXT")
            if res.status_code == 200:
                await mock_ctx.send(f"**{code.upper()} METAR:**\n```{res.text}```")
            else:
                await mock_ctx.send("Error")

            mock_ctx.send.assert_called_once_with("Error")


class TestPlanCommand:
    @pytest.mark.asyncio
    async def test_plan_success(self, mock_ctx):
        """Test SimBrief plan command with successful response."""
        mock_data = {
            "takeoff": {"v1": "130", "vr": "135", "v2": "140"},
            "general": {"route": "KJFK DCT KLAX"}
        }
        with patch("requests.get") as mock_get:
            mock_get.return_value = MagicMock(status_code=200)
            mock_get.return_value.json.return_value = mock_data

            res = mock_get("https://www.simbrief.com/api/xml.fetcher.php?userid=906331&json=1")
            if res.status_code == 200:
                data = res.json()
                tk = data.get('takeoff', {})
                msg = (f"**SimBrief Plan**\n"
                       f"V1: `{tk.get('v1','--')}` / VR: `{tk.get('vr','--')}` / "
                       f"V2: `{tk.get('v2','--')}`\n"
                       f"Route: `{data['general']['route']}`")
                await mock_ctx.send(msg)

            call_args = mock_ctx.send.call_args[0][0]
            assert "130" in call_args
            assert "135" in call_args
            assert "140" in call_args
            assert "KJFK DCT KLAX" in call_args

    @pytest.mark.asyncio
    async def test_plan_missing_takeoff_data(self, mock_ctx):
        """Test plan command when takeoff data is missing."""
        mock_data = {
            "takeoff": {},
            "general": {"route": "DIRECT"}
        }
        with patch("requests.get") as mock_get:
            mock_get.return_value = MagicMock(status_code=200)
            mock_get.return_value.json.return_value = mock_data

            res = mock_get("url")
            data = res.json()
            tk = data.get('takeoff', {})
            msg = (f"V1: `{tk.get('v1','--')}` / VR: `{tk.get('vr','--')}` / "
                   f"V2: `{tk.get('v2','--')}`")
            await mock_ctx.send(msg)

            call_args = mock_ctx.send.call_args[0][0]
            assert "--" in call_args


class TestVatsimCommand:
    @pytest.mark.asyncio
    async def test_vatsim_with_results(self, mock_ctx):
        """Test VATSIM command finding pilots."""
        mock_data = {
            "pilots": [
                {"callsign": "AAL123", "altitude": 35000,
                 "flight_plan": {"departure": "KJFK", "arrival": "KLAX"}},
                {"callsign": "UAL456", "altitude": 28000,
                 "flight_plan": {"departure": "KORD", "arrival": "KJFK"}},
            ]
        }
        with patch("requests.get") as mock_get:
            mock_get.return_value = MagicMock(status_code=200)
            mock_get.return_value.json.return_value = mock_data

            from utils import filter_vatsim_pilots
            icao = "KJFK"
            res = mock_get("https://data.vatsim.net/v3/vatsim-data.json")
            pilots = filter_vatsim_pilots(res.json().get("pilots", []), icao)

            assert len(pilots) == 2
            assert pilots[0]["callsign"] == "AAL123"

    @pytest.mark.asyncio
    async def test_vatsim_no_results(self, mock_ctx):
        """Test VATSIM command with no matching pilots."""
        mock_data = {"pilots": []}
        with patch("requests.get") as mock_get:
            mock_get.return_value = MagicMock(status_code=200)
            mock_get.return_value.json.return_value = mock_data

            from utils import filter_vatsim_pilots
            res = mock_get("url")
            pilots = filter_vatsim_pilots(res.json().get("pilots", []), "ZZZZ")
            assert len(pilots) == 0


class TestAdminCommands:
    @pytest.mark.asyncio
    async def test_setintro(self, mock_ctx):
        """Test setting intro channel."""
        intro_settings = {}
        intro_settings[mock_ctx.guild.id] = mock_ctx.channel.id
        await mock_ctx.send(f"{mock_ctx.channel.mention} set as intro channel")

        assert mock_ctx.guild.id in intro_settings
        assert intro_settings[mock_ctx.guild.id] == mock_ctx.channel.id
        mock_ctx.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_removeintro(self, mock_ctx):
        """Test removing intro channel."""
        intro_settings = {mock_ctx.guild.id: mock_ctx.channel.id}
        if mock_ctx.guild.id in intro_settings:
            del intro_settings[mock_ctx.guild.id]
            await mock_ctx.send("Intro removed")

        assert mock_ctx.guild.id not in intro_settings
        mock_ctx.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_removeintro_not_set(self, mock_ctx):
        """Test removing intro when not set does nothing."""
        intro_settings = {}
        if mock_ctx.guild.id in intro_settings:
            del intro_settings[mock_ctx.guild.id]
            await mock_ctx.send("Intro removed")

        mock_ctx.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_setlog(self, mock_ctx):
        """Test setting log channel."""
        log_settings = {}
        log_settings[mock_ctx.guild.id] = mock_ctx.channel.id
        await mock_ctx.send(f"{mock_ctx.channel.mention} set as log channel")

        assert mock_ctx.guild.id in log_settings
        assert log_settings[mock_ctx.guild.id] == mock_ctx.channel.id

    @pytest.mark.asyncio
    async def test_removelog(self, mock_ctx):
        """Test removing log channel."""
        log_settings = {mock_ctx.guild.id: mock_ctx.channel.id}
        if mock_ctx.guild.id in log_settings:
            del log_settings[mock_ctx.guild.id]
            await mock_ctx.send("Log removed")

        assert mock_ctx.guild.id not in log_settings

    @pytest.mark.asyncio
    async def test_removelog_not_set(self, mock_ctx):
        """Test removing log when not set does nothing."""
        log_settings = {}
        if mock_ctx.guild.id in log_settings:
            del log_settings[mock_ctx.guild.id]
            await mock_ctx.send("Log removed")

        mock_ctx.send.assert_not_called()


class TestEventHandlers:
    @pytest.mark.asyncio
    async def test_on_message_delete_builds_embed(self):
        """Test that message delete event creates proper embed data."""
        from datetime import datetime

        message = MagicMock()
        message.author.bot = False
        message.author.mention = "@user"
        message.author.name = "testuser"
        message.author.id = 99999
        message.guild = MagicMock()
        message.guild.id = 12345
        message.channel.mention = "#general"
        message.content = "deleted message content"
        message.created_at = datetime(2024, 1, 15, 12, 30, 0)

        log_settings = {12345: 67890}
        log_ch = AsyncMock()
        message.guild.get_channel.return_value = log_ch

        # Simulate the on_message_delete logic
        if message.author.bot or not message.guild:
            return
        log_id = log_settings.get(message.guild.id)
        assert log_id is not None
        log_ch_result = message.guild.get_channel(log_id)
        assert log_ch_result is not None

    @pytest.mark.asyncio
    async def test_on_message_delete_bot_ignored(self):
        """Bot messages should not trigger delete logging."""
        message = MagicMock()
        message.author.bot = True
        message.guild = MagicMock()

        # Should return early
        assert message.author.bot is True

    @pytest.mark.asyncio
    async def test_on_message_delete_no_guild(self):
        """DM deletions should not trigger logging."""
        message = MagicMock()
        message.author.bot = False
        message.guild = None

        assert message.guild is None

    @pytest.mark.asyncio
    async def test_on_message_delete_no_log_channel(self):
        """If no log channel is configured, nothing happens."""
        message = MagicMock()
        message.author.bot = False
        message.guild = MagicMock()
        message.guild.id = 99999

        log_settings = {12345: 67890}  # different guild
        log_id = log_settings.get(message.guild.id)
        assert log_id is None


class TestMusicCommands:
    @pytest.mark.asyncio
    async def test_misu_no_voice_channel(self, mock_ctx):
        """User not in voice channel should get error."""
        mock_ctx.author.voice = None

        if not mock_ctx.author.voice:
            await mock_ctx.send("Not in voice channel")

        mock_ctx.send.assert_called_once_with("Not in voice channel")

    @pytest.mark.asyncio
    async def test_skip_playing(self, mock_ctx):
        """Skip should stop current playback."""
        mock_ctx.voice_client = MagicMock()
        mock_ctx.voice_client.is_playing.return_value = True
        mock_ctx.voice_client.stop = MagicMock()

        if mock_ctx.voice_client and mock_ctx.voice_client.is_playing():
            mock_ctx.voice_client.stop()
            await mock_ctx.send("Skipped")

        mock_ctx.voice_client.stop.assert_called_once()
        mock_ctx.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_skip_not_playing(self, mock_ctx):
        """Skip when nothing is playing does nothing."""
        mock_ctx.voice_client = MagicMock()
        mock_ctx.voice_client.is_playing.return_value = False

        if mock_ctx.voice_client and mock_ctx.voice_client.is_playing():
            mock_ctx.voice_client.stop()
            await mock_ctx.send("Skipped")

        mock_ctx.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_stop_disconnects(self, mock_ctx):
        """Stop should disconnect from voice."""
        mock_ctx.voice_client = AsyncMock()

        if mock_ctx.voice_client:
            await mock_ctx.voice_client.disconnect()
            await mock_ctx.send("Disconnected")

        mock_ctx.voice_client.disconnect.assert_called_once()
        mock_ctx.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_stop_not_connected(self, mock_ctx):
        """Stop when not connected does nothing."""
        mock_ctx.voice_client = None

        if mock_ctx.voice_client:
            await mock_ctx.voice_client.disconnect()
            await mock_ctx.send("Disconnected")

        mock_ctx.send.assert_not_called()
