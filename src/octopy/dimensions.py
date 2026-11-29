"""Units represented by SI base-dimension exponent vectors."""

import math
from dataclasses import dataclass
from numbers import Real
from typing import Any, ClassVar, Sequence, Tuple

_DIMENSION_COUNT = 7
_DIMENSIONLESS = (0.0,) * _DIMENSION_COUNT
_DISPLAY_BASES = (
    (0, "metre", "m"),
    (2, "kilogram", "kg"),
    (1, "second", "s"),
    (3, "ampere", "A"),
    (4, "kelvin", "K"),
    (5, "mole", "mol"),
    (6, "candela", "cd"),
)


def _format_dimensions(dimensions: Tuple[float, ...], *, symbols: bool) -> str:
    parts = []
    for index, name, symbol in _DISPLAY_BASES:
        exponent = dimensions[index]
        if exponent == 0:
            continue
        part = symbol if symbols else name
        if exponent != 1:
            part += f"^{exponent:g}"
        parts.append(part)
    if symbols:
        return "".join(parts) or "1"
    return " ".join(parts) or "dimensionless"


@dataclass(frozen=True, eq=False)
class Unit:
    """A unit's dimensions in order: m, s, kg, A, K, mol, cd.

    The vector stores exponents only; it does not represent unit scale or
    perform conversions. Multiplication and division add and subtract exponents.
    """

    name: str
    symbol: str
    dimensions: Tuple[float, ...]
    _display_style: ClassVar[str] = "name"

    def __init__(self, name: str, symbol: str, dimensions: Sequence[Real]) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name must be a non-empty string")
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("symbol must be a non-empty string")
        try:
            values = tuple(dimensions)
        except TypeError as exc:
            raise ValueError("dimensions must contain seven exponents") from exc
        if len(values) != _DIMENSION_COUNT:
            raise ValueError("dimensions must contain seven exponents")
        if any(isinstance(value, bool) or not isinstance(value, Real) for value in values):
            raise ValueError("dimension exponents must be finite real numbers")
        try:
            dimensions = tuple(float(value) for value in values)
        except OverflowError as exc:
            raise ValueError("dimension exponents must be finite real numbers") from exc
        if any(not math.isfinite(value) for value in dimensions):
            raise ValueError("dimension exponents must be finite real numbers")

        object.__setattr__(self, "name", name.strip())
        object.__setattr__(self, "symbol", symbol.strip())
        object.__setattr__(self, "dimensions", dimensions)

    @classmethod
    def set_display_style(cls, style: str) -> None:
        """Set whether string formatting uses unit names or symbols."""
        if style not in ("name", "symbol"):
            raise ValueError("style must be 'name' or 'symbol'")
        cls._display_style = style

    @property
    def vector(self) -> Tuple[float, ...]:
        """Return the seven SI base-dimension exponents."""
        return self.dimensions

    @property
    def is_dimensionless(self) -> bool:
        """Whether all seven dimension exponents are zero."""
        return self.dimensions == _DIMENSIONLESS

    def is_compatible(self, other: object) -> bool:
        """Return whether ``other`` has the same physical dimensions."""
        return isinstance(other, Unit) and self.dimensions == other.dimensions

    @staticmethod
    def _result(name: str, symbol: str, dimensions: Tuple[float, ...]) -> "Unit":
        if dimensions == _DIMENSIONLESS:
            return Unit("dimensionless", "1", dimensions)
        return Unit(name, symbol, dimensions)

    def __mul__(self, other: object) -> Any:
        if not isinstance(other, Unit):
            return NotImplemented
        if self.is_dimensionless:
            return other
        if other.is_dimensionless:
            return self
        dimensions = tuple(a + b for a, b in zip(self.dimensions, other.dimensions))
        return self._result(
            _format_dimensions(dimensions, symbols=False),
            _format_dimensions(dimensions, symbols=True),
            dimensions,
        )

    def __truediv__(self, other: object) -> Any:
        if not isinstance(other, Unit):
            return NotImplemented
        if other.is_dimensionless:
            return self
        if self.is_dimensionless:
            return other**-1
        dimensions = tuple(a - b for a, b in zip(self.dimensions, other.dimensions))
        return self._result(
            _format_dimensions(dimensions, symbols=False),
            _format_dimensions(dimensions, symbols=True),
            dimensions,
        )

    def __pow__(self, power: Real) -> "Unit":
        if isinstance(power, bool) or not isinstance(power, Real):
            raise ValueError("power must be a finite real number")
        try:
            exponent = float(power)
        except OverflowError as exc:
            raise ValueError("power must be a finite real number") from exc
        if not math.isfinite(exponent):
            raise ValueError("power must be a finite real number")
        dimensions = tuple(value * exponent for value in self.dimensions)
        if dimensions == _DIMENSIONLESS:
            return self._result("dimensionless", "1", dimensions)
        if exponent == 1:
            return self
        return self._result(
            _format_dimensions(dimensions, symbols=False),
            _format_dimensions(dimensions, symbols=True),
            dimensions,
        )

    def __eq__(self, other: object) -> bool:
        return self.is_compatible(other)

    def __hash__(self) -> int:
        return hash(self.dimensions)

    def __str__(self) -> str:
        if self._display_style == "name":
            return self.name
        return _format_dimensions(self.dimensions, symbols=True)

    def __repr__(self) -> str:
        return (
            f"Unit(name={self.name!r}, symbol={self.symbol!r}, "
            f"dimensions={self.dimensions!r})"
        )


metre = Unit("metre", "m", (1, 0, 0, 0, 0, 0, 0))
meter = metre
second = Unit("second", "s", (0, 1, 0, 0, 0, 0, 0))
kilogram = Unit("kilogram", "kg", (0, 0, 1, 0, 0, 0, 0))
ampere = Unit("ampere", "A", (0, 0, 0, 1, 0, 0, 0))
kelvin = Unit("kelvin", "K", (0, 0, 0, 0, 1, 0, 0))
mole = Unit("mole", "mol", (0, 0, 0, 0, 0, 1, 0))
candela = Unit("candela", "cd", (0, 0, 0, 0, 0, 0, 1))
dimensionless = Unit("dimensionless", "1", _DIMENSIONLESS)

joule = Unit("joule", "J", (2, -2, 1, 0, 0, 0, 0))
watt = Unit("watt", "W", (2, -3, 1, 0, 0, 0, 0))
coulomb = Unit("coulomb", "C", (0, 1, 0, 1, 0, 0, 0))
newton = Unit("newton", "N", (1, -2, 1, 0, 0, 0, 0))
pascal = Unit("pascal", "Pa", (-1, -2, 1, 0, 0, 0, 0))
tesla = Unit("tesla", "T", (0, -2, 1, -1, 0, 0, 0))
farad = Unit("farad", "F", (-2, 4, -1, 2, 0, 0, 0))
