"""Unit tests for utils.py - pure computation functions."""

import math
import pytest
from utils import (
    calculate_descent,
    calculate_crosswind,
    convert_unit,
    filter_vatsim_pilots,
    format_flight_board,
    is_intro_template_message,
    should_process_intro,
)


# --- Tests for calculate_descent ---

class TestCalculateDescent:
    def test_basic_descent(self):
        result = calculate_descent(30000, 0, 450)
        assert result["distance_nm"] == pytest.approx(90.0)
        assert result["rate_fpm"] == 2250

    def test_partial_descent(self):
        result = calculate_descent(10000, 3000, 200)
        assert result["distance_nm"] == pytest.approx(21.0)
        assert result["rate_fpm"] == 1000

    def test_same_altitude(self):
        result = calculate_descent(5000, 5000, 300)
        assert result["distance_nm"] == pytest.approx(0.0)
        assert result["rate_fpm"] == 1500

    def test_negative_descent(self):
        """When target is higher than current (climb scenario)."""
        result = calculate_descent(5000, 10000, 300)
        assert result["distance_nm"] == pytest.approx(-15.0)
        assert result["rate_fpm"] == 1500

    def test_zero_ground_speed(self):
        result = calculate_descent(30000, 0, 0)
        assert result["distance_nm"] == pytest.approx(90.0)
        assert result["rate_fpm"] == 0

    def test_large_altitude_difference(self):
        result = calculate_descent(41000, 0, 500)
        assert result["distance_nm"] == pytest.approx(123.0)
        assert result["rate_fpm"] == 2500


# --- Tests for calculate_crosswind ---

class TestCalculateCrosswind:
    def test_direct_crosswind(self):
        """Wind perpendicular to runway gives full crosswind."""
        result = calculate_crosswind("09", 360, 20)
        assert result == pytest.approx(20.0, abs=0.1)

    def test_headwind(self):
        """Wind aligned with runway gives zero crosswind."""
        result = calculate_crosswind("09", 90, 20)
        assert result == pytest.approx(0.0, abs=0.01)

    def test_tailwind(self):
        """Wind opposite to runway gives zero crosswind."""
        result = calculate_crosswind("09", 270, 20)
        assert result == pytest.approx(0.0, abs=0.01)

    def test_45_degree_wind(self):
        """45-degree offset gives ~70.7% of wind speed."""
        result = calculate_crosswind("09", 45, 20)
        expected = abs(20 * math.sin(math.radians(abs(90 - 45))))
        assert result == pytest.approx(expected, abs=0.1)

    def test_runway_with_letter(self):
        """Runway with L/R/C suffix."""
        result = calculate_crosswind("27L", 360, 10)
        expected = abs(10 * math.sin(math.radians(abs(270 - 360))))
        assert result == pytest.approx(expected, abs=0.1)

    def test_zero_wind_speed(self):
        result = calculate_crosswind("09", 180, 0)
        assert result == pytest.approx(0.0)

    def test_invalid_runway(self):
        with pytest.raises(ValueError, match="Invalid runway designator"):
            calculate_crosswind("XX", 180, 10)

    def test_runway_36(self):
        """Runway 36 = heading 360."""
        result = calculate_crosswind("36", 90, 15)
        expected = abs(15 * math.sin(math.radians(abs(360 - 90))))
        assert result == pytest.approx(expected, abs=0.1)


# --- Tests for convert_unit ---

class TestConvertUnit:
    def test_lb_to_kg(self):
        result = convert_unit(100, "lbkg")
        assert result["result"] == pytest.approx(45.36, abs=0.01)
        assert "LB" in result["label"]
        assert "KG" in result["label"]

    def test_kg_to_lb(self):
        result = convert_unit(100, "kglb")
        assert result["result"] == pytest.approx(220.46, abs=0.01)
        assert "KG" in result["label"]
        assert "LB" in result["label"]

    def test_zero_lb_to_kg(self):
        result = convert_unit(0, "lbkg")
        assert result["result"] == pytest.approx(0.0)

    def test_zero_kg_to_lb(self):
        result = convert_unit(0, "kglb")
        assert result["result"] == pytest.approx(0.0)

    def test_roundtrip_conversion(self):
        """Converting lb->kg->lb should return original value."""
        original = 150.0
        kg = convert_unit(original, "lbkg")["result"]
        lb = convert_unit(kg, "kglb")["result"]
        assert lb == pytest.approx(original, abs=0.01)

    def test_invalid_mode(self):
        with pytest.raises(ValueError, match="Unknown conversion mode"):
            convert_unit(100, "invalid")

    def test_negative_value(self):
        result = convert_unit(-10, "lbkg")
        assert result["result"] == pytest.approx(-4.536, abs=0.01)

    def test_large_value(self):
        result = convert_unit(100000, "lbkg")
        assert result["result"] == pytest.approx(45359.24, abs=1.0)


