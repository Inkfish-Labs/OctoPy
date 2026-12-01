"""Units represented by SI base-dimension exponent vectors."""

import math
import re
from dataclasses import dataclass
from numbers import Real
from typing import Any, ClassVar, Dict, Optional, Sequence, Tuple, Union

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


_SUPERSCRIPTS = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
_SUPERSCRIPT_RUN = re.compile("[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+")
_FROM_SUPERSCRIPT = str.maketrans("⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "-0123456789")


def _format_exponent(exponent: float) -> str:
    text = f"{exponent:g}"
    if re.fullmatch(r"-?\d+", text):
        return text.translate(_SUPERSCRIPTS)
    return f"^{text}"


def _format_dimensions(dimensions: Tuple[float, ...], *, symbols: bool) -> str:
    parts = []
    for index, name, symbol in _DISPLAY_BASES:
        exponent = dimensions[index]
        if exponent == 0:
            continue
        part = symbol if symbols else name
        if exponent != 1:
            part += _format_exponent(exponent)
        parts.append(part)
    if symbols:
        return " ".join(parts) or "1"
    return " ".join(parts) or "dimensionless"


def _prefix_for_scale(scale: float) -> Optional[Tuple[str, str]]:
    if math.isclose(scale, 1.0, rel_tol=1e-12, abs_tol=0.0):
        return "", ""
    for prefix_name, prefix_symbol, prefix_scale in _PREFIXES_BY_SCALE:
        if math.isclose(scale, prefix_scale, rel_tol=1e-12, abs_tol=0.0):
            return prefix_name, prefix_symbol
    return None


@dataclass(frozen=True, eq=False)
class Unit:
    """A unit's dimensions in order: m, s, kg, A, K, mol, cd.

    The vector stores exponents only; it does not represent unit scale or
    perform conversions. Multiplication and division add and subtract exponents.
    """

    name: str
    symbol: str
    dimensions: Tuple[float, ...]
    scale: float = 1.0
    _display_style: ClassVar[str] = "name"

    def __init__(
        self, name: str, symbol: str, dimensions: Sequence[Real], scale: Real = 1.0
    ) -> None:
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
        if isinstance(scale, bool) or not isinstance(scale, Real):
            raise ValueError("scale must be a finite positive real number")
        scale = float(scale)
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError("scale must be a finite positive real number")

        object.__setattr__(self, "name", name.strip())
        object.__setattr__(self, "symbol", symbol.strip())
        object.__setattr__(self, "dimensions", dimensions)
        object.__setattr__(self, "scale", scale)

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
    def _result(
        name: str, symbol: str, dimensions: Tuple[float, ...], scale: float = 1.0
    ) -> "Unit":
        if dimensions == _DIMENSIONLESS:
            return Unit("dimensionless", "1", dimensions, scale)
        return Unit(name, symbol, dimensions, scale)

    @classmethod
    def parse(cls, value: "str | Unit") -> "Unit":
        """Parse a named/prefixed unit, including simple products, quotients and powers."""
        if isinstance(value, cls):
            return value
        if not isinstance(value, str) or not value.strip():
            raise ValueError("unit must be a non-empty string or Unit")
        original = value.strip()
        expression = original.replace("−", "-")
        expression = _SUPERSCRIPT_RUN.sub(
            lambda m: "^" + m.group().translate(_FROM_SUPERSCRIPT), expression
        )
        expression = expression.replace("per", "/")
        expression = re.sub(r"\s*([/·*])\s*", r"\1", expression.strip())
        expression = re.sub(r"\s+", "·", expression)

        denominator_index = expression.find("/")
        if denominator_index != -1:
            if expression.find("/", denominator_index + 1) != -1:
                raise ValueError(f"unsupported unit expression: {original!r}")
            numerator = expression[:denominator_index] or "1"
            denominator = expression[denominator_index + 1:] or "1"
            left = cls.parse(numerator)
            right = cls.parse(denominator)
            return left / right

        factors = re.split(r"[·*]", expression)
        if len(factors) > 1:
            result = cls.parse(factors[0])
            for factor in factors[1:]:
                result = result * cls.parse(factor)
            return result

        match = re.fullmatch(r"(.+?)(?:\^|\*\*)(-?\d+(?:\.\d+)?)", expression)
        if match:
            return cls.parse(match.group(1)) ** float(match.group(2))

        unit = _UNIT_ALIASES.get(expression) or _UNIT_ALIASES.get(expression.lower())
        if unit is not None:
            return unit

        for prefix, (prefix_name, scale) in sorted(
            _SI_PREFIXES.items(), key=lambda item: len(item[0]), reverse=True
        ):
            if not expression.startswith(prefix):
                continue
            suffix = expression[len(prefix):]
            base = _UNIT_ALIASES.get(suffix) or _UNIT_ALIASES.get(suffix.lower())
            if base is not None:
                prefix_symbol = _PREFIX_SYMBOLS.get(prefix_name, prefix)
                return cls(
                    f"{prefix_name}{base.name}",
                    f"{prefix_symbol}{base.symbol}",
                    base.dimensions,
                    base.scale * scale,
                )
        raise ValueError(f"unknown unit: {original!r}")

    def convert(self, value: Any, target: "str | Unit") -> Any:
        """Convert a numeric value from this unit to a compatible target unit."""
        target_unit = self.parse(target)
        if not self.is_compatible(target_unit):
            raise ValueError(f"cannot convert {self.symbol} to {target_unit.symbol}")
        return value * (self.scale / target_unit.scale)

    def base(self) -> "Unit":
        """Return the scale-one unit with the same dimensions."""
        if self.scale == 1.0:
            return self
        return self._result(
            _format_dimensions(self.dimensions, symbols=False),
            _format_dimensions(self.dimensions, symbols=True),
            self.dimensions,
        )

    def __mul__(self, other: object) -> Any:
        if not isinstance(other, Unit):
            return NotImplemented
        if self.is_dimensionless and self.scale == 1:
            return other
        if other.is_dimensionless and other.scale == 1:
            return self
        dimensions = tuple(a + b for a, b in zip(self.dimensions, other.dimensions))
        if self.scale != 1.0 or other.scale != 1.0:
            return self._result(
                f"{self.name} {other.name}",
                f"{self.symbol} {other.symbol}",
                dimensions,
                self.scale * other.scale,
            )
        return self._result(
            _format_dimensions(dimensions, symbols=False),
            _format_dimensions(dimensions, symbols=True),
            dimensions,
            self.scale * other.scale,
        )

    def __truediv__(self, other: object) -> Any:
        if not isinstance(other, Unit):
            return NotImplemented
        if other.is_dimensionless and other.scale == 1:
            return self
        if self.is_dimensionless and self.scale == 1:
            return other**-1
        dimensions = tuple(a - b for a, b in zip(self.dimensions, other.dimensions))
        if self.scale != 1.0 or other.scale != 1.0:
            denominator = other.symbol
            if any(char in denominator for char in " ·/*"):
                denominator = f"({denominator})"
            return Unit(
                f"{self.name} / {other.name}",
                f"{self.symbol}/{denominator}",
                dimensions,
                self.scale / other.scale,
            )
        return self._result(
            _format_dimensions(dimensions, symbols=False),
            _format_dimensions(dimensions, symbols=True),
            dimensions,
            self.scale / other.scale,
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
        if exponent == 0:
            return self._result("dimensionless", "1", dimensions)
        if exponent == 1:
            return self
        if dimensions == _DIMENSIONLESS:
            symbol = self.symbol
            if any(char in symbol for char in " ·/*"):
                symbol = f"({symbol})"
            return Unit(
                f"{self.name}{_format_exponent(exponent)}",
                f"{symbol}{_format_exponent(exponent)}" if symbol != "1" else "1",
                dimensions, self.scale**exponent,
            )
        if self.scale != 1.0:
            symbol = self.symbol
            if any(char in symbol for char in " ·/*"):
                symbol = f"({symbol})"
            return self._result(
                f"{self.name}{_format_exponent(exponent)}",
                f"{symbol}{_format_exponent(exponent)}",
                dimensions,
                self.scale**exponent,
            )
        return self._result(
            _format_dimensions(dimensions, symbols=False),
            _format_dimensions(dimensions, symbols=True),
            dimensions,
            self.scale**exponent,
        )

    def __eq__(self, other: object) -> bool:
        return self.is_compatible(other)

    def __hash__(self) -> int:
        return hash(self.dimensions)

    def to_string(
        self, prefix: Optional[str] = None, *, symbols: Optional[bool] = None
    ) -> str:
        """Render the unit according to SI symbols and recognized derived units."""
        if symbols is None:
            symbols = self._display_style == "symbol"
        unit_prefix: Optional[Tuple[str, str]] = None
        registered = _UNIT_ALIASES.get(self.symbol) is self
        display = self
        if not registered:
            derived = _DERIVED_UNITS.get(self.dimensions)
            if derived is not None:
                display = derived
                relative_scale = self.scale / display.scale
                unit_prefix = _prefix_for_scale(relative_scale)
                if unit_prefix is None:
                    display = self
                    unit_prefix = None

        prefix_name, explicit_symbol = (unit_prefix or ("", ""))
        if prefix is not None:
            prefix_name, explicit_symbol, _ = prefix_info(prefix)
        if symbols:
            if display is self and not registered and self.scale == 1.0:
                label = _format_dimensions(self.dimensions, symbols=True)
            else:
                label = display.symbol
            return f"{explicit_symbol}{label}"
        return f"{prefix_name}{display.name}"

    def __str__(self) -> str:
        return self.to_string()

    def __repr__(self) -> str:
        return (
            f"Unit(name={self.name!r}, symbol={self.symbol!r}, "
            f"dimensions={self.dimensions!r}, scale={self.scale!r})"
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
henry = Unit("henry", "H", (2, -2, 1, -2, 0, 0, 0))
hertz = Unit("hertz", "Hz", (0, -1, 0, 0, 0, 0, 0))
ampere = Unit("ampere", "A", (0, 0, 0, 1, 0, 0, 0))
volt = Unit("volt", "V", (2, -3, 1, -1, 0, 0, 0))
ohm = Unit("ohm", "Ω", (2, -3, 1, -2, 0, 0, 0))
siemens = Unit("siemens", "S", (-2, 3, -1, 2, 0, 0, 0))
weber = Unit("weber", "Wb", (2, -2, 1, -1, 0, 0, 0))
lumen = Unit("lumen", "lm", (0, 0, 0, 0, 0, 0, 1))
lux = Unit("lux", "lx", (-2, 0, 0, 0, 0, 0, 1))
becquerel = Unit("becquerel", "Bq", (0, -1, 0, 0, 0, 0, 0))
radian = Unit("radian", "rad", (0, 0, 0, 0, 0, 0, 0))
degree = Unit("degree", "°", (0, 0, 0, 0, 0, 0, 0), math.pi / 180)
gray = Unit("gray", "Gy", (2, -2, 0, 0, 0, 0, 0))
sievert = Unit("sievert", "Sv", (2, -2, 0, 0, 0, 0, 0))
katal = Unit("katal", "kat", (0, -1, 0, 0, 0, 1, 0))

gram = Unit("gram", "g", (0, 0, 1, 0, 0, 0, 0), 0.001)

_SI_PREFIXES = {
    "q": ("quecto", 1e-30),
    "r": ("ronto", 1e-27),
    "y": ("yocto", 1e-24),
    "z": ("zepto", 1e-21),
    "a": ("atto", 1e-18),
    "f": ("femto", 1e-15),
    "p": ("pico", 1e-12),
    "n": ("nano", 1e-9),
    "µ": ("micro", 1e-6),
    "μ": ("micro", 1e-6),
    "u": ("micro", 1e-6),
    "m": ("milli", 1e-3),
    "c": ("centi", 1e-2),
    "d": ("deci", 1e-1),
    "da": ("deca", 1e1),
    "h": ("hecto", 1e2),
    "k": ("kilo", 1e3),
    "M": ("mega", 1e6),
    "G": ("giga", 1e9),
    "T": ("tera", 1e12),
    "P": ("peta", 1e15),
    "E": ("exa", 1e18),
    "Z": ("zetta", 1e21),
    "Y": ("yotta", 1e24),
    "R": ("ronna", 1e27),
    "Q": ("quetta", 1e30),
    "quecto": ("quecto", 1e-30),
    "ronto": ("ronto", 1e-27),
    "yocto": ("yocto", 1e-24),
    "zepto": ("zepto", 1e-21),
    "atto": ("atto", 1e-18),
    "femto": ("femto", 1e-15),
    "pico": ("pico", 1e-12),
    "nano": ("nano", 1e-9),
    "micro": ("micro", 1e-6),
    "milli": ("milli", 1e-3),
    "centi": ("centi", 1e-2),
    "deci": ("deci", 1e-1),
    "deca": ("deca", 1e1),
    "hecto": ("hecto", 1e2),
    "kilo": ("kilo", 1e3),
    "mega": ("mega", 1e6),
    "giga": ("giga", 1e9),
    "tera": ("tera", 1e12),
    "peta": ("peta", 1e15),
    "exa": ("exa", 1e18),
    "zetta": ("zetta", 1e21),
    "yotta": ("yotta", 1e24),
    "ronna": ("ronna", 1e27),
    "quetta": ("quetta", 1e30),
}
_PREFIX_SYMBOLS = {
    "quecto": "q", "ronto": "r", "yocto": "y", "zepto": "z", "atto": "a",
    "femto": "f", "pico": "p", "nano": "n", "micro": "µ", "milli": "m",
    "centi": "c", "deci": "d", "deca": "da", "hecto": "h", "kilo": "k",
    "mega": "M", "giga": "G", "tera": "T", "peta": "P", "exa": "E",
    "zetta": "Z", "yotta": "Y", "ronna": "R", "quetta": "Q",
}

_PREFIXES_BY_SCALE = tuple(
    (prefix_name, _PREFIX_SYMBOLS[prefix_name], scale)
    for prefix, (prefix_name, scale) in _SI_PREFIXES.items()
    if prefix == prefix_name
)


def prefix_info(prefix: str) -> Tuple[str, str, float]:
    """Return the full name, symbol, and scale for an SI prefix."""
    if prefix == "auto":
        raise ValueError("auto prefix has no fixed symbol or scale")
    if not isinstance(prefix, str):
        raise ValueError(f"unsupported SI prefix: {prefix}")
    details = _SI_PREFIXES.get(prefix)
    if details is None:
        raise ValueError(f"unsupported SI prefix: {prefix}")
    prefix_name, scale = details
    return prefix_name, _PREFIX_SYMBOLS[prefix_name], scale


def valid_prefix(prefix: Any) -> bool:
    """Return whether ``prefix`` is an SI prefix or automatic prefixing."""
    return isinstance(prefix, str) and (
        prefix == "auto" or prefix in _SI_PREFIXES
    )


def auto_prefix(largest: float) -> Tuple[str, float]:
    """Choose an engineering prefix for the largest displayed magnitude."""
    if largest == 0:
        return "", 1.0
    exponent = int(math.floor(math.log10(largest) / 3) * 3)
    exponent = max(-30, min(30, exponent))
    if exponent == 0:
        return "", 1.0
    for prefix_name, prefix_symbol, scale in _PREFIXES_BY_SCALE:
        exponent_for_scale = round(math.log10(scale))
        if exponent_for_scale == exponent and exponent % 3 == 0:
            return prefix_symbol, scale
    raise ValueError(f"no SI prefix supports exponent {exponent}")


_UNIT_ALIASES: Dict[str, Unit] = {}


def _register(unit: Unit, *aliases: str) -> Unit:
    for alias in (unit.name, unit.symbol, *aliases):
        _UNIT_ALIASES[alias] = unit
    return unit


for _unit, _aliases in (
    (metre, ("meter", "meters", "metres")),
    (second, ("sec", "seconds", "secs")),
    (kilogram, ("kilograms", "kgs")),
    (gram, ("grams", "g")),
    (ampere, ("amp", "amps", "amperes")),
    (kelvin, ("kelvins",)),
    (mole, ("moles",)),
    (candela, ("candelas",)),
    (dimensionless, ("1", "")),
    (joule, ("joules",)),
    (watt, ("watts",)),
    (coulomb, ("coulombs",)),
    (newton, ("newtons",)),
    (pascal, ("pascals",)),
    (tesla, ("teslas",)),
    (farad, ("farads",)),
    (henry, ("henries",)),
    (hertz, ("cycles", "hz")),
    (volt, ("volts",)),
    (ohm, ("ohms",)),
    (siemens, ()),
    (weber, ("webers",)),
    (lumen, ("lumens",)),
    (lux, ()),
    (becquerel, ()),
    (radian, ("radians",)),
    (degree, ("degrees", "deg")),
    (gray, ()),
    (sievert, ()),
    (katal, ()),
):
    _register(_unit, *_aliases)

_DERIVED_UNITS = {}
for _unit in (
    hertz,
    newton,
    pascal,
    joule,
    watt,
    coulomb,
    volt,
    farad,
    ohm,
    siemens,
    weber,
    tesla,
    henry,
    becquerel,
    gray,
    lux,
    katal,
):
    _DERIVED_UNITS.setdefault(_unit.dimensions, _unit)


def format_unit(
    unit: Optional[Union[str, Unit]],
    prefix: Optional[str] = None,
    *,
    include_separator: bool = False,
) -> str:
    """Render a unit or custom label, optionally with an SI prefix."""
    if unit is None:
        if prefix is not None:
            raise ValueError("prefix requires a unit")
        return ""
    if isinstance(unit, Unit):
        label = unit.to_string(prefix, symbols=True)
    elif isinstance(unit, str) and unit.strip():
        prefix_symbol = prefix_info(prefix)[1] if prefix else ""
        label = f"{prefix_symbol}{unit.strip()}"
    else:
        raise ValueError("unit must be a Unit, a non-empty string, or None")
    if include_separator and label and label != "°":
        return f" {label}"
    return label
