"""Measurements and independent uncertainty propagation."""

from dataclasses import dataclass
from numbers import Integral
from typing import Any, Literal, Optional, Union

import numpy as np

from .dimensions import Unit, degree, dimensionless, radian

Numeric = Union[float, np.ndarray]
Column = Union[str, int]

_SI_PREFIXES = {
    "quecto": ("q", -30), "q": ("q", -30),
    "ronto": ("r", -27), "r": ("r", -27),
    "yocto": ("y", -24), "y": ("y", -24),
    "zepto": ("z", -21), "z": ("z", -21),
    "atto": ("a", -18), "a": ("a", -18),
    "femto": ("f", -15), "f": ("f", -15),
    "pico": ("p", -12), "p": ("p", -12),
    "nano": ("n", -9), "n": ("n", -9),
    "micro": ("µ", -6), "µ": ("µ", -6), "μ": ("µ", -6), "u": ("µ", -6),
    "milli": ("m", -3), "m": ("m", -3),
    "centi": ("c", -2), "c": ("c", -2),
    "deci": ("d", -1), "d": ("d", -1),
    "deca": ("da", 1), "da": ("da", 1),
    "hecto": ("h", 2), "h": ("h", 2),
    "kilo": ("k", 3), "k": ("k", 3),
    "mega": ("M", 6), "M": ("M", 6),
    "giga": ("G", 9), "G": ("G", 9),
    "tera": ("T", 12), "T": ("T", 12),
    "peta": ("P", 15), "P": ("P", 15),
    "exa": ("E", 18), "E": ("E", 18),
    "zetta": ("Z", 21), "Z": ("Z", 21),
    "yotta": ("Y", 24), "Y": ("Y", 24),
    "ronna": ("R", 27), "R": ("R", 27),
    "quetta": ("Q", 30), "Q": ("Q", 30),
}


def _numeric(value: Any, name: str) -> np.ndarray:
    result = np.asarray(value, dtype=float)
    if not np.all(np.isfinite(result)):
        raise ValueError(f"{name} must contain only finite numbers")
    return result


def _dataframe_column(frame: Any, column: Column, role: str) -> Any:
    """Select a DataFrame column by position or exact header name."""
    if isinstance(column, bool) or not isinstance(column, (str, Integral)):
        raise TypeError(f"{role} column must be a header name or integer position")
    if isinstance(column, Integral):
        position = int(column)
        column_count = frame.shape[1]
        if position < -column_count or position >= column_count:
            raise IndexError(
                f"{role} column position {position} is outside a DataFrame "
                f"with {column_count} columns"
            )
        result = frame.iloc[:, position]
    else:
        if column not in frame.columns:
            raise KeyError(f"{role} column {column!r} was not found")
        result = frame.loc[:, column]
        if getattr(result, "ndim", 1) != 1:
            raise ValueError(f"{role} column {column!r} is duplicated in the DataFrame")
    return result


def _measurement_unit(unit: Optional[Union[str, Unit]]) -> Optional[Union[str, Unit]]:
    """Parse recognised physical units while retaining descriptive/custom labels."""
    if isinstance(unit, Unit) or unit is None:
        return unit
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError("unit must be a Unit, a non-empty string, or None")
    text = unit.strip()
    try:
        return Unit.parse(text)
    except ValueError:
        return text


_ENGINEERING_PREFIXES = {
    -30: "q", -27: "r", -24: "y", -21: "z", -18: "a", -15: "f", -12: "p", -9: "n",
    -6: "µ", -3: "m", 0: "", 3: "k", 6: "M", 9: "G", 12: "T", 15: "P", 18: "E",
    21: "Z", 24: "Y", 27: "R", 30: "Q",
}
_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def _valid_prefix(prefix: Any) -> bool:
    return isinstance(prefix, str) and (prefix == "auto" or prefix in _SI_PREFIXES)


def _auto_prefix(values: np.ndarray) -> tuple:
    """Return the symbol and scale of the multiple-of-three prefix that suits the largest value."""
    largest = float(np.max(np.abs(values))) if values.size else 0.0
    if largest == 0:
        return "", 1.0
    exponent = int(np.floor(np.log10(largest) / 3) * 3)
    exponent = max(-30, min(30, exponent))
    return _ENGINEERING_PREFIXES[exponent], 10.0**exponent


