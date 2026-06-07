"""Synthetic ADS-B-style tracks for demo (adapted from cautious-octo-carnival mock feeder)."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from uuid import uuid4

from uci_common.messages import TrackReport


@dataclass
class _Flight:
    track_id: str
    callsign: str
    icao: str
    airline: str
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    altitude: float
    speed_kts: float
    squawk: str = "1200"


class MockAdsbFeed:
    def __init__(self) -> None:
        self._start = time.time()
        self._loop_s = 20 * 60
        self._flights = self._init_flights()

    def _init_flights(self) -> list[_Flight]:
        airlines = [
            ("Delta", "DL"),
            ("United", "UA"),
            ("Southwest", "WN"),
            ("Qantas", "QF"),
            ("Emirates", "EK"),
        ]
        flights: list[_Flight] = []
        n = 0
        for idx, (name, code) in enumerate(airlines):
            for i in range(6):
                n += 1
                num = 100 + n
                squawk = "1200"
                if random.random() < 0.03:
                    squawk = random.choice(["7700", "7500", "7600"])
                flights.append(
                    _Flight(
                        track_id=f"ADS-B-{uuid4().hex[:6].upper()}",
                        callsign=f"{code}{num}",
                        icao=f"{random.randint(0, 0xFFFFFF):06X}",
                        airline=name,
                        start_lat=25.0 + idx * 8 + random.random() * 4,
                        start_lon=-95.0 + idx * 5 + random.random() * 4,
                        end_lat=35.0 + idx * 4 + random.random() * 4,
                        end_lon=-75.0 + idx * 3 + random.random() * 4,
                        altitude=8000 + random.random() * 32000,
                        speed_kts=280 + random.random() * 200,
                        squawk=squawk,
                    )
                )
        return flights

    def generate(self) -> list[TrackReport]:
        elapsed = time.time() - self._start
        progress = (elapsed % self._loop_s) / self._loop_s
        out: list[TrackReport] = []
        for f in self._flights:
            lat = f.start_lat + (f.end_lat - f.start_lat) * progress
            lon = f.start_lon + (f.end_lon - f.start_lon) * progress
            lat += math.sin(progress * math.pi * 2) * 0.4
            lon += math.cos(progress * math.pi * 2) * 0.4
            alt = f.altitude + math.sin(progress * math.pi * 4) * 1500
            heading = (progress * 360) % 360
            out.append(
                TrackReport(
                    message_id=f"TRACK-{uuid4().hex[:10].upper()}",
                    track_id=f.track_id,
                    callsign=f.callsign,
                    icao_address=f.icao,
                    latitude=lat,
                    longitude=lon,
                    altitude_feet=alt,
                    ground_speed_kts=f.speed_kts,
                    heading_deg=heading,
                    aircraft_type="Commercial Jet",
                    category="Passenger",
                    squawk=f.squawk,
                )
            )
        return out
