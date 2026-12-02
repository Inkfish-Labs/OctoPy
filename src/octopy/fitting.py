"""Least-squares fitting of arbitrary models, with built-in electronics models."""

import inspect
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Sequence, Tuple, Union

import numpy as np
from scipy.optimize import curve_fit, least_squares
from scipy.stats import chi2

from .dimensions import Unit
from .measurement import Measurement, unpack_measurements

Model = Callable[..., Any]
ModelSpec = Optional[Union[str, Model]]
Errors = Union[float, Sequence[float]]
PlotErrors = Union[float, Sequence[float], Sequence[Sequence[float]]]
FitUnit = Optional[Union[str, Unit]]


class _FittedValues(Measurement):
    """Array-like Measurement retaining the existing numeric fit API."""

    def __array__(self, dtype: Any = None, copy: Any = None) -> np.ndarray:
        values = np.asarray(self.value, dtype=dtype)
        return values.copy() if copy else values

    def __len__(self) -> int:
        return len(self.value)

    def __iter__(self):
        return iter(self.value)

    def __getitem__(self, index: Any) -> Any:
        return self.value[index]


def _data_unit(data: Any) -> FitUnit:
    """Return a common unit without treating differently scaled values as equivalent."""
    if isinstance(data, Measurement):
        return data.unit
    if not hasattr(data, "__iter__") or isinstance(data, (str, bytes)):
        return None
    items = list(data)
    if not items or not all(isinstance(item, Measurement) for item in items):
        return None
    unit = items[0].unit
    for item in items[1:]:
        other = item.unit
        if isinstance(unit, Unit) and isinstance(other, Unit):
            matches = unit.is_compatible(other) and unit.scale == other.scale
        else:
            matches = unit is None and other is None or (
                isinstance(unit, str) and isinstance(other, str) and unit == other
            )
        if not matches:
            raise ValueError("measurement column must use the same units and scale")
    return unit


def _coefficient_units(x_unit: FitUnit, y_unit: FitUnit, degree: int) -> Tuple[FitUnit, ...]:
    """Derive units for coefficients of descending powers without rescaling values."""
    result: list = []
    for power in range(degree, -1, -1):
        if power == 0:
            result.append(y_unit)
        elif not isinstance(x_unit, Unit) or not isinstance(y_unit, Unit):
            result.append(None)
        else:
            result.append(y_unit / x_unit**power)
    return tuple(result)


def _format_parameter(name: str, parameter: Measurement) -> str:
    if parameter.uncertainty is None:
        return f"{name} = {parameter.to_string(decimals=6)}"
    return f"{name} = {parameter.to_string(uncertainty_digits=2)}"


def _data(x: Sequence[float], y: Sequence[float]) -> Tuple[np.ndarray, np.ndarray]:
    x_values = np.asarray(unpack_measurements(x)[0], dtype=float)
    y_values = np.asarray(unpack_measurements(y)[0], dtype=float)
    if x_values.ndim != 1 or y_values.ndim != 1 or x_values.size == 0:
        raise ValueError("x and y must be non-empty one-dimensional sequences")
    if x_values.shape != y_values.shape:
        raise ValueError("x and y must have the same length")
    if not np.all(np.isfinite(x_values)) or not np.all(np.isfinite(y_values)):
        raise ValueError("x and y must contain only finite values")
    return x_values, y_values


def _errors(errors: Errors, size: int, name: str, positive: bool = False) -> np.ndarray:
    values = np.asarray(errors, dtype=float)
    if values.ndim == 0:
        values = np.full(size, values.item())
    if values.ndim != 1 or values.size != size or not np.all(np.isfinite(values)):
        raise ValueError(f"{name} must be a finite scalar or a sequence matching the data")
    invalid = np.any(values <= 0) if positive else np.any(values < 0)
    if invalid:
        requirement = "positive" if positive else "non-negative"
        raise ValueError(f"{name} must be {requirement}")
    return values