def _format_rounded(value: np.ndarray, uncertainty: Optional[np.ndarray], digits: int,
                    notation: str) -> str:
    """Round the uncertainty to ``digits`` significant figures and the value to match."""
    if value.ndim != 0:
        raise ValueError("uncertainty_digits supports scalar measurements only")
    if uncertainty is None:
        raise ValueError("uncertainty_digits requires an uncertainty")
    v, u = float(value), float(uncertainty)
    scientific = notation == "scientific" or (
        notation == "auto" and v != 0 and not 1e-3 <= abs(v) < 1e3
    )
    exponent = 0
    if scientific:
        reference = abs(v) if v != 0 else u
        exponent = int(np.floor(np.log10(reference))) if reference > 0 else 0
        v, u = v / 10.0**exponent, u / 10.0**exponent
    if u > 0:
        u_exponent = int(np.floor(np.log10(float(f"{u:.{digits - 1}e}"))))
        places = digits - 1 - u_exponent
        v, u = round(v, places), round(u, places)
        places = max(places, 0)
    else:
        places = 3
    text = f"{v:.{places}f} ± {u:.{places}f}"
    if scientific:
        return f"({text}) x 10{str(exponent).translate(_SUPERSCRIPT)}"
    return text


@dataclass(frozen=True, eq=False)
class Measurement:
    """Scalar or array of values and their absolute standard uncertainties.

    An absent uncertainty is represented by None, rather than a zero error bar.
    Arithmetic combines supplied uncertainties in quadrature, assuming operands
    are independent; absent contributions are not included.
    """

    value: Any
    uncertainty: Optional[Any] = None
    unit: Optional[Union[str, Unit]] = None
    prefix: Optional[str] = None

    def __post_init__(self) -> None:
        value = _numeric(self.value, "value").copy()
        value.setflags(write=False)
        object.__setattr__(self, "value", value)
        if self.uncertainty is not None:
            uncertainty = _numeric(self.uncertainty, "uncertainty")
            try:
                uncertainty = np.broadcast_to(uncertainty, value.shape).copy()
            except ValueError as exc:
                raise ValueError("uncertainty must be broadcastable to the value shape") from exc
            if np.any(uncertainty < 0):
                raise ValueError("uncertainty must be non-negative")
            uncertainty.setflags(write=False)
            object.__setattr__(self, "uncertainty", uncertainty)
        if self.unit is not None:
            object.__setattr__(self, "unit", _measurement_unit(self.unit))
        if self.prefix is not None:
            if self.unit is None:
                raise ValueError("prefix requires a unit")
            if not _valid_prefix(self.prefix):
                raise ValueError(f"unsupported SI prefix: {self.prefix}")

    @classmethod
    def from_estimate(
        cls, value: Any, uncertainty: Optional[Any] = None, *,
        relative: Optional[Any] = None, granularity: Optional[Any] = None,
        unit: Optional[Union[str, Unit]] = None, prefix: Optional[str] = None,
    ) -> "Measurement":
        """Create a value with known uncertainty, in the form ``value ± error``.

        Use this when the value and uncertainty are already known. Additional
        fractional (``relative``) and absolute (``granularity``) uncertainty
        contributions are combined in quadrature with ``uncertainty``.

        ``from_pm`` is retained as a shorter backwards-compatible name.
        """
        return cls.from_pm(
            value,
            uncertainty,
            relative=relative,
            granularity=granularity,
            unit=unit,
            prefix=prefix,
        )

    @classmethod
    def from_pm(
        cls, value: Any, uncertainty: Optional[Any] = None, *,
        relative: Optional[Any] = None, granularity: Optional[Any] = None,
        unit: Optional[Union[str, Unit]] = None, prefix: Optional[str] = None,
    ) -> "Measurement":
        """Compatibility name for :meth:`from_estimate`.

        ``pm`` means "plus/minus": the supplied uncertainty is an absolute
        standard uncertainty attached to an existing value.
        """
        values = _numeric(value, "value")
        terms = []
        for name, term in (("uncertainty", uncertainty), ("relative", relative),
                           ("granularity", granularity)):
            if term is None:
                continue
            numbers = _numeric(term, name)
            if np.any(numbers < 0):
                raise ValueError(f"{name} must be non-negative")
            try:
                numbers = np.broadcast_to(numbers, values.shape)
            except ValueError as exc:
                raise ValueError(f"{name} must be broadcastable to the value shape") from exc
            terms.append(numbers * np.abs(values) if name == "relative" else numbers)
        combined = np.sqrt(sum(term**2 for term in terms)) if terms else None
        return cls(values, combined, unit=unit, prefix=prefix)

    @classmethod
    def from_samples(
        cls, samples: Any, *, axis: Optional[int] = None,
        uncertainty: Literal["standard_error", "standard_deviation"] = "standard_error",
        granularity: Optional[Any] = None,
        unit: Optional[Union[str, Unit]] = None, prefix: Optional[str] = None,
    ) -> "Measurement":
        """Estimate a mean from repeated readings.

        ``uncertainty="standard_error"`` (the default) reports the uncertainty
        of the mean. Use ``"standard_deviation"`` to report the spread of the
        individual readings instead. ``granularity`` is an additional absolute
        standard uncertainty and is combined in quadrature.
        """
        if uncertainty not in ("standard_error", "standard_deviation"):
            raise ValueError(
                "uncertainty must be 'standard_error' or 'standard_deviation'"
            )
        values = _numeric(samples, "samples")
        count = values.size if axis is None else values.shape[axis]
        if count < 2:
            raise ValueError(
                "at least two measurements are needed for sample standard deviation"
            )
        mean = np.mean(values, axis=axis)
        sample_uncertainty = np.std(values, axis=axis, ddof=1)
        if uncertainty == "standard_error":
            sample_uncertainty = sample_uncertainty / np.sqrt(count)
        return cls.from_estimate(
            mean,
            sample_uncertainty,
            granularity=granularity,
            unit=unit,
            prefix=prefix,
        )

    @classmethod
    def from_stdev(
        cls, samples: Any, *, axis: Optional[int] = None, mean_error: bool = False,
        granularity: Optional[Any] = None, unit: Optional[Union[str, Unit]] = None,
        prefix: Optional[str] = None,
    ) -> "Measurement":
        """Compatibility API for repeated samples.

        New code should use :meth:`from_samples`, whose uncertainty mode is
        explicit. ``mean_error=False`` selects standard deviation; ``True``
        selects standard error.
        """
        return cls.from_samples(
            samples,
            axis=axis,
            uncertainty="standard_error" if mean_error else "standard_deviation",
            granularity=granularity,
            unit=unit,
            prefix=prefix,
        )

    @classmethod
    def from_dataframe(
        cls, frame: Any, value: Column, *, uncertainty: Optional[Column] = None,
        relative: Optional[Column] = None, granularity: Optional[Any] = None,
        unit: Optional[Union[str, Unit]] = None, prefix: Optional[str] = None,
    ) -> "Measurement":
        """Read value and uncertainty columns by header name or integer position."""
        return cls.from_pm(
            _dataframe_column(frame, value, "value"),
            None if uncertainty is None else _dataframe_column(
                frame, uncertainty, "uncertainty"
            ),
            relative=None if relative is None else _dataframe_column(
                frame, relative, "relative uncertainty"
            ),
            granularity=granularity,
            unit=unit,
            prefix=prefix,
        )

    @classmethod
    def from_csv(
        cls, source: Any, value: Column, *, uncertainty: Optional[Column] = None,
        relative: Optional[Column] = None, granularity: Optional[Any] = None,
        unit: Optional[Union[str, Unit]] = None, prefix: Optional[str] = None,
        **read_csv_kwargs: Any,
    ) -> "Measurement":
        """Read a CSV file and build a measurement from selected columns."""
        import pandas as pd

        frame = pd.read_csv(source, **read_csv_kwargs)
        return cls.from_dataframe(
            frame,
            value,
            uncertainty=uncertainty,
            relative=relative,
            granularity=granularity,
            unit=unit,
            prefix=prefix,
        )

    def relative_uncertainty(self) -> Optional[np.ndarray]:
        """Return fractional uncertainty; zero-valued measurements have no relative error."""
        if self.uncertainty is None:
            return None
        if np.any(self.value == 0):
            raise ValueError("relative uncertainty is undefined for zero-valued measurements")
        return self.uncertainty / np.abs(self.value)

    def mean(self, *, axis: Optional[int] = None) -> "Measurement":
        """Return the mean with standard error and independent uncertainties combined."""
        result = Measurement.from_stdev(self.value, axis=axis, mean_error=True)
        uncertainty = result.uncertainty
        if self.uncertainty is not None:
            count = self.value.size if axis is None else self.value.shape[axis]
            propagated = np.hypot.reduce(self.uncertainty, axis=axis) / count
            uncertainty = np.hypot(uncertainty, propagated)
        return Measurement(result.value, uncertainty, unit=self.unit, prefix=self.prefix)

    def to(self, unit: Union[str, Unit]) -> "Measurement":
        """Convert this measurement to a compatible physical unit."""
        target = Unit.parse(unit)
        if not isinstance(self.unit, Unit):
            raise ValueError("to() requires a recognised source Unit")
        value = self.unit.convert(self.value, target)
        uncertainty = None
        if self.uncertainty is not None:
            uncertainty = self.unit.convert(self.uncertainty, target)
        return Measurement(value, uncertainty, unit=target)

    def _binary(self, other: Any, operation: str) -> "Measurement":
        if not isinstance(other, Measurement):
            other_unit = getattr(other, "unit", None)
            other = Measurement(other, unit=other_unit if isinstance(other_unit, Unit) else None)
        a, b = self.value, other.value
        da_uncertainty = self.uncertainty
        db_uncertainty = other.uncertainty
        self_unit = self.unit if isinstance(self.unit, Unit) else None
        other_unit = other.unit if isinstance(other.unit, Unit) else None
        if operation in ("add", "subtract") and self_unit is not None and other_unit is not None:
            factor = other_unit.scale / self_unit.scale
            if not self_unit.is_compatible(other_unit):
                raise ValueError("cannot add or subtract measurements with incompatible units")
            b = b * factor
            if db_uncertainty is not None:
                db_uncertainty = db_uncertainty * factor
        if operation == "add":
            result, da, db = a + b, 1, 1
        elif operation == "subtract":
            result, da, db = a - b, 1, -1
        elif operation == "multiply":
            result, da, db = a * b, b, a
        else:
            if np.any(b == 0):
                raise ZeroDivisionError("cannot divide by a zero-valued measurement")
            result, da, db = a / b, 1 / b, -a / b**2
        terms = []
        if da_uncertainty is not None:
            terms.append((da * da_uncertainty) ** 2)
        if db_uncertainty is not None:
            terms.append((db * db_uncertainty) ** 2)
        unit = None
        if operation in ("add", "subtract"):
            if self_unit is not None and other_unit is not None:
                if not self_unit.is_compatible(other_unit):
                    raise ValueError("cannot add or subtract measurements with incompatible units")
                unit = self_unit
            else:
                unit = self_unit or other_unit
        elif self_unit is not None and other_unit is not None:
            unit = self_unit * other_unit if operation == "multiply" else self_unit / other_unit
        else:
            unit = self_unit or other_unit
            if operation == "divide" and self_unit is None and other_unit is not None:
                unit = dimensionless / other_unit
        uncertainty = np.sqrt(sum(terms)) if terms else None
        if isinstance(unit, Unit) and unit.is_dimensionless and unit.scale != 1.0:
            result = result * unit.scale
            if uncertainty is not None:
                uncertainty = uncertainty * unit.scale
            unit = dimensionless
        return Measurement(result, uncertainty, unit=unit)

    def __add__(self, other: Any) -> "Measurement":
        return self._binary(other, "add")

    __radd__ = __add__

    def __sub__(self, other: Any) -> "Measurement":
        return self._binary(other, "subtract")

    def __rsub__(self, other: Any) -> "Measurement":
        return Measurement(other)._binary(self, "subtract")

    def __mul__(self, other: Any) -> "Measurement":
        return self._binary(other, "multiply")

    __rmul__ = __mul__

    def __truediv__(self, other: Any) -> "Measurement":
        return self._binary(other, "divide")

    def __rtruediv__(self, other: Any) -> "Measurement":
        return Measurement(other)._binary(self, "divide")

    def __pow__(self, power: float) -> "Measurement":
        if not np.isfinite(power):
            raise ValueError("power must be finite")
        with np.errstate(divide="raise", invalid="raise", over="raise"):
            result = self.value**power
            if self.uncertainty is None:
                uncertainty = None
            elif power == 0:
                uncertainty = np.zeros_like(self.value)
            else:
                uncertainty = np.abs(power * self.value ** (power - 1)) * self.uncertainty
        unit = self.unit**power if isinstance(self.unit, Unit) else None
        if isinstance(unit, Unit) and unit.is_dimensionless and unit.scale != 1.0:
            result = result * unit.scale
            if uncertainty is not None:
                uncertainty = uncertainty * unit.scale
            unit = dimensionless
        return Measurement(result, uncertainty, unit=unit)

    def apply(self, function: Any, derivative: Any = None, *, step: float = 1e-6) -> "Measurement":
        """Apply a function and propagate uncertainty to first order.

        ``derivative`` gives d(function)/d(value); when omitted it is estimated by a
        central difference. Units are not carried over.
        """
        values = self.value
        with np.errstate(all="ignore"):
            result = np.asarray(function(values), dtype=float)
            uncertainty = None
            if self.uncertainty is not None:
                if derivative is None:
                    h = step * np.maximum(np.abs(values), 1.0)
                    slope = (np.asarray(function(values + h), dtype=float)
                             - np.asarray(function(values - h), dtype=float)) / (2 * h)
                else:
                    slope = np.asarray(derivative(values), dtype=float)
                uncertainty = np.abs(slope) * self.uncertainty
        return Measurement(result, uncertainty)

    def to_string(
        self,
        format: Literal["auto", "raw", "scientific"] = "auto",
        *,
        decimals: Optional[int] = 3,
        unit: Optional[Union[str, Unit]] = None,
        prefix: Optional[str] = None,
        uncertainty_digits: Optional[int] = None,
    ) -> str:
        """Format the measurement, optionally overriding its display unit and prefix.

        ``prefix="auto"`` picks the multiple-of-three SI prefix that suits the
        magnitude. ``uncertainty_digits`` rounds a scalar's uncertainty to that
        many significant figures and the value to match, e.g. ``1.2 ± 0.1 kΩ``.
        """
        if format not in ("auto", "raw", "scientific"):
            raise ValueError("format must be 'auto', 'raw', or 'scientific'")
        if uncertainty_digits is not None and (
            not isinstance(uncertainty_digits, int) or isinstance(uncertainty_digits, bool)
            or uncertainty_digits < 1
        ):
            raise ValueError("uncertainty_digits must be a positive integer or None")
        if decimals is not None and (
            not isinstance(decimals, int) or isinstance(decimals, bool) or decimals < 0
        ):
            raise ValueError("decimals must be a non-negative integer or None")

        display_unit = self.unit if unit is None else _measurement_unit(unit)
        display_prefix = self.prefix if unit is None and prefix is None else prefix
        if isinstance(display_unit, str) and not display_unit.strip():
            raise ValueError("unit must be a non-empty string")
        if display_unit is not None and not isinstance(display_unit, (str, Unit)):
            raise ValueError("unit must be a Unit, a non-empty string, or None")
        if display_prefix is not None and display_unit is None:
            raise ValueError("prefix requires a unit")
        prefix_symbol = ""
        scale = 1.0
        value = self.value
        uncertainty = self.uncertainty
        label_unit: Optional[Union[str, Unit]] = display_unit
        if isinstance(display_unit, Unit):
            source_unit = self.unit if isinstance(self.unit, Unit) else None
            if source_unit is not None:
                value = source_unit.convert(value, display_unit)
                if uncertainty is not None:
                    uncertainty = source_unit.convert(uncertainty, display_unit)
            if display_prefix is not None:
                base_unit = display_unit.base()
                physical_scale = display_unit.scale / base_unit.scale
                value = value * physical_scale
                if uncertainty is not None:
                    uncertainty = uncertainty * physical_scale
                label_unit = base_unit
        if display_prefix is not None:
            if not _valid_prefix(display_prefix):
                raise ValueError(f"unsupported SI prefix: {display_prefix}")
            if display_prefix == "auto":
                prefix_symbol, scale = _auto_prefix(value)
            else:
                prefix_symbol, exponent = _SI_PREFIXES[display_prefix]
                scale = 10.0**exponent

        value = value / scale
        uncertainty = None if uncertainty is None else uncertainty / scale
        if not np.all(np.isfinite(value)) or (
            uncertainty is not None and not np.all(np.isfinite(uncertainty))
        ):
            raise ValueError("prefix scaling produces non-finite display values")

        def format_number(number: float) -> str:
            use_scientific = format == "scientific" or (
                format == "auto" and number != 0 and not 1e-3 <= abs(number) < 1e3
            )
            if not use_scientific:
                return str(number) if decimals is None else f"{number:.{decimals}f}"
            if decimals is None:
                mantissa, exponent = np.format_float_scientific(
                    np.float64(number), unique=True, trim="-"
                ).split("e")
            else:
                mantissa, exponent = f"{number:.{decimals}e}".split("e")
            superscript_exponent = str(int(exponent)).translate(
                str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
            )
            return f"{mantissa} x 10{superscript_exponent}"

        def format_values(values: np.ndarray) -> str:
            if values.ndim == 0:
                return format_number(float(values))
            return np.array2string(
                values, formatter={"float_kind": format_number}
            )

        if uncertainty_digits is not None:
            result = _format_rounded(value, uncertainty, uncertainty_digits, format)
        else:
            result = format_values(value)
            if uncertainty is not None:
                result += f" ± {format_values(uncertainty)}"
        if label_unit is not None and not (
            isinstance(label_unit, Unit)
            and label_unit.is_dimensionless
            and label_unit.symbol == "1"
        ):
            label = label_unit.symbol if isinstance(label_unit, Unit) else label_unit
            result += f" {prefix_symbol}{label}"
        return result

    def set_unit(
        self, unit: Optional[Union[str, Unit]], prefix: Optional[str] = None
    ) -> None:
        """Set unit metadata; Unit objects participate in dimensional arithmetic."""
        unit = _measurement_unit(unit)
        if prefix is not None:
            if unit is None:
                raise ValueError("prefix requires a unit")
            if not _valid_prefix(prefix):
                raise ValueError(f"unsupported SI prefix: {prefix}")
        object.__setattr__(self, "unit", unit)
        object.__setattr__(self, "prefix", prefix)

    def __str__(self) -> str:
        return self.to_string()


