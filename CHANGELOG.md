# Changelog

## 1.18.6

### Added
- Fixed default `fit_data()` dispatch passing polynomial arguments to
  `york_fit()` and failing when no explicit uncertainties were supplied.

## 1.18.5

### Added
- Added York regression for linear errors-in-variables fitting.
- Added `Measurement.print_each()` to print scalar or array measurements one
  value with uncertainty per line, using `to_string()` formatting options.

### Changed
- `fit_data()` now uses York regression for default linear fits when both x and
  y uncertainties are available, including uncertainties inferred from
  `Measurement` inputs. Otherwise it retains polynomial fitting.

## 1.18.4

### Changed
- Updated `fitting` to infer errors properly from supplied `Measurement` objects.

## 1.18.3

### Changed
- Updated `plot_data` to return coefficient using a Measurement object.

## 1.18.2

### Changed
- Fit plots no longer put slope and intercept values in the legend. Set
  `show_stats=True` to display fitted parameters and statistics.

## 0.18.1

### Added
- Added polynomial coefficient covariance and uncertainty propagation. Linear
  fit summaries now report `m` and `c`, with slope and intercept available as
  `Measurement` objects.
- Polynomial parameters inherit units from measurement inputs, including in
  plot annotations and summaries.
- `Unit.to_string()` and the `prefix_info`, `valid_prefix`, `auto_prefix` and
  `format_unit` helpers in `octopy.dimensions` now own all unit and SI prefix
  formatting.

### Changed
- Measurement formatting uses SI-style unit spacing, parentheses around
  quantities with uncertainties, and the multiplication sign in scientific notation.
- Unit symbols are printed space-separated with superscript exponents
  (`m kg s⁻²`, not `mkgs⁻²`).
- Units whose dimensions match a named SI derived unit are displayed as that
  unit, with a prefix where the scale allows (e.g. `m kg s⁻²` prints as `N`,
  and a scale of 1000 as `kN`). Arithmetic and conversion are unchanged.
- `Measurement` formatting reuses the unit formatting in `octopy.dimensions`
  instead of maintaining its own prefix tables and unit labels.

### Fixed
- Minor bug fixes and improvements in `Measurement` formatting.
- Corrected the dimensions of `lux`, `gray`, `sievert` and `katal`.

## 0.18.0

### Added
- Added degree and radian angle units, including recognised aliases and
  conversion between the two.
- Added `Measurement.to(...)` for converting recognised compatible units while
  propagating uncertainty.
- Exported `sin`, `cos`, `tan`, `arcsin`, `arccos`, `arctan`, `sinh`, `cosh`,
  and `tanh` from the package's top-level API.
- Added `cmap`, `palette`, and `rc` options to `apply_theme()` and `quick_style()`
  for configuring global Matplotlib colours and settings.
- Added a shared fitting mechanism for linear, polynomial, built-in named, and
  custom callable models, used by the scatter plotting helpers.

### Changed
- Trigonometric and hyperbolic functions now understand recognised angle
  units, retain their default radian behaviour for plain values, and accept
  `degrees=True` where appropriate. Inverse trigonometric functions can return
  degrees, and their results now carry radian or degree units.
- Importing `octopy` now applies the global notebook theme automatically.
- `get_cmap()` now follows Matplotlib's current global image colormap when no
  explicit colormap is supplied.

### Fixed
- Dimensionless angle units are now displayed with their actual symbols rather
  than being omitted from formatted measurements.

## 0.17.0

### Added
- Added `Measurement.from_estimate()` for values with known uncertainty
  components and `Measurement.from_samples()` for summarizing repeated readings.
- The new sample API uses an explicit `standard_error` or `standard_deviation`
  uncertainty mode.
- Added predict and summary methods to PolynomialFit class for better usability.
- Implemented `print_summary` method to output polynomial fit summaries directly.
- Updated `polynomial_fit` function to optionally print summaries after fitting.
- Introduced new plotting functions: `histogram_plot`, `heatmap_plot`, `contour_plot`, and `polar_plot` for enhanced visualisation capabilities.
- Added validation and error handling in new plotting functions to ensure correct input formats.
- Created a theme system in `styling.py` for consistent plot aesthetics, including presets for notebook, paper, and presentation styles.
- Implemented `quick_style` function for streamlined axis styling and theme application.
- Enhanced unit tests for Measurement and plotting functions to cover new features and ensure robustness.
- Updated existing tests to reflect changes in the Measurement class and plotting functionalities.

## 0.16.0

### Changed
- name to OctoPy

### Added
- Added `Noto Sans` font, regular and bold.

## 0.13.0

### Added
- Added the Sun symbol and lowercase and uppercase Greek letters.

### Changed
- `apply_theme()` now defaults to Noto Sans; pass `font_family` to choose another font.

## 0.12.0

### Added
- `labplotlib.dimensions` adds `Unit` for SI base-dimension vectors, with
  multiplication, division, powers, compatibility checks, and name or symbol
  display. Base and common derived units are provided.
- `Measurement` accepts `Unit` objects and propagates dimensions through
  arithmetic. Addition and subtraction reject incompatible specified units;
  string units remain display-only, and unit scale conversion is not performed.
- Physical constants now carry dimensional units, allowing their units to
  participate in `Measurement` calculations.
- Added worked examples for measurement formatting, speed of sound, Hooke's
  law, pendulum gravity, and radioactive decay, plus plotting sample images.
- Added planetary symbols and the `plus_minus` symbol key.

