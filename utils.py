"""Utility functions for the EFB Pro Discord bot.

Extracts pure computation logic for testability.
"""

import math
import re


def calculate_descent(current_alt: int, target_alt: int, ground_speed: int) -> dict:
    """Calculate top-of-descent point.

    Args:
        current_alt: Current altitude in feet.
        target_alt: Target altitude in feet.
        ground_speed: Ground speed in knots.

    Returns:
        dict with 'distance_nm' (NM before target to begin descent)
        and 'rate_fpm' (descent rate in feet per minute).
    """
    distance_nm = ((current_alt - target_alt) / 1000) * 3
    rate_fpm = ground_speed * 5
    return {"distance_nm": distance_nm, "rate_fpm": rate_fpm}


def calculate_crosswind(runway: str, wind_direction: int, wind_speed: int) -> float:
    """Calculate crosswind component.

    Args:
        runway: Runway designator (e.g. '09', '27L').
        wind_direction: Wind direction in degrees.
        wind_speed: Wind speed in knots.

    Returns:
        Crosswind component in knots.

    Raises:
        ValueError: If runway designator contains no digits.
    """
    match = re.search(r'\d+', runway)
    if not match:
        raise ValueError(f"Invalid runway designator: {runway}")
    runway_heading = int(match.group()) * 10
    crosswind = abs(wind_speed * math.sin(math.radians(abs(runway_heading - wind_direction))))
    return crosswind


def convert_unit(value: float, mode: str) -> dict:
    """Convert between weight units.

    Args:
        value: Numeric value to convert.
        mode: Conversion mode - 'lbkg' (pounds to kg) or 'kglb' (kg to pounds).

    Returns:
        dict with 'result' (converted value) and 'label' (description string).

    Raises:
        ValueError: If mode is not 'lbkg' or 'kglb'.
    """
    if mode == "lbkg":
        result = value / 2.20462
        return {"result": result, "label": f"{value} LB -> {result:.1f} KG"}
    elif mode == "kglb":
        result = value * 2.20462
        return {"result": result, "label": f"{value} KG -> {result:.1f} LB"}
    else:
        raise ValueError(f"Unknown conversion mode: {mode}")


def filter_vatsim_pilots(pilots: list, icao: str) -> list:
    """Filter VATSIM pilots by departure or arrival ICAO.

    Args:
        pilots: List of pilot dicts from VATSIM API.
        icao: ICAO airport code to filter by.

    Returns:
        List of matching pilots (max 5).
    """
    icao_upper = icao.upper()
    matching = [
        p for p in pilots
        if (p.get("flight_plan") or {}).get("departure") == icao_upper
        or (p.get("flight_plan") or {}).get("arrival") == icao_upper
    ]
    return matching[:5]


def format_flight_board(arrivals: list, departures: list, max_entries: int = 5) -> dict:
    """Format flight board data.

    Args:
        arrivals: List of arrival flight dicts.
        departures: List of departure flight dicts.
        max_entries: Maximum entries per category.

    Returns:
        dict with 'arrivals' and 'departures' as formatted string lists.
    """
    arr_lines = [f"{f['callsign'].strip()}" for f in arrivals[:max_entries]] if arrivals else []
    dep_lines = [f"{f['callsign'].strip()}" for f in departures[:max_entries]] if departures else []
    return {"arrivals": arr_lines, "departures": dep_lines}


def is_intro_template_message(content: str) -> bool:
    """Check if a message contains the intro template marker."""
    return "**\U0001f4dd\u81ea\u7d39\u30c6\u30d7 **" in content


def should_process_intro(message_content: str, guild_id: int, channel_id: int,
                         intro_settings: dict) -> bool:
    """Determine if an intro template should be re-posted.

    Args:
        message_content: The message content.
        guild_id: The guild/server ID.
        channel_id: The channel ID where message was sent.
        intro_settings: Dict mapping guild IDs to intro channel IDs.

    Returns:
        True if the intro template should be re-posted.
    """
    if guild_id not in intro_settings:
        return False
    if channel_id != intro_settings[guild_id]:
        return False
    if message_content.startswith('!'):
        return False
    return True