def _errors_in_x_fit(
    model: Model,
    x_values: np.ndarray,
    y_values: np.ndarray,
    x_errors: np.ndarray,
    y_errors: Optional[np.ndarray],
    p0: Sequence[float],
    bounds: Tuple[Any, Any],
    maxfev: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Fit parameters and latent true x values using independent x and y errors."""
    parameter_count = len(p0)
    point_count = x_values.size
    initial = np.concatenate((np.asarray(p0, dtype=float), x_values))
    lower, upper = bounds
    parameter_lower = np.broadcast_to(np.asarray(lower, dtype=float), (parameter_count,))
    parameter_upper = np.broadcast_to(np.asarray(upper, dtype=float), (parameter_count,))
    full_lower = np.concatenate((parameter_lower, np.full(point_count, -np.inf)))
    full_upper = np.concatenate((parameter_upper, np.full(point_count, np.inf)))
    y_scale = np.ones(point_count) if y_errors is None else y_errors

    def residual_vector(parameters_and_x: np.ndarray) -> np.ndarray:
        parameters = parameters_and_x[:parameter_count]
        adjusted_x = parameters_and_x[parameter_count:]
        y_residuals = (
            y_values - np.asarray(model(adjusted_x, *parameters), dtype=float)
        ) / y_scale
        x_residuals = (x_values - adjusted_x) / x_errors
        return np.concatenate((y_residuals, x_residuals))

    fitted = least_squares(
        residual_vector,
        initial,
        bounds=(full_lower, full_upper),
        max_nfev=maxfev,
    )
    if not fitted.success:
        raise RuntimeError("the fit did not converge; try a better starting guess p0")
    covariance = np.linalg.pinv(fitted.jac.T @ fitted.jac)[:parameter_count, :parameter_count]
    parameters = fitted.x[:parameter_count]
    residuals = y_values - np.asarray(model(x_values, *parameters), dtype=float)
    chi_squared = float(2 * fitted.cost)
    if not np.all(np.isfinite(covariance)):
        raise ValueError("parameter uncertainties could not be estimated; check the model and p0")
    return parameters, covariance, residuals, chi_squared


def exponential_decay(t, amplitude, tau, offset):
    """offset + amplitude * exp(-t / tau): RC discharge."""
    return offset + amplitude * np.exp(-np.asarray(t, dtype=float) / tau)


def exponential_rise(t, amplitude, tau, offset):
    """offset + amplitude * (1 - exp(-t / tau)): RC charging."""
    return offset + amplitude * (1 - np.exp(-np.asarray(t, dtype=float) / tau))


def lorentzian(x, amplitude, center, width, offset):
    """Lorentzian peak; ``width`` is the full width at half maximum, so Q = center / width."""
    half = width / 2
    return offset + amplitude * half**2 / ((np.asarray(x, dtype=float) - center) ** 2 + half**2)


def gaussian(x, amplitude, mean, sigma, offset):
    """Gaussian peak with standard deviation ``sigma`` on a constant offset."""
    return offset + amplitude * np.exp(-((np.asarray(x, dtype=float) - mean) ** 2) / (2 * sigma**2))


def power_law(x, coefficient, exponent):
    """coefficient * x ** exponent."""
    return coefficient * np.asarray(x, dtype=float) ** exponent


def diode(voltage, i_s, n_vt):
    """Shockley diode: i_s * (exp(voltage / n_vt) - 1); n_vt is ideality factor times kT/q."""
    with np.errstate(over="ignore"):
        return i_s * np.expm1(np.asarray(voltage, dtype=float) / n_vt)


def _first_crossing(x: np.ndarray, condition: np.ndarray, default: float) -> float:
    hits = np.flatnonzero(condition)
    return float(x[hits[0]] - x[0]) if hits.size else default


def _sorted(x: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    order = np.argsort(x)
    return x[order], y[order]


def _guess_decay(x: np.ndarray, y: np.ndarray) -> Sequence[float]:
    x, y = _sorted(x, y)
    offset, amplitude = y[-1], y[0] - y[-1]
    span = float(x[-1] - x[0]) or 1.0
    tau = _first_crossing(x, np.abs(y - offset) <= abs(amplitude) / np.e, span / 3)
    return [amplitude, tau or span / 3, offset]


def _guess_rise(x: np.ndarray, y: np.ndarray) -> Sequence[float]:
    x, y = _sorted(x, y)
    offset, amplitude = y[0], y[-1] - y[0]
    span = float(x[-1] - x[0]) or 1.0
    tau = _first_crossing(x, np.abs(y - offset) >= 0.632 * abs(amplitude), span / 3)
    return [amplitude, tau or span / 3, offset]


def _peak_guess(x: np.ndarray, y: np.ndarray) -> Tuple[float, float, float, float]:
    upward = y.max() - np.median(y) >= np.median(y) - y.min()
    offset = float(y.min() if upward else y.max())
    index = int(np.argmax(y) if upward else np.argmin(y))
    amplitude = float(y[index] - offset)
    inside = x[np.abs(y - offset) >= abs(amplitude) / 2]
    span = float(x.max() - x.min()) or 1.0
    width = float(inside.max() - inside.min()) if inside.size > 1 else span / 10
    return offset, amplitude, float(x[index]), max(width, span / x.size)


def _guess_lorentzian(x: np.ndarray, y: np.ndarray) -> Sequence[float]:
    offset, amplitude, center, width = _peak_guess(x, y)
    return [amplitude, center, width, offset]


def _guess_gaussian(x: np.ndarray, y: np.ndarray) -> Sequence[float]:
    offset, amplitude, center, width = _peak_guess(x, y)
    return [amplitude, center, width / 2.355, offset]


def _guess_power_law(x: np.ndarray, y: np.ndarray) -> Sequence[float]:
    positive = (x > 0) & (y > 0)
    if positive.sum() < 2 or np.unique(x[positive]).size < 2:
        return [1.0, 1.0]
    exponent, log_coefficient = np.polyfit(np.log(x[positive]), np.log(y[positive]), 1)
    return [float(np.exp(log_coefficient)), float(exponent)]


def _guess_diode(x: np.ndarray, y: np.ndarray) -> Sequence[float]:
    positive = y > 0
    if positive.sum() >= 2 and np.unique(x[positive]).size >= 2:
        slope, intercept = np.polyfit(x[positive], np.log(y[positive]), 1)
        if slope > 0:
            return [float(np.exp(intercept)), float(1 / slope)]
    return [1e-12, 0.05]


_GUESSES: Dict[Model, Callable[[np.ndarray, np.ndarray], Sequence[float]]] = {
    exponential_decay: _guess_decay,
    exponential_rise: _guess_rise,
    lorentzian: _guess_lorentzian,
    gaussian: _guess_gaussian,
    power_law: _guess_power_law,
    diode: _guess_diode,
}

_NAMED_MODELS: Dict[str, Model] = {
    "exponential_decay": exponential_decay,
    "exponential_rise": exponential_rise,
    "lorentzian": lorentzian,
    "gaussian": gaussian,
    "power_law": power_law,
    "diode": diode,
}


@dataclass(frozen=True)
class PolynomialFit:
    """Fit results; coefficients are ordered from highest power to constant."""

    coefficients: Measurement
    residuals: np.ndarray
    r_squared: Optional[float]
    chi_squared: Optional[float]
    reduced_chi_squared: Optional[float]
    p_value: Optional[float] = None
    dof: Optional[int] = None
    covariance: Optional[np.ndarray] = None
    coefficient_units: Optional[Tuple[FitUnit, ...]] = None

    def __post_init__(self) -> None:
        if isinstance(self.coefficients, Measurement):
            values = self.coefficients.value
            uncertainty = self.coefficients.uncertainty
            unit = self.coefficients.unit
            prefix = self.coefficients.prefix
        else:
            values = self.coefficients
            uncertainty = None if self.covariance is None else np.sqrt(np.diag(self.covariance))
            unit = prefix = None
        object.__setattr__(
            self,
            "coefficients",
            _FittedValues(values, uncertainty, unit=unit, prefix=prefix),
        )

    @property
    def uncertainties(self) -> Optional[np.ndarray]:
        """Standard uncertainties for the coefficients."""
        if self.covariance is not None:
            return np.sqrt(np.diag(self.covariance))
        return self.coefficients.uncertainty

    @property
    def parameters(self) -> Dict[str, Measurement]:
        """Fitted coefficients as Measurements.

        Linear fits use ``m`` and ``c`` for the slope and intercept. Higher-degree
        fits retain the existing ``c0``, ``c1``, ... coefficient order.
        """
        names = ("m", "c") if len(self.coefficients) == 2 else tuple(
            f"c{index}" for index in range(len(self.coefficients))
        )
        uncertainties = self.uncertainties
        return {
            name: Measurement(
                coefficient,
                None if uncertainties is None else uncertainties[index],
                unit=None if self.coefficient_units is None else self.coefficient_units[index],
            )
            for index, (name, coefficient) in enumerate(zip(names, self.coefficients))
        }

    @property
    def slope(self) -> Measurement:
        """Slope of a linear fit as a Measurement."""
        if len(self.coefficients) != 2:
            raise ValueError("slope is only available for a linear fit")
        return self.parameters["m"]

    @property
    def intercept(self) -> Measurement:
        """Intercept of a linear fit as a Measurement."""
        if len(self.coefficients) != 2:
            raise ValueError("intercept is only available for a linear fit")
        return self.parameters["c"]

    def predict(self, x: Any) -> np.ndarray:
        """Evaluate the fitted polynomial at x."""
        return np.polyval(self.coefficients.value, np.asarray(x, dtype=float))

    def summary(self) -> str:
        """Return a concise multi-line summary of the polynomial fit."""
        lines = [_format_parameter(name, parameter) for name, parameter in self.parameters.items()]
        return "\n".join(lines + fit_statistics(self))

    def print_summary(self) -> None:
        """Print the polynomial fit summary."""
        print(self.summary())


@dataclass(frozen=True)
class ModelFit:
    """Result of :func:`fit_model`.

    ``chi_squared``, ``reduced_chi_squared`` and ``p_value`` are only available when
    uncertainties on y were supplied. Without them, parameter uncertainties are scaled
    to the scatter of the residuals.
    """

    model: Model
    names: Tuple[str, ...]
    values: Measurement
    uncertainties: np.ndarray
    covariance: np.ndarray
    residuals: np.ndarray
    dof: int
    r_squared: Optional[float]
    chi_squared: Optional[float] = None
    reduced_chi_squared: Optional[float] = None
    p_value: Optional[float] = None

    def __post_init__(self) -> None:
        if isinstance(self.values, Measurement):
            values = self.values.value
            uncertainty = self.values.uncertainty
            unit = self.values.unit
            prefix = self.values.prefix
        else:
            values = self.values
            uncertainty = self.uncertainties
            unit = prefix = None
        object.__setattr__(
            self,
            "values",
            _FittedValues(values, uncertainty, unit=unit, prefix=prefix),
        )

    @property
    def parameters(self) -> Dict[str, Measurement]:
        """Fitted parameters as Measurements keyed by name."""
        return {
            name: Measurement(value, uncertainty)
            for name, value, uncertainty in zip(self.names, self.values, self.uncertainties)
        }

    def parameter(self, name: str) -> Measurement:
        """Return one fitted parameter as a Measurement."""
        parameters = self.parameters
        if name not in parameters:
            raise ValueError(f"unknown parameter {name!r}; choose from {', '.join(self.names)}")
        return parameters[name]

    def predict(self, x: Any) -> np.ndarray:
        """Evaluate the fitted model at ``x``."""
        return np.asarray(
            self.model(np.asarray(x, dtype=float), *self.values.value),
            dtype=float,
        )

    def summary(self) -> str:
        """Multi-line text of the parameters and fit statistics."""
        lines = [_format_parameter(name, parameter)
                 for name, parameter in self.parameters.items()]
        return "\n".join(lines + fit_statistics(self))

    def print_summary(self) -> None:
        """Print the fitted parameter and statistics summary."""
        print(self.summary())


def fit_statistics(fit: Any) -> list:
    """Lines of text for chi-squared, reduced chi-squared, p-value and R² of a fit."""
    lines = []
    if getattr(fit, "chi_squared", None) is not None:
        lines.append(f"χ² = {fit.chi_squared:.3g}")
        if getattr(fit, "reduced_chi_squared", None) is not None:
            lines.append(f"χ²ᵣ = {fit.reduced_chi_squared:.3g} (dof = {fit.dof})")
        if getattr(fit, "p_value", None) is not None:
            lines.append(f"p = {fit.p_value:.3g}")
    if getattr(fit, "r_squared", None) is not None:
        lines.append(f"R² = {fit.r_squared:.4f}")
    return lines


def fit_model(
    model: Model,
    x: Sequence[float],
    y: Sequence[float],
    yerr: Optional[Errors] = None,
    p0: Optional[Sequence[float]] = None,
    *,
    xerr: Optional[Errors] = None,
    bounds: Tuple[Any, Any] = (-np.inf, np.inf),
    maxfev: int = 20000,
    print_summary: bool = False,
) -> ModelFit:
    """Fit ``model(x, *parameters)`` to y by (weighted) least squares.

    The parameter names come from the model's signature. Uncertainties carried by
    Measurement ``x`` and ``y`` values are inferred independently unless ``xerr`` or
    ``yerr`` is supplied. Supplied y uncertainties are absolute; supplied x and y
    uncertainties are incorporated with errors-in-variables fitting. ``p0`` is the
    initial guess; the built-in models estimate one automatically.
    """
    if yerr is None:
        _, yerr = unpack_measurements(y)
    if xerr is None:
        _, xerr = unpack_measurements(x)
    x_values, y_values = _data(x, y)
    if not callable(model):
        raise TypeError("model must be callable as model(x, *parameters)")
    parameters = list(inspect.signature(model).parameters.values())[1:]
    if not parameters or any(
        p.kind not in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) for p in parameters
    ):
        raise ValueError("model must take x followed by one or more named parameters")
    names = tuple(p.name for p in parameters)
    if x_values.size <= len(names):
        raise ValueError("a fit needs more points than model parameters")
    sigma = None if yerr is None else _errors(yerr, x_values.size, "yerr", True)
    x_errors = None if xerr is None else _errors(xerr, x_values.size, "xerr", True)
    if p0 is None and model in _GUESSES:
        p0 = _GUESSES[model](x_values, y_values)
    if p0 is not None and len(p0) != len(names):
        raise ValueError(f"p0 must have {len(names)} values: {', '.join(names)}")
    if x_errors is None:
        try:
            popt, pcov = curve_fit(
                model, x_values, y_values, p0=p0, sigma=sigma,
                absolute_sigma=sigma is not None, bounds=bounds, maxfev=maxfev,
            )
        except RuntimeError as exc:
            raise RuntimeError("the fit did not converge; try a better starting guess p0") from exc
    else:
        popt, pcov, residuals, orthogonal_chi_squared = _errors_in_x_fit(
            model,
            x_values,
            y_values,
            x_errors,
            sigma,
            np.ones(len(names)) if p0 is None else p0,
            bounds,
            maxfev,
        )
    if not np.all(np.isfinite(pcov)):
        raise ValueError("parameter uncertainties could not be estimated; check the model and p0")
    if x_errors is None:
        residuals = y_values - np.asarray(model(x_values, *popt), dtype=float)
    total = float(np.sum((y_values - y_values.mean()) ** 2))
    dof = x_values.size - len(names)
    chi_squared = reduced = p_value = None
    if sigma is not None:
        chi_squared = (
            orthogonal_chi_squared
            if x_errors is not None
            else float(np.sum((residuals / sigma) ** 2))
        )
        reduced = chi_squared / dof
        p_value = float(chi2.sf(chi_squared, dof))
    result = ModelFit(
        model=model, names=names, values=popt, uncertainties=np.sqrt(np.diag(pcov)),
        covariance=pcov, residuals=residuals, dof=dof,
        r_squared=None if total == 0 else float(1 - np.sum(residuals**2) / total),
        chi_squared=chi_squared, reduced_chi_squared=reduced, p_value=p_value,
    )
    if print_summary:
        result.print_summary()
    return result


def polynomial_fit(
    x: Sequence[float],
    y: Sequence[float],
    degree: int = 1,
    yerr: Optional[Errors] = None,
    *,
    xerr: Optional[Errors] = None,
    print_summary: bool = False,
) -> PolynomialFit:
    """Fit a polynomial, inferring or explicitly supplying x and y uncertainties."""
    _, inferred_yerr = unpack_measurements(y)
    _, inferred_xerr = unpack_measurements(x)
    if yerr is None:
        yerr = inferred_yerr
    if xerr is None:
        xerr = inferred_xerr
    x_unit, y_unit = _data_unit(x), _data_unit(y)
    x_values, y_values = _data(x, y)
    if isinstance(degree, bool) or not isinstance(degree, (int, np.integer)) or degree < 1:
        raise ValueError("degree must be a positive integer")
    if x_values.size <= degree or np.unique(x_values).size <= degree:
        raise ValueError("a fit needs at least degree + 1 points with distinct x values")
    uncertainties = None if yerr is None else _errors(yerr, x_values.size, "yerr", True)
    x_errors = None if xerr is None else _errors(xerr, x_values.size, "xerr", True)
    weights = None if uncertainties is None else 1.0 / uncertainties
    dof = x_values.size - degree - 1
    covariance = None
    orthogonal_chi_squared = None
    if x_errors is not None:
        initial = np.polyfit(x_values, y_values, degree, w=weights)
        coefficients, covariance, residuals, orthogonal_chi_squared = _errors_in_x_fit(
            lambda values, *parameters: np.polyval(parameters, values),
            x_values,
            y_values,
            x_errors,
            uncertainties,
            initial,
            (-np.inf, np.inf),
            20000,
        )
    elif uncertainties is not None:
        coefficients, covariance = np.polyfit(
            x_values, y_values, degree, w=weights, cov="unscaled"
        )
    elif dof > 0:
        coefficients, covariance = np.polyfit(x_values, y_values, degree, cov=True)
    else:
        coefficients = np.polyfit(x_values, y_values, degree)
    if x_errors is None:
        residuals = y_values - np.polyval(coefficients, x_values)
    total = float(np.sum((y_values - np.mean(y_values)) ** 2))
    chi_squared = reduced = p_value = None
    if uncertainties is not None:
        chi_squared = (
            orthogonal_chi_squared
            if orthogonal_chi_squared is not None
            else float(np.sum((residuals / uncertainties) ** 2))
        )
        if dof > 0:
            reduced = chi_squared / dof
            p_value = float(chi2.sf(chi_squared, dof))
    result = PolynomialFit(
        coefficients=coefficients,
        residuals=residuals,
        r_squared=None if total == 0 else float(1 - np.sum(residuals**2) / total),
        chi_squared=chi_squared,
        reduced_chi_squared=reduced,
        p_value=p_value,
        dof=dof,
        covariance=covariance,
        coefficient_units=_coefficient_units(x_unit, y_unit, degree),
    )
    if print_summary:
        result.print_summary()
    return result


def linear_fit(
    x: Sequence[float],
    y: Sequence[float],
    yerr: Optional[Errors] = None,
    *,
    xerr: Optional[Errors] = None,
    print_summary: bool = False,
) -> PolynomialFit:
    """Fit ``y = gradient * x + intercept``."""
    return polynomial_fit(x, y, 1, yerr, xerr=xerr, print_summary=print_summary)


def york_fit(
    x: Sequence[float],
    y: Sequence[float],
    yerr: Optional[Errors] = None,
    *,
    xerr: Optional[Errors] = None,
    max_iterations: int = 100,
    tolerance: float = 1e-12,
    print_summary: bool = False,
) -> PolynomialFit:
    """Fit a straight line while accounting for independent errors in x and y.

    This implements the iterative York weighted-regression algorithm for a
    linear model. The supplied uncertainties are absolute standard deviations.
    Measurement uncertainties are inferred when ``xerr`` or ``yerr`` is omitted.
    """
    _, inferred_yerr = unpack_measurements(y)
    _, inferred_xerr = unpack_measurements(x)
    if yerr is None:
        yerr = inferred_yerr
    if xerr is None:
        xerr = inferred_xerr
    missing = [name for name, error in (("xerr", xerr), ("yerr", yerr)) if error is None]
    if missing:
        supplied = " and ".join(missing)
        raise ValueError(
            f"York fitting requires xerr and yerr; missing {supplied}. "
            "Supply the uncertainty explicitly or attach it to the Measurement, "
            "or use a linear or polynomial fit."
        )
    x_unit, y_unit = _data_unit(x), _data_unit(y)
    x_values, y_values = _data(x, y)
    if x_values.size < 3 or np.unique(x_values).size < 2:
        raise ValueError("a York fit needs at least three points and distinct x values")
    if (
        isinstance(max_iterations, bool)
        or not isinstance(max_iterations, (int, np.integer))
        or max_iterations < 1
    ):
        raise ValueError("max_iterations must be a positive integer")
    if not np.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("tolerance must be positive and finite")

    sigma_x = _errors(xerr, x_values.size, "xerr", True)
    sigma_y = _errors(yerr, x_values.size, "yerr", True)
    slope = float(np.polyfit(x_values, y_values, 1)[0])

    for _ in range(max_iterations):
        weights = 1.0 / (sigma_y**2 + slope**2 * sigma_x**2)
        weight_sum = np.sum(weights)
        x_bar = np.sum(weights * x_values) / weight_sum
        y_bar = np.sum(weights * y_values) / weight_sum
        u = x_values - x_bar
        v = y_values - y_bar
        beta = weights * (u * sigma_y**2 + slope * v * sigma_x**2)
        denominator = np.sum(weights * beta * u)
        if denominator <= 0 or not np.isfinite(denominator):
            raise ValueError("York fit could not estimate a finite slope")
        updated_slope = np.sum(weights * beta * v) / denominator
        if not np.isfinite(updated_slope):
            raise ValueError("York fit could not estimate a finite slope")
        if abs(updated_slope - slope) <= tolerance * max(1.0, abs(updated_slope)):
            slope = float(updated_slope)
            break
        slope = float(updated_slope)
    else:
        raise RuntimeError("York fit did not converge; increase max_iterations or check the errors")

    weights = 1.0 / (sigma_y**2 + slope**2 * sigma_x**2)
    weight_sum = np.sum(weights)
    x_bar = np.sum(weights * x_values) / weight_sum
    y_bar = np.sum(weights * y_values) / weight_sum
    intercept = float(y_bar - slope * x_bar)
    residuals = y_values - (slope * x_values + intercept)
    centered_weighted_sum = np.sum(weights * (x_values - x_bar) ** 2)
    if centered_weighted_sum <= 0 or not np.isfinite(centered_weighted_sum):
        raise ValueError("York fit could not estimate parameter uncertainties")
    slope_variance = 1.0 / centered_weighted_sum
    covariance = np.array(
        [
            [slope_variance, -x_bar * slope_variance],
            [-x_bar * slope_variance, 1.0 / weight_sum + x_bar**2 * slope_variance],
        ]
    )
    chi_squared = float(np.sum(weights * residuals**2))
    dof = x_values.size - 2
    total = float(np.sum((y_values - y_values.mean()) ** 2))
    result = PolynomialFit(
        coefficients=np.array([slope, intercept]),
        residuals=residuals,
        r_squared=None if total == 0 else float(1 - np.sum(residuals**2) / total),
        chi_squared=chi_squared,
        reduced_chi_squared=chi_squared / dof,
        p_value=float(chi2.sf(chi_squared, dof)),
        dof=dof,
        covariance=covariance,
        coefficient_units=_coefficient_units(x_unit, y_unit, 1),
    )
    if print_summary:
        result.print_summary()
    return result


def fit_data(
    x: Sequence[float],
    y: Sequence[float],
    model: ModelSpec = None,
    degree: int = 1,
    yerr: Optional[Errors] = None,
    p0: Optional[Sequence[float]] = None,
    *,
    xerr: Optional[Errors] = None,
    bounds: Tuple[Any, Any] = (-np.inf, np.inf),
    maxfev: int = 20000,
    print_summary: bool = False,
) -> Union[PolynomialFit, ModelFit]:
    """Fit data with a polynomial or a callable/built-in named model.
    Default linear fits use York regression when both x and y uncertainties
    are available; otherwise they use polynomial fitting.

    ``None``, ``"linear"``, and ``"polynomial"`` select polynomial fitting;
    ``"linear"`` fixes the degree at one, and ``"york"`` performs linear
    errors-in-variables regression. Other accepted names are ``exponential_decay``,
    ``exponential_rise``, ``lorentzian``, ``gaussian``, ``power_law``, and
    ``diode``. A callable is passed to :func:`fit_model`.
    """
    if isinstance(model, str):
        if model == "polynomial":
            if p0 is not None:
                raise ValueError("p0 is only supported for named or callable models")
            return polynomial_fit(
                x, y, degree, yerr, xerr=xerr, print_summary=print_summary
            )
        if model == "linear":
            if degree != 1:
                raise ValueError("linear fits require degree=1")
            if p0 is not None:
                raise ValueError("p0 is not supported for linear fits")
            return linear_fit(
                x, y, yerr, xerr=xerr, print_summary=print_summary
            )
        if model == "york":
            if degree != 1:
                raise ValueError("York fits require degree=1")
            if p0 is not None:
                raise ValueError("p0 is not supported for York fits")
            return york_fit(
                x, y, yerr, xerr=xerr, print_summary=print_summary
            )
        if degree != 1:
            raise ValueError("degree only applies to linear and polynomial fits")
        try:
            selected_model = _NAMED_MODELS[model]
        except KeyError as exc:
            names = ", ".join(("linear", "polynomial", "york", *_NAMED_MODELS))
            raise ValueError(f"unknown model {model!r}; choose from {names}") from exc
    elif model is None:
        if p0 is not None:
            raise ValueError("p0 is only supported for named or callable models")
        _, inferred_yerr = unpack_measurements(y)
        _, inferred_xerr = unpack_measurements(x)
        effective_yerr = inferred_yerr if yerr is None else yerr
        effective_xerr = inferred_xerr if xerr is None else xerr
        if degree == 1 and effective_xerr is not None and effective_yerr is not None:
            return york_fit(
                x, y, effective_yerr, xerr=effective_xerr,
                print_summary=print_summary,
            )
        return polynomial_fit(
            x, y, degree, effective_yerr, xerr=effective_xerr,
            print_summary=print_summary,
        )
    elif callable(model):
        if degree != 1:
            raise ValueError("degree only applies to linear and polynomial fits")
        selected_model = model
    else:
        raise TypeError("model must be a callable or the name of a supported fit")
    return fit_model(
        selected_model,
        x,
        y,
        yerr,
        p0,
        xerr=xerr,
        bounds=bounds,
        maxfev=maxfev,
        print_summary=print_summary,
    )
