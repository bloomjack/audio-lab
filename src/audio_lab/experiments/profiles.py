"""Bench and DUT profiles.

Profiles describe capabilities and safety limits; they do not open hardware.
A future AK4499EX profile is deliberately explicit about values that still
need confirmation from the board and datasheet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from audio_lab.calibration.voltage import VoltageCalibration


@dataclass(frozen=True)
class DacProfile:
    name: str
    max_sample_rate: int
    max_bits: int
    supports_dsd: bool = False
    valid_bits_verified: bool = False
    notes: tuple[str, ...] = ()

    def validate_fs(self, fs: int) -> None:
        if int(fs) <= 0:
            raise ValueError("fs must be positive")
        if int(fs) > int(self.max_sample_rate):
            raise ValueError(
                f"{self.name} profile supports up to {self.max_sample_rate} Hz, got {fs}"
            )

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "max_sample_rate": self.max_sample_rate,
            "max_bits": self.max_bits,
            "supports_dsd": self.supports_dsd,
            "valid_bits_verified": self.valid_bits_verified,
            "notes": list(self.notes),
        }


@dataclass(frozen=True)
class BenchProfile:
    name: str
    dac: DacProfile
    adc_name: str
    output_device_index: int | None
    input_device_index: int | None
    dtype: str = "int32"
    safety_max_dbfs: float = -20.0
    stereo: bool = True
    channel_swap: bool = False
    allowed_sample_rates: tuple[int, ...] | None = None
    adc_calibration: VoltageCalibration | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.dtype not in {"int16", "int24", "int32"}:
            raise ValueError("dtype must be int16, int24 or int32")
        if not math.isfinite(float(self.safety_max_dbfs)) or self.safety_max_dbfs > 0.0:
            raise ValueError("safety_max_dbfs must be finite and <= 0")
        if self.output_device_index is not None and self.output_device_index < 0:
            raise ValueError("output_device_index must be >= 0")
        if self.input_device_index is not None and self.input_device_index < 0:
            raise ValueError("input_device_index must be >= 0")

    def validate_fs(self, fs: int) -> None:
        """Check both DUT capability and the current bench rate lock."""
        value = int(fs)
        self.dac.validate_fs(value)
        if self.allowed_sample_rates is not None and value not in self.allowed_sample_rates:
            allowed = ", ".join(str(rate) for rate in self.allowed_sample_rates)
            raise ValueError(
                f"{self.name} is currently locked to {allowed} Hz; got {value} Hz"
            )

    def validate_level(self, dbfs: float, *, allow_loud: bool = False) -> None:
        value = float(dbfs)
        if not math.isfinite(value):
            raise ValueError("level must be finite")
        if value > 0.0:
            raise ValueError("level above 0 dBFS is not allowed")
        if value > float(self.safety_max_dbfs) and not allow_loud:
            raise ValueError(
                f"level {value:.1f} dBFS exceeds safety limit "
                f"{self.safety_max_dbfs:.1f} dBFS"
            )

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "dac": self.dac.as_dict(),
            "adc_name": self.adc_name,
            "output_device_index": self.output_device_index,
            "input_device_index": self.input_device_index,
            "dtype": self.dtype,
            "safety_max_dbfs": self.safety_max_dbfs,
            "stereo": self.stereo,
            "channel_swap": self.channel_swap,
            "allowed_sample_rates": None if self.allowed_sample_rates is None else list(self.allowed_sample_rates),
            "adc_calibration": None if self.adc_calibration is None else self.adc_calibration.as_dict(),
            "notes": list(self.notes),
        }


SONATA_BHD_PRO = DacProfile(
    name="TempoTec Sonata BHD Pro",
    max_sample_rate=384000,
    max_bits=32,
    supports_dsd=False,
    valid_bits_verified=False,
    notes=(
        "Temporary source until the AK4499EX board is available.",
        "44.1-family hardware behaviour is source-limited on this bench.",
        "32-bit WASAPI container is not evidence of 32 valid bits.",
    ),
)

AK4499EX = DacProfile(
    name="AK4499EX",
    max_sample_rate=768000,
    max_bits=32,
    supports_dsd=True,
    valid_bits_verified=False,
    notes=(
        "Capabilities and DSD modes must be confirmed against the board and datasheet.",
        "Digital filter, DSD and clock profiles are part of the future DUT profile.",
    ),
)

COSMOS_ADC_4V5 = BenchProfile(
    name="Sonata BHD Pro -> E1DA Cosmos ADC (temporary)",
    dac=SONATA_BHD_PRO,
    adc_name="E1DA Cosmos ADC PCM32/384",
    output_device_index=12,
    input_device_index=13,
    dtype="int32",
    safety_max_dbfs=-20.0,
    stereo=True,
    channel_swap=False,
    allowed_sample_rates=(176400,),
    adc_calibration=None,
    notes=(
        "Device indices must be re-probed after reconnecting hardware.",
        "Cosmos range is reported as 4.5 V; RMS/peak and absolute calibration are not yet verified.",
        "Use int32; int24 is not a metrology reference on this host.",
        "A fully differential stereo L/R cable is fitted; crosstalk is measurable.",
        "L/R were physically swapped to correct the cable; channel_swap is now False.",
        "Sonata and Cosmos are currently hardware-locked to 176.4 kHz only; do not schedule other rates.",
        "Confirm both devices are set to 24/32-bit, not 16-bit, before interpreting noise/SNR.",
    ),
)

AK4499EX_BENCH = BenchProfile(
    name="AK4499EX -> E1DA Cosmos ADC (planned)",
    dac=AK4499EX,
    adc_name="E1DA Cosmos ADC PCM32/384",
    output_device_index=None,
    input_device_index=13,
    dtype="int32",
    safety_max_dbfs=-20.0,
    adc_calibration=None,
    notes=(
        "Board is not connected; indices and DSD/PCM modes are unconfirmed.",
        "Start with low levels and confirm the output topology before loud tests.",
    ),
)

PROFILES: dict[str, BenchProfile] = {
    "sonata-cosmos": COSMOS_ADC_4V5,
    "ak4499ex": AK4499EX_BENCH,
}