### Changed (breaking)
- `Constant.unit` is now a `Unit` object rather than a string.
- Renamed the superscript three symbol key from
  `superscript_three_3` to `cubed`.

## 0.11.0

### Added
- `labplotlib.consts` provides scientific constants in SI units, including
  the Boltzmann constant (`consts.kb`), speed of light, Planck constant,
  particle masses and gravitational constant.
- Constants behave like floats and expose their `name`, `value`, `unit` and
  `ref`. They can be used directly in arithmetic with `Measurement` objects;
  their own uncertainty is not propagated.
- Running `src/labplotlib/consts.py` directly lists the available constants.

## 0.10.0

### Added
- `scatter_with_bands()` draws a linear fit with pointwise confidence and
  prediction bands. Both default to 95% coverage, which can be adjusted.
  Bands can use measurement uncertainties or supplied uncertainties, and
  `fit_range` can extend the fit beyond the data.

## 0.9.0

### Added
- `fit_model()` fits any `model(x, *params)` with uncertainties, χ², reduced χ²
  and p-value; built-in `exponential_decay`, `exponential_rise`, `lorentzian`,
  `gaussian`, `power_law` and `diode` models guess their own start values.
- `scatter_with_fit()` and `scatter_with_residuals()` accept `model`, `p0`,
  `show_stats`, `xerr`, `xscale` and `yscale`; `annotate_fit()` adds a
  statistics box.
- `bode_plot()` draws gain in dB with phase on a twin axis.
- Electronics helpers: `cutoff_frequency`, `rolloff_slope`, `resonance`,
  `time_constant`, `rise_time`, `phase_from_delay`, `time_delay`,
  `phase_difference`, `phase_from_lissajous`.
- `Measurement` gains `apply()`, `sin`/`cos`/`tan`/`arcsin`/`arccos`/`arctan`/
  `exp`/`log`/`log10`/`sqrt` in `labplotlib.measurement` with error propagation,
  `prefix="auto"` and `uncertainty_digits` in `to_string()`.
- `PolynomialFit` gains `p_value` and `dof`.

### Changed
- `scatter_with_fit()` draws and uses `Measurement` uncertainties by default;
  pass `use_errors=False` to disable.

## 0.8.0

### Added
- `scatter_plot()` colours points by a third variable `c`, with `cmap`,
  `colorbar`, `colorbar_label`, `vmin`, and `vmax` options.
- `get_cmap()` resolves Seaborn/Matplotlib colormap names; the default is
  `"crest"`, with `"flare"` and `"Spectral"` recommended.
- `add_colorbar()` attaches a labelled colourbar to an axes.

### Changed
- Fit plots colour the data and its fit with the same hue (fit paler). On shared
  axes each new dataset takes the next colour in the cycle. `fit_color` now
  defaults to `None` instead of `"C1"`.

## 0.6.0

### Added
- `Measurement.to_string()` supports raw, automatic, and scientific formats,
  optional units, and SI prefixes that rescale display only. Automatic format
  uses decimal notation for magnitudes from 10⁻³ up to (but not including)
  10³, and scientific notation outside that range.
- Measurement strings round to three decimal places by default; override this
  with `decimals=` or disable rounding with `decimals=None`.
- `Measurement.set_unit()` stores display-only unit and SI-prefix metadata,
  which is included by `str()` and never changes arithmetic.
- `Measurement.mean()` combines the sample standard error with independently
  propagated individual measurement uncertainties in quadrature.

## 0.5.0

### Added
- `Measurement` instances now print their value and, when available, their
  uncertainty.

## 0.4.0

### Changed
- Plotting helpers are now provided by `labplotlib.plotting` instead of
  `labplotlib.plots`.
- Fit plots can label the fit by slope or polynomial degree; residual plots
  use a taller figure with more space for the fit than the residual panel.

## 0.3.0

### Changed
- Plotting functions and `finish_plot` no longer show figures by default.
- Plotting functions no longer apply a global theme. Call `apply_theme`
  explicitly to opt in. When no save or show is requested, plot functions
  leave layout and finalization to the caller.
- Axis styling leaves unspecified labels unchanged.

### Added
- Existing axes can be supplied for composable plots, including a pair of axes
  for `scatter_with_residuals`.
- `polynomial_fit` provides fit coefficients, residuals, R², and chi-squared
  statistics, with optional weighting by y uncertainties.
- Plot labels, colors, markers, and save DPI can be customized.
- `Measurement` supports supplied absolute/relative uncertainties, sample
  standard deviations, quadrature propagation, and pandas columns.

## 0.2.0

### Changed (breaking)
- Modules renamed to lowercase: `labplotlib.styling` and `labplotlib.symbols`.
- Importing the package no longer changes global matplotlib state; call
  `apply_theme()` (plot functions do this automatically).
- Symbol `"+/-"` renamed to `"plus_minus"`; `"approximately_equal_to"` is now
  `≈` (the former `≅` is `"congruent_to"`); `"set_universal"` is now `𝕌`;
  `"multiplication"` is now `×`.
- `search` is now case-insensitive.

### Added
- Public plotting API: `line_plot`, `scatter_with_fit`, `errorbar_plot`,
  `style_axis`, `finish_plot`, `apply_theme`.
- `finish_plot` can skip saving/showing, creates the save directory, and
  returns the figure.
- `py.typed` marker, MIT license, project URLs, tests and CI.

### Fixed
- `print_symbols` no longer fails on multi-character symbols and pads hex
  escapes correctly.

## 0.1.0
- Initial release.
