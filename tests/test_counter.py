import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vehicle_counter import VehicleCounter


def test_down_crossing():
    direction = VehicleCounter.crossing_direction(
        previous_y=500,
        current_y=520,
        line_y=510,
        current_x=100,
        line_x1=0,
        line_x2=200,
    )
    assert direction == "down"


def test_up_crossing():
    direction = VehicleCounter.crossing_direction(
        previous_y=520,
        current_y=500,
        line_y=510,
        current_x=100,
        line_x1=0,
        line_x2=200,
    )
    assert direction == "up"


def test_no_crossing():
    direction = VehicleCounter.crossing_direction(
        previous_y=480,
        current_y=490,
        line_y=510,
        current_x=100,
        line_x1=0,
        line_x2=200,
    )
    assert direction == ""


def test_outside_line_range():
    direction = VehicleCounter.crossing_direction(
        previous_y=500,
        current_y=520,
        line_y=510,
        current_x=300,
        line_x1=0,
        line_x2=200,
    )
    assert direction == ""