def _lift(name: str, function: Any, derivative: Any, valid: Any, summary: str) -> Any:
    def wrapper(x: Any) -> Measurement:
        measurement = x if isinstance(x, Measurement) else Measurement(x)
        if not np.all(valid(measurement.value, measurement.uncertainty is not None)):
            raise ValueError(f"{name} is undefined, or has no finite derivative, for these values")
        return measurement.apply(function, derivative)

    wrapper.__name__ = name
    wrapper.__qualname__ = name
    wrapper.__doc__ = (
        f"{summary} Returns a Measurement with first-order propagated uncertainty; "
        "units are not carried over."
    )
    return wrapper


def _angle_in_radians(x: Any, degrees: bool) -> Measurement:
    if not isinstance(degrees, bool):
        raise TypeError("degrees must be a boolean")
    measurement = x if isinstance(x, Measurement) else Measurement(x)
    if isinstance(measurement.unit, Unit):
        if not measurement.unit.is_dimensionless:
            raise ValueError("trigonometric functions require an angle or dimensionless value")
        return measurement.to(radian)
    if measurement.unit is not None:
        raise ValueError("trigonometric functions require a recognised Unit")
    if degrees:
        scale = degree.convert(1.0, radian)
        return Measurement(
            measurement.value * scale,
            None if measurement.uncertainty is None else measurement.uncertainty * scale,
            unit=radian,
        )
    return Measurement(measurement.value, measurement.uncertainty, unit=radian)


