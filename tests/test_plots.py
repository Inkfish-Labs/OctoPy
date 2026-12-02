import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("MPLBACKEND", "Agg")

import numpy as np  # noqa: E402
from matplotlib import pyplot as plt  # noqa: E402
from scipy.stats import norm, t  # noqa: E402

from octopy import (  # noqa: E402
    Measurement,
    apply_theme,
    contour_plot,
    errorbar_plot,
    finish_plot,
    fit_data,
    get_cmap,
    heatmap_plot,
    histogram_plot,
    line_plot,
    polar_plot,
    polynomial_fit,
    quick_style,
    scatter_plot,
    scatter_with_bands,
    scatter_with_fit,
    scatter_with_residuals,
    show_plot,
    york_fit,
)


class FitBandTests(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def band_width(self, ax, name, x):
        band = next(c for c in ax.collections if c.get_label().endswith(name))
        vertices = band.get_paths()[0].vertices
        y = vertices[np.isclose(vertices[:, 0], x, rtol=0, atol=1e-12), 1]
        self.assertGreaterEqual(len(y), 2)
        return (y.max() - y.min()) / 2

    def test_unweighted_bands_match_ols_formula_and_extend_range(self):
        x = np.array([0., 1., 2., 3., 4.])
        y = np.array([1., 2.8, 5.2, 6.7, 9.1])
        fig = scatter_with_bands(x, y, fit_range=(0, 6))
        ax = fig.axes[0]
        line = ax.lines[0]
        self.assertEqual(line.get_xdata()[-1], 6)
        residuals = y - np.polyval(np.polyfit(x, y, 1), x)
        variance = np.sum(residuals ** 2) / 3
        leverage = 1 / 5 + (6 - x.mean()) ** 2 / np.sum((x - x.mean()) ** 2)
        critical = t.ppf(.975, 3)
        self.assertAlmostEqual(self.band_width(ax, "confidence", 6),
                               critical * np.sqrt(variance * leverage))
        self.assertAlmostEqual(self.band_width(ax, "prediction", 6),
                               critical * np.sqrt(variance * (1 + leverage)))

    def test_weighted_measurement_and_explicit_future_uncertainty(self):
        x = np.array([0., 1., 2., 3.])
        errors = np.array([.1, .2, .4, .3])
        y = Measurement([0., 1.1, 1.7, 3.3], errors)
        with self.assertRaisesRegex(ValueError, "prediction_uncertainty"):
            scatter_with_bands(x, y)
        fig = scatter_with_bands(x, y, prediction_uncertainty=.5)
        ax = fig.axes[0]
        weights = 1 / errors ** 2
        center = np.average(x, weights=weights)
        variance = 1 / weights.sum() + (3 - center) ** 2 / np.sum(weights * (x - center) ** 2)
        self.assertAlmostEqual(self.band_width(ax, "confidence", 3),
                               norm.ppf(.975) * np.sqrt(variance))
        self.assertAlmostEqual(self.band_width(ax, "prediction", 3),
                               norm.ppf(.975) * np.sqrt(variance + .5 ** 2))
        self.assertTrue(ax.containers)
        np.testing.assert_allclose(ax.lines[-1].get_ydata()[-1],
                                   np.polyval(np.polyfit(x, y.value, 1, w=1/errors), 3))

    def test_explicit_and_constant_uncertainties_and_residual_mode(self):
        fig = scatter_with_bands([0, 1, 2], Measurement([1, 2, 4], .2),
                                 confidence_uncertainty=.5, confidence_level=.9)
        ax = fig.axes[0]
        self.assertAlmostEqual(self.band_width(ax, "confidence", 2), norm.ppf(.95) * .5)
        self.assertGreater(self.band_width(ax, "prediction", 2), 0)
        without = scatter_with_bands([0, 1, 2], Measurement([1, 2, 4], .2),
                                     use_errors=False, prediction_band=False)
        self.assertFalse(without.axes[0].containers)
        self.assertFalse(any(c.get_label().endswith("prediction")
                             for c in without.axes[0].collections))

    def test_validation_and_composition(self):
        x, y = [1, 2, 3], [1, 2, 4]
        fig, ax = plt.subplots()
        self.assertIs(scatter_with_bands(x, y, ax=ax, fit_range=(1, 10), xscale="log"), fig)
        self.assertEqual(ax.lines[0].get_xdata()[-1], 10)
        for kwargs in (
            {"confidence_level": 1}, {"fit_range": (2, 1)}, {"fit_range": (0, 4), "xscale": "log"},
            {"confidence_uncertainty": -1}, {"prediction_uncertainty": [1, 2]},
            {"prediction_band": False, "prediction_uncertainty": 1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                scatter_with_bands(x, y, **kwargs)
        with self.assertRaisesRegex(ValueError, "at least three"):
            scatter_with_bands([1, 2], [1, 2])


class FitColourTests(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def test_second_dataset_gets_new_colour_and_fit_is_paler_same_hue(self):
        fig, ax = plt.subplots()
        scatter_with_fit([1, 2, 3], [1, 2, 3.1], ax=ax)
        scatter_with_fit([1, 2, 3], [2, 4, 6.2], ax=ax)

        first, second = ax.collections
        self.assertNotEqual(first.get_facecolor()[0].tolist(), second.get_facecolor()[0].tolist())
        data = np.array(first.get_facecolor()[0][:3])
        fit = np.array(ax.lines[0].get_color() if isinstance(ax.lines[0].get_color(), tuple)
                       else plt.matplotlib.colors.to_rgb(ax.lines[0].get_color()))
        self.assertTrue(np.all(fit >= data))
        self.assertTrue(np.all(fit > data - 1e-9))

    def test_fit_values_are_only_shown_by_show_stats(self):
        fig = scatter_with_fit([0, 1, 2], [1, 3, 5])
        ax = fig.axes[0]
        self.assertEqual(ax.lines[0].get_label(), "fit")
        self.assertFalse(ax.texts)

        annotated = scatter_with_fit([0, 1, 2], [1, 3, 5], show_stats=True)
        annotated_ax = annotated.axes[0]
        self.assertEqual(annotated_ax.lines[0].get_label(), "fit")
        self.assertIn("m =", annotated_ax.texts[0].get_text())


class ColormapTests(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def test_default_cmap_is_crest_and_colorbar_added(self):
        fig = scatter_plot([1, 2, 3], [1, 2, 3], c=[0, 1, 2], colorbar=True, colorbar_label="T")

        self.assertEqual(len(fig.axes), 2)
        self.assertEqual(fig.axes[1].get_ylabel(), "T")
        self.assertEqual(fig.axes[0].collections[0].get_cmap().name, "crest")

    def test_named_cmap_and_no_colorbar_by_default(self):
        fig = scatter_plot([1, 2, 3], [1, 2, 3], c=[0, 1, 2], cmap="Spectral")

        self.assertEqual(len(fig.axes), 1)
        self.assertEqual(fig.axes[0].collections[0].get_cmap().name, "Spectral")

    def test_cmap_without_c_or_bad_c_raises(self):
        with self.assertRaises(ValueError):
            scatter_plot([1, 2], [1, 2], colorbar=True)
        with self.assertRaises(ValueError):
            scatter_plot([1, 2], [1, 2], c=[1, 2, 3])


class PhysicsPlotTests(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def test_histogram_supports_density_and_measurement_values(self):
        fig = histogram_plot(Measurement([1, 2, 2, 3], 0.1), bins=3, density=True)
        heights = fig.axes[0].patches
        self.assertEqual(len(heights), 3)
        self.assertEqual(fig.axes[0].get_ylabel(), "Probability density")
        self.assertAlmostEqual(sum(patch.get_height() * patch.get_width() for patch in heights), 1)
        with self.assertRaisesRegex(ValueError, "one-dimensional"):
            histogram_plot([[1, 2], [3, 4]])

    def test_heatmap_supports_coordinates_and_validation(self):
        fig = heatmap_plot([[1, 2], [3, 4]], x=[10, 20], y=[30, 40], colorbar_label="V")
        self.assertEqual(len(fig.axes), 2)
        self.assertEqual(fig.axes[1].get_ylabel(), "V")
        np.testing.assert_allclose(fig.axes[0].collections[0].get_array(), [[1, 2], [3, 4]])
        with self.assertRaisesRegex(ValueError, "both be supplied"):
            heatmap_plot([[1, 2]], x=[10, 20])

    def test_contour_supports_lines_and_labels(self):
        z = [[0, 1], [2, 3]]
        fig = contour_plot(z, levels=3, filled=False, labels=True, colorbar=False)
        self.assertEqual(len(fig.axes), 1)
        self.assertTrue(fig.axes[0].collections)
        with self.assertRaisesRegex(ValueError, "two-dimensional"):
            contour_plot([1, 2])

    def test_polar_plot_converts_degrees_and_requires_polar_axes(self):
        fig = polar_plot([0, 90, 180], [1, 2, 1], radial_label="Intensity")
        ax = fig.axes[0]
        self.assertEqual(ax.name, "polar")
        np.testing.assert_allclose(ax.lines[0].get_xdata(), [0, np.pi / 2, np.pi])
        _, ordinary_ax = plt.subplots()
        with self.assertRaisesRegex(ValueError, "polar axes"):
            polar_plot([0], [1], ax=ordinary_ax)


class PlotTests(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def test_apply_theme_defaults_to_noto_sans_and_accepts_custom_font(self):
        with plt.rc_context():
            apply_theme()
            self.assertEqual(plt.rcParams["font.family"], ["Noto Sans"])
            self.assertEqual(plt.rcParams["image.cmap"], "crest")
            self.assertEqual(get_cmap().name, "crest")

            apply_theme(font_family="DejaVu Sans")
            self.assertEqual(plt.rcParams["font.family"], ["DejaVu Sans"])

            apply_theme(preset="paper")
            self.assertEqual(plt.rcParams["axes.facecolor"], "white")
            with self.assertRaisesRegex(ValueError, "preset"):
                apply_theme(preset="unknown")

    def test_apply_theme_configures_global_colours_and_rc_overrides(self):
        with plt.rc_context():
            apply_theme(
                cmap="Spectral",
                palette=["#ff0000", "#00ff00"],
                rc={"figure.dpi": 144},
            )

            self.assertEqual(plt.rcParams["image.cmap"], "Spectral")
            self.assertEqual(get_cmap().name, "Spectral")
            self.assertEqual(plt.rcParams["figure.dpi"], 144)
            fig, ax = plt.subplots()
            np.testing.assert_allclose(ax._get_lines.get_next_color(), (1, 0, 0))
            np.testing.assert_allclose(ax._get_lines.get_next_color(), (0, 1, 0))
            plt.close(fig)

    def test_line_plot_returns_titled_figure(self):
        fig = line_plot([1, 2, 3], [1, 4, 9], title="T", xlabel="x", ylabel="y", show=False)

        ax = fig.axes[0]
        self.assertEqual(ax.get_title(), "T")
        self.assertEqual(ax.get_xlabel(), "x")

    def test_saves_and_creates_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "out"
            line_plot([1, 2], [1, 2], filename="p.png", save_directory=target, show=False)

            self.assertTrue((target / "p.png").is_file())

    def test_scatter_with_fit_has_two_artists(self):
        fig = scatter_with_fit([1, 2, 3, 4], [2, 4, 6, 8], show=False)

        ax = fig.axes[0]
        self.assertEqual(len(ax.lines), 1)
        self.assertEqual(len(ax.collections), 1)

    def test_scatter_with_fit_validates_input(self):
        with self.assertRaises(ValueError):
            scatter_with_fit([1, 2, 3], [1, 2], show=False)
        with self.assertRaises(ValueError):
            scatter_with_fit([1, 2], [1, 2], degree=2, show=False)

    def test_errorbar_plot(self):
        fig = errorbar_plot([1, 2, 3], [1, 2, 3], yerr=[0.1, 0.1, 0.1], show=False)

        self.assertEqual(len(fig.axes), 1)

    def test_composing_plots_preserves_axes_labels_and_does_not_finish(self):
        fig, ax = plt.subplots()
        ax.set_xlabel("time (s)")
        before = dict(plt.rcParams)
        with patch("matplotlib.pyplot.show") as show, patch.object(fig, "tight_layout") as layout:
            self.assertIs(line_plot([0, 1], [1, 2], ax=ax, label="line"), fig)
            self.assertIs(errorbar_plot([0, 1], [1, 2], yerr=0.1, ax=ax), fig)
            show.assert_not_called()
            layout.assert_not_called()
        self.assertEqual(ax.get_xlabel(), "time (s)")
        self.assertEqual(dict(plt.rcParams), before)
        self.assertEqual(ax.lines[0].get_label(), "line")
        plt.close(fig)

    def test_finish_is_explicit_and_show_is_opt_in(self):
        fig = line_plot([0, 1], [1, 2])
        with tempfile.TemporaryDirectory() as tmp, patch("matplotlib.pyplot.show") as show:
            self.assertIs(finish_plot(fig, "nested/plot.png", tmp, dpi=100), fig)
            self.assertTrue((Path(tmp) / "nested" / "plot.png").is_file())
            show.assert_not_called()
            finish_plot(fig, show=True)
            show.assert_called_once()

    def test_quick_style_and_show_plot(self):
        fig, ax = plt.subplots()
        line_plot([0, 1], [1, 2], ax=ax, label="line")
        self.assertIs(quick_style(ax, title="Title", xlabel="x", legend=True), ax)
        self.assertEqual(ax.get_title(), "Title")
        with patch("matplotlib.pyplot.show") as show:
            self.assertIs(show_plot(fig), fig)
            show.assert_called_once()

    def test_fit_statistics_and_weighting(self):
        fit = polynomial_fit([0, 1, 2], [1, 3, 5], yerr=0.5)
        self.assertIsInstance(fit.coefficients, Measurement)
        np.testing.assert_allclose(fit.coefficients.value, [2, 1])
        np.testing.assert_allclose(fit.coefficients.uncertainty, fit.uncertainties)
        np.testing.assert_allclose(fit.coefficients, [2, 1])
        np.testing.assert_allclose(fit.residuals, [0, 0, 0], atol=1e-12)
        np.testing.assert_allclose(fit.uncertainties, [0.35355339, 0.45643546])
        self.assertAlmostEqual(fit.slope.value, 2.0)
        self.assertAlmostEqual(fit.intercept.value, 1.0)
        self.assertAlmostEqual(fit.r_squared, 1.0)
        self.assertAlmostEqual(fit.chi_squared, 0.0)
        self.assertAlmostEqual(fit.reduced_chi_squared, 0.0)
        self.assertIn("m = 2.00 ± 0.35", fit.summary())
        self.assertIn("c = 1.00 ± 0.46", fit.summary())
        weighted = polynomial_fit([0, 1, 2], [0, 1, 10], yerr=[0.1, 0.1, 100])
        self.assertAlmostEqual(weighted.coefficients[0], 1, places=3)
        self.assertIsNone(polynomial_fit([0, 1], [2, 2]).r_squared)
        determined = polynomial_fit([0, 1], [1, 2], yerr=1)
        self.assertIsNone(determined.reduced_chi_squared)
        self.assertIsNotNone(determined.uncertainties)
        exact_unweighted = polynomial_fit([0, 1], [1, 2])
        self.assertIsNone(exact_unweighted.uncertainties)
        self.assertIn("m = 1", exact_unweighted.summary())

        quadratic = polynomial_fit([0, 1, 2, 3], [2, 4, 10, 20], degree=2)
        with self.assertRaisesRegex(ValueError, "linear fit"):
            quadratic.slope
        self.assertIn("c0 =", quadratic.summary())

    def test_fit_infers_and_overrides_measurement_x_errors(self):
        x = Measurement([0.0, 1.0, 2.0, 10.0], [0.01, 0.01, 0.01, 100.0])
        y = Measurement([0.0, 1.0, 2.0, 3.0], 0.1)

        inferred = polynomial_fit(x, y)
        explicit = polynomial_fit(x, y, xerr=0.01)

        self.assertAlmostEqual(inferred.slope.value, 1.0, places=4)
        self.assertLess(explicit.slope.value, inferred.slope.value)
        self.assertIsNotNone(inferred.chi_squared)
        self.assertGreater(inferred.reduced_chi_squared, 0)

        with self.assertRaisesRegex(ValueError, "xerr must be positive"):
            polynomial_fit(x, y, xerr=0)

    def test_york_fit_accounts_for_errors_in_both_coordinates(self):
        x = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        y = np.array([1.0, 3.4, 4.8, 7.4, 8.8])
        xerr = np.array([0.1, 0.8, 0.1, 0.2, 0.1])
        yerr = np.array([0.2, 0.2, 0.3, 0.2, 0.2])

        fit = york_fit(x, y, yerr, xerr=xerr)

        self.assertAlmostEqual(fit.slope.value, 1.9773998610)
        self.assertAlmostEqual(fit.intercept.value, 0.9990502060)
        self.assertGreater(fit.slope.uncertainty, 0)
        self.assertGreater(fit.chi_squared, 0)
        self.assertEqual(fit.dof, 3)
        np.testing.assert_allclose(
            york_fit(x, y, yerr, xerr=xerr).predict(x),
            fit.predict(x),
        )
        dispatched = fit_data(x, y, model="york", yerr=yerr, xerr=xerr)
        np.testing.assert_allclose(dispatched.coefficients, fit.coefficients)

    def test_york_fit_infers_measurement_errors_and_units(self):
        x = Measurement([0, 1, 2, 3], 0.1, unit="s")
        y = Measurement([2, 5, 8, 11], 0.2, unit="m")

        fit = york_fit(x, y)

        np.testing.assert_allclose(fit.coefficients.value, [3, 2], atol=1e-12)
        self.assertEqual(fit.slope.unit.symbol, "m s⁻¹")
        self.assertEqual(fit.intercept.unit.symbol, "m")
        with self.assertRaisesRegex(ValueError, "missing xerr"):
            york_fit([0, 1, 2], [1, 3, 5], yerr=0.1)
        with self.assertRaisesRegex(ValueError, "missing yerr"):
            york_fit([0, 1, 2], [1, 3, 5], xerr=0.1)
        with self.assertRaisesRegex(ValueError, "missing xerr and yerr"):
            york_fit([0, 1, 2], [1, 3, 5])
        with self.assertRaisesRegex(ValueError, "tolerance"):
            york_fit(x, y, tolerance=0)

    def test_plot_prints_fit_summary_on_request(self):
        with patch("builtins.print") as output:
            scatter_with_fit([0, 1, 2], [1, 3, 5], print_summary=True)
        self.assertIn("R²", output.call_args.args[0])

        with patch("builtins.print") as output:
            polynomial_fit([0, 1, 2], [1, 3, 5], print_summary=True)
        self.assertIn("m = ", output.call_args.args[0])
        self.assertIn(" ± ", output.call_args.args[0])

    def test_polynomial_parameter_units_and_gravity(self):
        length = Measurement([0.25, 0.40, 0.55, 0.70, 0.85, 1.00], unit="m")
        period = Measurement([1.01, 1.27, 1.48, 1.68, 1.85, 2.01], 0.02, unit="s")
        fit = polynomial_fit(length, period**2)
        self.assertEqual(fit.slope.unit.symbol, "m⁻¹ s²")
        self.assertEqual(fit.intercept.unit.symbol, "s²")
        self.assertIn("m = (4.015 ± 0.094) m⁻¹ s²", fit.summary())
        self.assertIn("c = (0.009 ± 0.053) s²", fit.summary())
        gravity = 4 * np.pi**2 / fit.slope
        self.assertEqual(gravity.to_string(uncertainty_digits=2), "(9.83 ± 0.23) m s⁻²")
        self.assertAlmostEqual(float(gravity.to("m/s²").value), 9.8327, places=3)

        quadratic = polynomial_fit(length, period**2, degree=2)
        self.assertEqual(
            [parameter.unit.symbol for parameter in quadratic.parameters.values()],
            ["m⁻² s²", "m⁻¹ s²", "s²"],
        )
        self.assertIsNone(polynomial_fit([0, 1, 2], period.value[:3]).slope.unit)
        known_y = polynomial_fit([0, 1, 2], Measurement([1, 2, 3], unit="s"))
        self.assertIsNone(known_y.slope.unit)
        self.assertEqual(known_y.intercept.unit.symbol, "s")
        no_errors = polynomial_fit(Measurement([0, 1], unit="m"),
                                   Measurement([1, 3], unit="s"))
        self.assertIn("m = 2.000000 m⁻¹ s", no_errors.summary())

    def test_scaled_fit_units_and_measurement_columns(self):
        x = Measurement([0, 1, 2], unit="m")
        y = Measurement([0, 100, 200], 1, unit="cm")
        fit = polynomial_fit(x, y)
        self.assertEqual(fit.slope.unit.symbol, "cm/m")
        self.assertAlmostEqual(fit.slope.unit.scale, 0.01)
        self.assertAlmostEqual(float(fit.slope.to("1").value), 1.0)
        self.assertAlmostEqual(float((1 / fit.slope).value), 1.0)
        self.assertAlmostEqual(float((1 / fit.slope).uncertainty), 0.0070710678)

        xs = [Measurement(v, unit="cm") for v in [0, 1, 2]]
        ys = [Measurement(v, 0.1, unit="s") for v in [1, 3, 5]]
        self.assertEqual(polynomial_fit(xs, ys).slope.unit.symbol, "s/cm")
        xs[1] = Measurement(1, unit="m")
        with self.assertRaisesRegex(ValueError, "same units and scale"):
            polynomial_fit(xs, ys)
        tiny = polynomial_fit([0, 1, 2], [0, 1, 2], yerr=1e-16)
        self.assertGreater(float(tiny.slope.uncertainty), 0)

    def test_plot_fit_units_with_and_without_inferred_errors(self):
        x = Measurement([0, 1, 2, 3], unit="m")
        y = Measurement([1, 3, 5, 7], 0.2, unit="s")
        for plot in (scatter_with_fit, scatter_with_bands, scatter_with_residuals):
            for use_errors in (True, False):
                with self.subTest(plot=plot.__name__, use_errors=use_errors):
                    with patch("builtins.print") as output:
                        fig = plot(x, y, show_stats=True, print_summary=True,
                                   use_errors=use_errors)
                    summary = output.call_args.args[0]
                    self.assertIn("m⁻¹ s", summary)
                    self.assertIn(" s", summary)
                    self.assertEqual("χ²" in summary, use_errors)
                    self.assertIn("m⁻¹ s", fig.axes[0].texts[0].get_text())
                    plt.close(fig)

    def test_invalid_fit_input(self):
        for x, y, kwargs in [
            ([[1, 2]], [[1, 2]], {}),
            ([1, 1], [1, 2], {}),
            ([1, float("nan")], [1, 2], {}),
            ([1, 2], [1, 2], {"degree": 1.5}),
            ([1, 2], [1, 2], {"yerr": 0}),
            ([1, 2], [1, 2], {"yerr": [1]}),
        ]:
            with self.subTest(x=x, kwargs=kwargs), self.assertRaises(ValueError):
                polynomial_fit(x, y, **kwargs)

    def test_residuals_with_existing_axes_and_unsorted_x(self):
        fig, axes = plt.subplots(2, 1)
        result = scatter_with_residuals(
            [2, 0, 1], [5, 1, 3], ylabel="position (m)", xlabel="time (s)", axes=axes
        )
        self.assertIs(result, fig)
        self.assertEqual(len(fig.axes), 2)
        self.assertTrue(np.all(np.diff(axes[0].lines[0].get_xdata()) >= 0))
        np.testing.assert_allclose(axes[1].collections[0].get_offsets()[:, 1], 0, atol=1e-12)
        self.assertEqual(axes[1].get_ylabel(), "Residual (position (m))")
        other, other_ax = plt.subplots()
        with self.assertRaises(ValueError):
            scatter_with_residuals([0, 1], [1, 2], axes=(axes[0], other_ax))
        plt.close(other)

    def test_asymmetric_errorbars(self):
        fig = errorbar_plot([1, 2], [2, 3], yerr=[[0.1, 0.2], [0.2, 0.3]])
        self.assertEqual(len(fig.axes[0].containers), 1)
        with self.assertRaises(ValueError):
            errorbar_plot([1, 2], [2, 3], yerr=[0.1, -0.2])

    def test_import_applies_global_theme(self):
        import subprocess
        import sys

        code = (
            "import matplotlib as m; before = dict(m.rcParams); import octopy; "
            "assert dict(m.rcParams) != before; "
            "assert m.rcParams['image.cmap'] == 'crest'; "
            "assert m.rcParams['font.family'] == ['Noto Sans']"
        )
        subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    unittest.main()
