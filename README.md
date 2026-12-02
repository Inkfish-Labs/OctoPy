# OctoPy

[API reference and examples](https://inkfish-labs.github.io)

OctoPy helps with common physics-lab tasks: plotting measurements and
error bars, fitting polynomials, inspecting residuals, propagating independent
uncertainties, and finding mathematical symbols. It builds on NumPy,
Matplotlib, Seaborn, and SciPy.

## Installation

Install a published version from PyPI:

```powershell
python -m pip install inkfish-octopy
```

The examples below describe the current source checkout; a published version
may not yet contain all these features. To install the checkout instead, run
this command from the project directory:

```powershell
python -m pip install .
```

For development, install it in editable mode:

```powershell
python -m pip install -e .
```

## Plotting

```python
import matplotlib.pyplot as plt
from octopy import errorbar_plot, finish_plot, polynomial_fit, scatter_with_residuals

time = [0, 1, 2, 3]                   # seconds
position = [0.1, 2.0, 4.2, 5.9]     # metres
uncertainty = [0.2, 0.2, 0.3, 0.2]   # standard deviations, metres

fig, ax = plt.subplots()
errorbar_plot(time, position, yerr=uncertainty, ax=ax, label="measurements",
              xlabel="Time (s)", ylabel="Position (m)")
ax.legend()
finish_plot(fig, "position.png", "plots", dpi=300, show=True)

fit = polynomial_fit(time, position, yerr=uncertainty)
print("Gradient and intercept:", fit.coefficients)
print("Reduced chi-squared:", fit.reduced_chi_squared)
fig = scatter_with_residuals(time, position, yerr=uncertainty,
                             xlabel="Time (s)", ylabel="Position (m)")
finish_plot(fig, "fit-and-residuals.pdf", "plots")
plt.close(fig)
```

`line_plot`, `errorbar_plot`, and `scatter_with_fit` accept an optional `ax`;
`scatter_with_residuals` accepts `axes=(main_ax, residual_ax)`. They create
axes if none are supplied and return the `Figure`. Call `finish_plot` when
ready to arrange, save, and optionally show the entire figure. No figure is
shown by default. The older `filename`, `save_directory`, and `show` arguments
on the plotting functions still work for one-step use.

Importing `octopy` applies the global `"notebook"` Seaborn theme through
`apply_theme()`. This changes global Matplotlib settings, including the font,
axes colour cycle, and the default image colormap. Call
`apply_theme(preset="paper")` or `apply_theme(preset="presentation")` after
importing if you prefer another preset. You can also supply `cmap`, `palette`,
and a mapping of Matplotlib `rc` overrides. Use Matplotlib axes methods for
scales, limits, and other customization. Add units to axis labels as shown
above.

### Plot types and styling

| Function | What it draws |
| --- | --- |
| `line_plot(x, y)` | Data connected by a line. |
| `errorbar_plot(x, y, xerr=..., yerr=...)` | Points with optional x and y error bars. |
| `histogram_plot(values, bins="auto")` | Count or probability-density distributions of repeated measurements. |
| `heatmap_plot(z, x=..., y=...)` | Two-dimensional detector, temperature, or field data as a colour map. |
| `contour_plot(z, levels=...)` | Filled or line contours of a scalar field on a rectangular grid. |
| `polar_plot(angle, radius, degrees=True)` | Angular responses, diffraction patterns, and radiation patterns. |
| `scatter_with_fit(x, y, degree=1, yerr=..., model=...)` | Points and a polynomial or custom-model fit, in matching colours, with errors by default. |
| `scatter_with_bands(x, y, fit_range=...)` | Linear fit with confidence and prediction bands, optionally extended beyond the data. |
| `scatter_with_residuals(x, y, degree=1, yerr=...)` | A fit and a second axes showing residuals. |
| `bode_plot(f, gain, phase)` | Gain in dB on a log frequency axis, with phase on a twin axis. |

These functions accept equal-length, finite, one-dimensional data, including
NumPy arrays and numeric pandas Series. `errorbar_plot` accepts scalar,
per-point, or asymmetric errors: for asymmetric errors, pass a 2-by-N array
of lower and upper error magnitudes. Fit `xerr` and `yerr` values must instead
be positive scalars or per-point standard uncertainties.

For example, overlay two data series and adjust the axes before finishing:

```python
import matplotlib.pyplot as plt
from octopy import errorbar_plot, finish_plot, line_plot, style_axis

fig, ax = plt.subplots(figsize=(8, 5))
line_plot([1, 2, 3], [2, 4, 6], ax=ax, label="model", linestyle="--")
errorbar_plot([1, 2, 3], [2.1, 3.9, 6.2], yerr=0.2, ax=ax,
              label="measurements", marker="o", capsize=4)
style_axis(ax, title="Position over time", xlabel="Time (s)", ylabel="Position (m)")
ax.legend()
finish_plot(fig, "comparison.png", "plots", dpi=300)
plt.close(fig)
```

`style_axis` leaves labels unchanged when they are omitted. `finish_plot`
applies a tight layout, creates missing save directories, and returns the
figure. It does not show or close the figure by default; use `show=True` to
show it and `plt.close(fig)` when you are finished with it.

### Fit results

`fit_data` is the common fitting entry point. When no model is given, it uses
York regression for a linear fit when both x and y uncertainties are available,
and polynomial fitting otherwise. Uncertainties are inferred from `Measurement`
inputs unless explicitly supplied. It selects `linear_fit` semantics with
`model="linear"`, York linear regression with `model="york"`, or one of the built-in named models:
`exponential_decay`, `exponential_rise`, `lorentzian`, `gaussian`, `power_law`,
and `diode`. A custom callable can be supplied instead.
The plotting helpers use this same mechanism, so `model` and `degree` have the
same meaning in `fit_data`, `scatter_with_fit`, and `scatter_with_residuals`.

`polynomial_fit` returns coefficients in descending power order, their covariance
and standard uncertainties, residuals (`observed - predicted`), unweighted R²,
and, when `yerr` is supplied, chi-squared and reduced chi-squared. For a linear
fit, `result.slope` and `result.intercept` are `Measurement` objects whose
uncertainties can be propagated into subsequent calculations. With supplied y
uncertainties, the coefficient covariance is absolute; without them, it is
estimated from the residual scatter when degrees of freedom are available.
The aggregate `result.coefficients` value is also a `Measurement`, with the
coefficient values and uncertainties available as `.value` and `.uncertainty`;
it remains compatible with normal NumPy conversion and indexing. Custom-model
fits provide the same aggregate access through `result.values`.
When both inputs have recognised `Measurement` units, a coefficient of
`x**n` has units of y divided by x to the power n, including any unit scale.
The intercept retains the y unit even when the x unit is absent. If either
unit is unknown, the other coefficient units are left unspecified; arbitrary
model parameters cannot be assigned units from the inputs alone. A column of
scalar measurements must use consistent units and scales.

```python
import numpy as np
from octopy import Measurement, polynomial_fit

length = Measurement([0.25, 0.40, 0.55, 0.70, 0.85, 1.00], unit="m")
period = Measurement([1.01, 1.27, 1.48, 1.68, 1.85, 2.01], 0.02, unit="s")
fit = polynomial_fit(length, period**2)
fit.print_summary()  # m = (4.015 ± 0.094) m⁻¹ s²
gravity = 4 * np.pi**2 / fit.slope
print(gravity.to_string(uncertainty_digits=2))  # (9.83 ± 0.23) m s⁻²
```

`york_fit` and `model="york"` use the iterative York algorithm for straight
lines with uncertainties in both coordinates. Both `xerr` and `yerr` are
required, either explicitly or through `Measurement` uncertainties.

```python
from octopy import york_fit

fit = york_fit(
    [0, 1, 2, 3],
    [1.1, 2.9, 5.2, 6.8],
    xerr=[0.1, 0.2, 0.1, 0.15],
    yerr=[0.2, 0.1, 0.3, 0.2],
)
print(fit.slope, fit.intercept)
```

Fits use independent, positive one-standard-deviation uncertainties, not
variances. Without `xerr`, fits minimize squared residuals divided by
`yerr**2`. With symmetric `xerr`, they also minimize squared displacements in x
divided by `xerr**2` using errors-in-variables fitting. Reduced chi-squared
requires more measurements than fitted parameters; it and R² are `None` when
undefined. Fits do not account for correlated or systematic errors. Residual
error bars display the supplied measurement uncertainties, not fitted-residual
uncertainties. A good R² alone does not establish that a model is appropriate.

```python
from octopy import fit_data, polynomial_fit

result = polynomial_fit([0, 1, 2, 3], [0.1, 2.0, 4.2, 5.9],
                        degree=1, yerr=[0.2, 0.2, 0.3, 0.2])
print("Slope:", result.slope, "intercept:", result.intercept)
print(result.summary())
print("Residuals:", result.residuals)
print("R²:", result.r_squared)
print("Chi-squared:", result.chi_squared)
print("Reduced chi-squared:", result.reduced_chi_squared)

decay = fit_data([0, 1, 2, 3], [5.0, 3.0, 2.0, 1.5],
                 model="exponential_decay")
```

For degree `d`, the fit needs at least `d + 1` distinct x values. The default
degree is 1, so the first coefficient is the gradient and the second is the
intercept. Without `yerr` the fit is unweighted and both chi-squared fields
are `None`.

## Measurements and uncertainty

`Measurement` stores a value (or array of values) and its optional **absolute
standard uncertainty**. Start with the direct constructor whenever you already
know the value and uncertainty:

```python
from octopy import Measurement

length = Measurement(2.0, uncertainty=0.1, unit="m")
```

There are now two intuitive factory methods for different situations:

| Situation | Method |
| --- | --- |
| One value with known uncertainty components | `Measurement.from_estimate(...)` |
| Repeated readings that should be summarized by a mean | `Measurement.from_samples(...)` |

```python
length = Measurement.from_estimate(
    2.0, uncertainty=0.1, relative=0.02, unit="m"
)
time = Measurement.from_samples(
    [1.2, 1.3, 1.4],
    uncertainty="standard_error",
    unit="s",
)
speed = length / time
print(speed.value, speed.uncertainty, speed.relative_uncertainty())
```

Angles can be recorded in the unit used in the lab. Trigonometric functions
convert recognised angle units to radians internally and propagate uncertainty
in that unit:

```python
from octopy import Measurement, arcsin, sin

angle = Measurement(30, uncertainty=0.5, unit="degree")
ratio = sin(angle)
print(ratio.value, ratio.uncertainty)  # dimensionless

recovered = arcsin(ratio, degrees=True)
print(recovered)  # 30 degrees, with propagated uncertainty
```

Plain numeric inputs remain compatible with Python and NumPy and are treated
as radians. Pass `degrees=True` to direct trigonometric functions such as
`sin(30, degrees=True)`. Inverse functions return radians by default; use
`degrees=True` for degrees. Recognised `Measurement` units can also be
converted explicitly, for example `angle.to("radian")`.

The difference in plain language:

- `from_estimate(value, uncertainty)` means **“I already measured or
  calculated this value, and I know its uncertainty.”** It does not summarize
  or average anything.
- `from_samples(readings)` means **“I have several readings of the same
  quantity. Calculate their mean and estimate its uncertainty.”** By default,
  it uses the standard error of the mean. Pass
  `uncertainty="standard_deviation"` when the spread of individual readings is
  the quantity you want to report.

`from_pm` is the older name for `from_estimate`; “pm” means plus/minus.
`from_stdev` is retained for compatibility. New code should use
`from_samples`, because `uncertainty="standard_error"` states the intended
meaning directly.

Recognised unit strings are parsed into physical `Unit` objects. SI prefixes,
spelling variants and simple products, quotients and powers are supported:

```python
hundred_cm = Measurement(100, 1, unit="cm")
two_m = Measurement(2, 0.05, unit="metre")
total = hundred_cm + two_m  # 300 cm, with uncertainty converted to cm
area = hundred_cm**2       # unit scale is retained as 0.0001 m²

Measurement(2, unit="centimeter")
Measurement(3, unit="m/s")
Measurement(4, unit="MPa")
```

Stored values remain in the declared display unit. Arithmetic converts compatible
operands and carries the unit scale through multiplication, division and powers.
Unknown descriptive labels such as `"dB/decade"` remain display-only metadata.
Unit output follows SI spacing and selects a recognised derived unit when the
dimensions match:

```python
force = Measurement(12, unit="m kg s⁻²")
str(force)  # 12.000 N
str(Measurement(3, unit="m kg s⁻¹"))  # 3.000 m kg s⁻¹
```

All unit and prefix formatting lives in `octopy.dimensions`
(`Unit.to_string(prefix=None, symbols=None)`), so `str(unit)` and
`Measurement` output always agree. `Unit.set_display_style("symbol")` switches
`str(unit)` from names (`newton`) to symbols (`N`).

`relative` is a fraction (`0.02` means 2%). Absolute, relative and
granularity contributions are combined in quadrature. Supply `granularity`
as an **absolute standard uncertainty**, not automatically as a raw instrument
resolution: convert the resolution to a standard uncertainty using an
appropriate distribution first. `from_samples` uses the sample standard
deviation (`ddof=1`) for individual-reading spread and divides it by `sqrt(n)`
for the default standard error. Granularity is combined afterward and is not
reduced by the number of readings.

Use arrays for a series of measurements, or leave uncertainty unspecified:

```python
from octopy import Measurement

positions = Measurement([1.0, 2.0, 3.0], [0.1, 0.1, 0.2])
unmeasured = Measurement([1.0, 2.0, 3.0])
print(positions.value, positions.uncertainty)
print(unmeasured.uncertainty)  # None
```

`str(measurement)` rounds to three decimal places and uses automatic formatting:
magnitudes from `10⁻³` up to (but not including) `10³` use decimal notation;
values outside that range use scientific notation. Choose another format or
precision with `measurement.to_string()`:

```python
measurement = Measurement(2_000_000, 100_000)
measurement.to_string(format="raw")                 # 2000000.000 ± 100000.000
measurement.to_string(format="scientific", decimals=None)  # 2 × 10⁶ ± 1 × 10⁵
measurement.to_string(unit="Pa", prefix="mega")    # (2.000 ± 0.100) MPa
```

SI prefixes rescale only the displayed value and uncertainty; stored values
and arithmetic are unchanged. Supply the unprefixed unit separately from its
prefix (for example, `unit="Pa", prefix="mega"`).
Store or clear a display unit for future printing with `set_unit()`:

```python
measurement.set_unit("Pa", "mega")
measurement.set_unit(None)  # clear the display unit
```

For a recognised unit, explicit and automatic prefixes are applied to its
scale-aware SI value. For example, `Measurement(1234, unit="Ω",
prefix="auto")` prints with `kΩ`.

Choose a different number of decimal places with `decimals=`, or pass
`decimals=None` to retain the shortest round-trippable representation.

Both `value` and `uncertainty` are NumPy arrays, including zero-dimensional
arrays for scalar values. `from_samples` requires at least two observations;
pass `axis=0` or `axis=1` to summarize repeated readings in a 2D array along
the chosen axis.

Arithmetic (`+`, `-`, `*`, `/`, and powers) uses first-order propagation in
quadrature and assumes independent input uncertainties. Correlated quantities,
including repeated use of the same measurement, require a covariance-aware
analysis instead. Missing uncertainties stay `None` when none are supplied;
when combining an uncertain value with one without an uncertainty, only the
supplied contribution is included. This does not establish that the other
measurement is exact. Relative uncertainty is undefined for zero values.

For repeated calculated values, `measurement.mean()` returns a measurement
whose uncertainty combines the sample standard error and the independently
propagated individual uncertainties in quadrature. This assumes independent
contributions; observed scatter may already include measurement noise, so
combining both can double-count it. See the [mean reference](docs/measurement.md)
and [speed-of-sound example](examples/speed_of_sound.py).

### CSV and pandas

Read a CSV with pandas and pass its numeric columns directly to the plotters,
or associate a value column with absolute and/or fractional error columns:

For example, `experiment.csv` might contain:

```csv
time,distance,distance_error
0,0.1,0.2
1,2.0,0.2
2,4.2,0.3
3,5.9,0.2
```

```python
import pandas as pd
from octopy import Measurement, scatter_with_residuals, finish_plot

data = pd.read_csv("experiment.csv")
distance = Measurement.from_dataframe(
    data, "distance", uncertainty="distance_error", unit="m"
)
fig = scatter_with_residuals(data["time"], distance,
                             xlabel="Time (s)", ylabel="Distance (m)")
finish_plot(fig, "experiment.pdf")
```

Column arguments accept either exact header names or integer positions.
Positions are zero-based, support negative indexing, and avoid the need to know
the header text. Use `relative="name"` for a column of fractional
uncertainties, and optionally pass both `uncertainty` and `relative` to combine
them.

When no intermediate DataFrame is needed, load the CSV directly. Any additional
keyword arguments are forwarded to `pandas.read_csv`:

```python
distance = Measurement.from_csv(
    "experiment.csv", 1, uncertainty=-1, unit="m"
)
semicolon_data = Measurement.from_csv(
    "semicolon.csv", "distance", uncertainty="error", unit="m", sep=";"
)
```

The CSV helpers use pandas, which is included with OctoPy.

## Styling and fit output

Importing `octopy` applies the global `"notebook"` preset. Use
`apply_theme(preset=...)` to select `"paper"` or `"presentation"` instead, or
configure the colours and any Matplotlib setting in one call:

```python
from octopy import apply_theme

apply_theme(
    preset="paper",
    cmap="viridis",
    palette="crest",
    rc={"figure.dpi": 150, "axes.linewidth": 1.2},
)
```

`get_cmap()` follows Matplotlib's current global colormap, so changes made with
`apply_theme()` or `matplotlib.pyplot.set_cmap()` are respected. To style one
axes in a single call:

```python
from octopy import quick_style, show_plot

quick_style(ax, preset="paper", title="Position", xlabel="Time (s)",
            ylabel="Distance (m)")
show_plot(fig)
```

Fitting functions accept `print_summary=True`. The same option is available on
`scatter_with_fit`, `scatter_with_bands`, and `scatter_with_residuals`; it is
forwarded to the fitting call and prints parameters and fit statistics.

`errorbar_plot` automatically uses uncertainties on `Measurement` x and y
values. `scatter_with_fit` and `scatter_with_residuals` draw x and y
uncertainties and use them in the fit by default (pass `use_errors=False` to
turn this off); fitting functions infer x and y uncertainties from `Measurement`
inputs. Explicit `xerr` or `yerr` independently overrides its inferred value.
Asymmetric x error bars are drawn but do not enter the fit. Ordinary numeric
pandas Series work without a `Measurement`. A Series
of scalar `Measurement` objects is also supported; its uncertainties must
either all be supplied or all be absent. `line_plot` uses the values only.

```python
import pandas as pd
from octopy import Measurement, errorbar_plot

readings = pd.Series([Measurement.from_pm(1.0, 0.1),
                      Measurement.from_pm(2.0, 0.2)])
fig = errorbar_plot(pd.Series([0, 1]), readings, xlabel="Time (s)", ylabel="Length (m)")
```

## Fitting and electronics

`fit_model` fits any model (built-ins: `exponential_decay`, `exponential_rise`,
`lorentzian`, `gaussian`, `power_law`, `diode`) with parameter uncertainties,
χ², reduced χ² and a p-value. Electronics helpers cover cutoff frequency,
roll-off slope, resonance and Q, time constants, rise time, and phase from a
time delay, sine fit or Lissajous figure. See [fitting](docs/fitting.md) and
[electronics](docs/electronics.md).

```python
from octopy import exponential_decay, fit_model, cutoff_frequency

fit = fit_model(exponential_decay, t, v, yerr=0.05)
print(fit.parameter("tau"))
```

## Additional analysis helpers

These functions are available from `octopy.methods`:

```python
import numpy as np
from octopy.methods import chi_squared, reduced_chi_squared, p_value_chi_squared, k_means

observed = [1.1, 1.9, 3.2]
expected = [1.0, 2.0, 3.0]
errors = [0.2, 0.2, 0.2]
dof = 2  # Set this for your model and fitted parameters.
print(chi_squared(observed, expected, errors))
print(reduced_chi_squared(observed, expected, errors, dof))
print(p_value_chi_squared(observed, expected, errors, dof))

points = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]])
centroids, labels = k_means(points, k=1)
```

For chi-squared, provide matching numeric arrays and positive standard
uncertainties, and use a positive number of degrees of freedom. The p-value
uses the chi-squared distribution. For `k_means`, provide a two-dimensional
NumPy array with one sample per row and `1 <= k <=` the number of samples.
Centroids are initialized randomly; results can vary and empty clusters can
produce invalid centroids. Inspect the result before drawing conclusions.

## Symbol utilities

```python
from octopy import print_symbols, search, symbols

print(symbols["pm"])
print(search("fraction"))
print_symbols(search("fraction_one"))
```

`symbols` and the mapping returned by `search(name_part)` are read-only.
Search matches names case-insensitively. `print_symbols()` prints all symbols;
pass a mapping to print a selection with its decimal and hexadecimal code points.

## Development

Ruff is an optional code linter; it is not required to use or publish the
library. Twine is a separate tool for checking and uploading distributions.

```powershell
python -m pip install -e ".[dev]"
ruff check .
python -m unittest discover -s tests
```

The version lives in `src/octopy/__init__.py`; see
[CHANGELOG.md](CHANGELOG.md) for release notes.

## Publishing

To publish manually with Twine, update the version in
`src/octopy/__init__.py`, then build and check the distributions:

```powershell
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
python -m twine upload dist/*
```

Ensure `dist/` contains only the distributions for the version being
released. When prompted, use `__token__` as the username and your PyPI API
token as the password; don't commit or share the token. PyPI does not allow
uploading the same distribution version again.

Alternatively, the GitHub Actions workflow publishes when a GitHub Release is
published. To use it, configure a PyPI trusted publisher for this repository:

- Owner and repository: the values for this GitHub project
- Workflow: `.github/workflows/publish.yml`
- Environment: `pypi`

Then push the version change and publish a GitHub Release with a matching
version tag. The workflow runs the tests, builds the distributions, and
publishes them without requiring a PyPI API token in GitHub secrets. Choose
either the manual upload or the workflow for a given release, not both.