def _lift_angle(name: str, function: Any, derivative: Any, valid: Any, summary: str) -> Any:
    def wrapper(x: Any, *, degrees: bool = False) -> Measurement:
        measurement = _angle_in_radians(x, degrees)
        if not np.all(valid(measurement.value, measurement.uncertainty is not None)):
            raise ValueError(f"{name} is undefined, or has no finite derivative, for these values")
        return measurement.apply(function, derivative)

    wrapper.__name__ = name
    wrapper.__qualname__ = name
    wrapper.__doc__ = (
        f"{summary} Returns a Measurement with first-order propagated uncertainty; "
        "plain values are radians unless ``degrees=True``, and angle units are converted "
        "automatically. The result is dimensionless."
    )
    return wrapper


def _lift_inverse_angle(
    name: str, function: Any, derivative: Any, valid: Any, summary: str
) -> Any:
    def wrapper(x: Any, *, degrees: bool = False) -> Measurement:
        if not isinstance(degrees, bool):
            raise TypeError("degrees must be a boolean")
        measurement = x if isinstance(x, Measurement) else Measurement(x)
        if isinstance(measurement.unit, Unit):
            if not measurement.unit.is_dimensionless:
                raise ValueError(f"{name} requires a dimensionless input")
            measurement = measurement.to(dimensionless)
        elif measurement.unit is not None:
            raise ValueError(f"{name} requires a recognised dimensionless Unit")
        if not np.all(valid(measurement.value, measurement.uncertainty is not None)):
            raise ValueError(f"{name} is undefined, or has no finite derivative, for these values")
        result = measurement.apply(function, derivative)
        result.set_unit(radian)
        return result.to(degree) if degrees else result

    wrapper.__name__ = name
    wrapper.__qualname__ = name
    wrapper.__doc__ = (
        f"{summary} Returns a Measurement in radians unless ``degrees=True``, with "
        "first-order propagated uncertainty."
    )
    return wrapper