# --- Tests for filter_vatsim_pilots ---

class TestFilterVatsimPilots:
    def test_filter_by_departure(self):
        pilots = [
            {"callsign": "AAL123", "altitude": 35000,
             "flight_plan": {"departure": "KJFK", "arrival": "KLAX"}},
            {"callsign": "UAL456", "altitude": 28000,
             "flight_plan": {"departure": "KORD", "arrival": "KJFK"}},
        ]
        result = filter_vatsim_pilots(pilots, "KJFK")
        assert len(result) == 2

    def test_filter_by_arrival(self):
        pilots = [
            {"callsign": "AAL123", "altitude": 35000,
             "flight_plan": {"departure": "KORD", "arrival": "KLAX"}},
            {"callsign": "UAL456", "altitude": 28000,
             "flight_plan": {"departure": "KORD", "arrival": "KJFK"}},
        ]
        result = filter_vatsim_pilots(pilots, "KJFK")
        assert len(result) == 1
        assert result[0]["callsign"] == "UAL456"

    def test_case_insensitive(self):
        pilots = [
            {"callsign": "AAL123", "altitude": 35000,
             "flight_plan": {"departure": "KJFK", "arrival": "KLAX"}},
        ]
        result = filter_vatsim_pilots(pilots, "kjfk")
        assert len(result) == 1

    def test_no_matches(self):
        pilots = [
            {"callsign": "AAL123", "altitude": 35000,
             "flight_plan": {"departure": "KORD", "arrival": "KLAX"}},
        ]
        result = filter_vatsim_pilots(pilots, "KJFK")
        assert len(result) == 0

    def test_max_five_results(self):
        pilots = [
            {"callsign": f"AAL{i}", "altitude": 30000,
             "flight_plan": {"departure": "KJFK", "arrival": "KLAX"}}
            for i in range(10)
        ]
        result = filter_vatsim_pilots(pilots, "KJFK")
        assert len(result) == 5

    def test_missing_flight_plan(self):
        pilots = [
            {"callsign": "AAL123", "altitude": 35000, "flight_plan": None},
            {"callsign": "UAL456", "altitude": 28000},
        ]
        result = filter_vatsim_pilots(pilots, "KJFK")
        assert len(result) == 0

    def test_empty_pilots_list(self):
        result = filter_vatsim_pilots([], "KJFK")
        assert len(result) == 0


# --- Tests for format_flight_board ---

class TestFormatFlightBoard:
    def test_basic_formatting(self):
        arrivals = [{"callsign": "AAL123 "}, {"callsign": "UAL456 "}]
        departures = [{"callsign": "DAL789 "}]
        result = format_flight_board(arrivals, departures)
        assert result["arrivals"] == ["AAL123", "UAL456"]
        assert result["departures"] == ["DAL789"]

    def test_max_entries(self):
        arrivals = [{"callsign": f"AAL{i}  "} for i in range(10)]
        result = format_flight_board(arrivals, [], max_entries=3)
        assert len(result["arrivals"]) == 3

    def test_empty_lists(self):
        result = format_flight_board([], [])
        assert result["arrivals"] == []
        assert result["departures"] == []

    def test_none_lists(self):
        result = format_flight_board(None, None)
        assert result["arrivals"] == []
        assert result["departures"] == []

    def test_strips_whitespace(self):
        arrivals = [{"callsign": "  AAL123  "}]
        result = format_flight_board(arrivals, [])
        assert result["arrivals"] == ["AAL123"]


# --- Tests for is_intro_template_message ---

class TestIsIntroTemplateMessage:
    def test_matches_template(self):
        content = "**\U0001f4dd\u81ea\u7d39\u30c6\u30d7 **\nsome content"
        assert is_intro_template_message(content) is True

    def test_no_match(self):
        assert is_intro_template_message("Hello world") is False

    def test_empty_string(self):
        assert is_intro_template_message("") is False


# --- Tests for should_process_intro ---

class TestShouldProcessIntro:
    def test_should_process(self):
        settings = {123: 456}
        assert should_process_intro("hello", 123, 456, settings) is True

    def test_wrong_guild(self):
        settings = {123: 456}
        assert should_process_intro("hello", 999, 456, settings) is False

    def test_wrong_channel(self):
        settings = {123: 456}
        assert should_process_intro("hello", 123, 789, settings) is False

    def test_command_prefix(self):
        settings = {123: 456}
        assert should_process_intro("!help", 123, 456, settings) is False

    def test_empty_settings(self):
        assert should_process_intro("hello", 123, 456, {}) is False