sin = _lift_angle(
    "sin", np.sin, np.cos, lambda v, _: np.isfinite(v), "Sine of an angle."
)
cos = _lift_angle(
    "cos", np.cos, lambda v: -np.sin(v), lambda v, _: np.isfinite(v),
    "Cosine of an angle.",
)
tan = _lift_angle(
    "tan", np.tan, lambda v: 1 / np.cos(v) ** 2,
    lambda v, _: np.abs(np.cos(v)) > 1e-12, "Tangent of an angle.",
)
arcsin = _lift_inverse_angle(
    "arcsin", np.arcsin, lambda v: 1 / np.sqrt(1 - v**2),
    lambda v, u: np.abs(v) <= 1 if not u else np.abs(v) < 1,
    "Inverse sine; requires |value| <= 1.",
)
arccos = _lift_inverse_angle(
    "arccos", np.arccos, lambda v: -1 / np.sqrt(1 - v**2),
    lambda v, u: np.abs(v) <= 1 if not u else np.abs(v) < 1,
    "Inverse cosine; requires |value| <= 1.",
)
arctan = _lift_inverse_angle(
    "arctan", np.arctan, lambda v: 1 / (1 + v**2), lambda v, _: np.isfinite(v),
    "Inverse tangent.",
)
sinh = _lift_angle(
    "sinh", np.sinh, np.cosh, lambda v, _: np.isfinite(v), "Hyperbolic sine of an angle."
)
cosh = _lift_angle(
    "cosh", np.cosh, np.sinh, lambda v, _: np.isfinite(v), "Hyperbolic cosine of an angle."
)
tanh = _lift_angle(
    "tanh", np.tanh, lambda v: 1 / np.cosh(v) ** 2, lambda v, _: np.isfinite(v),
    "Hyperbolic tangent of an angle."
)
sinh.__module__ = cosh.__module__ = tanh.__module__ = __name__
sin.__module__ = cos.__module__ = tan.__module__ = __name__
arcsin.__module__ = arccos.__module__ = arctan.__module__ = __name__


exp = _lift("exp", np.exp, np.exp, lambda v, _: np.isfinite(v), "Exponential, e**value.")
log = _lift("log", np.log, lambda v: 1 / v, lambda v, _: v > 0,
            "Natural logarithm; requires a positive value.")
log10 = _lift("log10", np.log10, lambda v: 1 / (v * np.log(10)), lambda v, _: v > 0,
              "Base-10 logarithm; requires a positive value.")
sqrt = _lift("sqrt", np.sqrt, lambda v: 0.5 / np.sqrt(v), lambda v, u: v > 0 if u else v >= 0,
             "Square root; requires a positive value (zero is allowed without uncertainty).")


def unpack_measurements(data: Any) -> tuple:
    """Return numerical data and errors, including a Series of scalar Measurements."""
    if isinstance(data, Measurement):
        return data.value, data.uncertainty
    if hasattr(data, "__iter__") and not isinstance(data, (str, bytes)):
        items = list(data)
        if any(isinstance(item, Measurement) for item in items):
            if not all(isinstance(item, Measurement) and item.value.ndim == 0 for item in items):
                raise ValueError("a measurement column must contain only scalar Measurements")
            values = np.array([item.value.item() for item in items])
            if any(item.uncertainty is None for item in items):
                if not all(item.uncertainty is None for item in items):
                    raise ValueError("measurement column mixes known and missing uncertainties")
                return values, None
            return values, np.array([item.uncertainty.item() for item in items])
    return data, None
