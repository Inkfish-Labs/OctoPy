import unittest
from io import StringIO

import numpy as np
import pandas as pd

from octopy import (
    Measurement,
    Unit,
    arccos,
    arcsin,
    arctan,
    cos,
    cosh,
    errorbar_plot,
    polynomial_fit,
    scatter_with_residuals,
    sin,
    sinh,
    tan,
    tanh,
)
from octopy.dimensions import metre


class MeasurementTests(unittest.TestCase):
    def test_print_each_formats_array_items_on_separate_lines(self):
        measurement = Measurement([1200, 2400], [12, 24], unit="m")
        output = StringIO()

        measurement.print_each(
            prefix="auto", uncertainty_digits=2, file=output
        )

        self.assertEqual(
            output.getvalue(),
            "(1.200 ± 0.012) km\n(2.400 ± 0.024) km\n",
        )

    def test_estimate_and_samples_have_clear_factory_semantics(self):
        estimate = Measurement.from_estimate(
            10, 0.4, relative=0.1, granularity=0.2, unit="m"
        )
        np.testing.assert_allclose(estimate.uncertainty, np.sqrt(0.16 + 1 + 0.04))
        self.assertEqual(estimate.unit.symbol, "m")

        samples = Measurement.from_samples([1, 2, 3], unit="s")
        self.assertEqual(samples.value, 2)
        self.assertAlmostEqual(samples.uncertainty, np.sqrt(1 / 3))

        spread = Measurement.from_samples(
            [1, 2, 3], uncertainty="standard_deviation"
        )
        self.assertAlmostEqual(spread.uncertainty, 1)
        with self.assertRaisesRegex(ValueError, "standard_error.*standard_deviation"):
            Measurement.from_samples([1, 2], uncertainty="variance")

    def test_pm_combines_independent_components_and_relative_uncertainty(self):
        m = Measurement.from_pm(
            [10, -20], [3, 4], relative=0.1, granularity=2, unit=metre
        )
        np.testing.assert_allclose(m.uncertainty, np.sqrt([14, 24]))
        np.testing.assert_allclose(m.relative_uncertainty(), np.sqrt([14, 24]) / [10, 20])
        self.assertIs(m.unit, metre)
        self.assertIsNone(Measurement.from_pm(2).uncertainty)
        with self.assertRaises(ValueError):
            Measurement.from_pm(0, 1).relative_uncertainty()

    def test_sample_spread_and_standard_error(self):
        m = Measurement.from_stdev([1, 2, 3], granularity=0.5, unit="m")
        self.assertEqual(m.value, 2)
        self.assertAlmostEqual(m.uncertainty, np.sqrt(1.25))
        self.assertEqual(m.unit.symbol, "m")
        mean = Measurement.from_stdev([1, 2, 3], mean_error=True, granularity=0.5)
        self.assertAlmostEqual(mean.uncertainty, np.sqrt(1 / 3 + 0.25))
        vectors = Measurement.from_stdev([[1, 10], [3, 14]], axis=0)
        np.testing.assert_allclose(vectors.value, [2, 12])
        np.testing.assert_allclose(vectors.uncertainty, np.sqrt([2, 8]))
        with self.assertRaises(ValueError):
            Measurement.from_stdev([1])

    def test_mean_combines_standard_error_and_independent_uncertainties(self):
        readings = Measurement([1, 2, 3], [0.3, 0.4, 0.5], unit="m", prefix="milli")
        result = readings.mean()
        self.assertAlmostEqual(result.value, 2)
        self.assertAlmostEqual(result.uncertainty, np.sqrt(1 / 3 + (0.09 + 0.16 + 0.25) / 9))
        self.assertEqual((result.unit.symbol, result.prefix), ("m", "milli"))
        np.testing.assert_array_equal(readings.value, [1, 2, 3])
        np.testing.assert_allclose(readings.uncertainty, [0.3, 0.4, 0.5])

    def test_mean_missing_uncertainty_and_axes(self):
        result = Measurement([1, 2, 3]).mean()
        self.assertAlmostEqual(result.uncertainty, np.sqrt(1 / 3))
        readings = Measurement([[1, 10], [3, 14]], 0.2)
        result = readings.mean(axis=0)
        np.testing.assert_allclose(result.value, [2, 12])
        np.testing.assert_allclose(result.uncertainty, np.sqrt([1.02, 4.02]))
        row_means = readings.mean(axis=-1)
        np.testing.assert_allclose(row_means.value, [5.5, 8.5])
        np.testing.assert_allclose(row_means.uncertainty, np.sqrt([20.27, 30.27]))
        with self.assertRaisesRegex(ValueError, "at least two"):
            Measurement([1]).mean()
        with self.assertRaisesRegex(ValueError, "at least two"):
            Measurement([[1], [2]]).mean(axis=1)
        with self.assertRaisesRegex(ValueError, "at least two"):
            Measurement(1).mean()

    def test_mean_speed_from_dataframe_measurements(self):
        frame = pd.DataFrame({
            "length": [0.85, 0.86, 0.84],
            "length_error": [0.01, 0.01, 0.01],
            "frequency": [200, 200, 200],
            "frequency_error": [1, 1, 1],
            "harmonic": [1, 1, 1],
        })
        length = Measurement.from_dataframe(frame, "length", uncertainty="length_error")
        frequency = Measurement.from_dataframe(frame, "frequency", uncertainty="frequency_error")
        harmonic = Measurement.from_dataframe(frame, "harmonic")
        speed = 2 * length * frequency / harmonic
        mean = speed.mean()
        np.testing.assert_allclose(speed.value, [340, 344, 336])
        expected_errors = np.sqrt(4**2 + np.array([1.7, 1.72, 1.68]) ** 2)
        np.testing.assert_allclose(speed.uncertainty, expected_errors)
        expected = np.sqrt(16 / 3 + np.sum(expected_errors**2) / 9)
        self.assertAlmostEqual(mean.value, 340)
        self.assertAlmostEqual(mean.uncertainty, expected)

    def test_propagation_and_missing_errors(self):
        a = Measurement.from_pm(4, 0.2)
        b = Measurement.from_pm(2, 0.1)
        self.assertAlmostEqual((a + b).uncertainty, np.hypot(0.2, 0.1))
        self.assertAlmostEqual((a * b).uncertainty, np.hypot(2 * 0.2, 4 * 0.1))
        self.assertAlmostEqual((a / b).uncertainty, np.hypot(0.2 / 2, 4 * 0.1 / 4))
        self.assertAlmostEqual((a**2).uncertainty, 1.6)
        self.assertAlmostEqual((10 - a).value, 6)
        self.assertAlmostEqual((10 / a).uncertainty, 0.125)
        self.assertIsNone((Measurement(1) + 2).uncertainty)
        self.assertAlmostEqual((a + Measurement(1)).uncertainty, 0.2)
        with self.assertRaises(ZeroDivisionError):
            a / Measurement(0)
        with self.assertRaises(ValueError):
            Measurement(2, -1)

    def test_string_representation(self):
        self.assertEqual(str(Measurement(4)), "4.000")
        self.assertEqual(str(Measurement(4, 0.2)), "4.000 ± 0.200")

    def test_computed_unit_strings_use_derived_si_units(self):
        force = Measurement(12, 0.5, unit=Unit.parse("m kg s⁻²"))
        momentum = Measurement(3, unit=Unit.parse("m kg s⁻¹"))

        self.assertEqual(str(force), "(12.000 ± 0.500) N")
        self.assertEqual(force.to_string(prefix="milli"), "(1.200 × 10⁴ ± 500.000) mN")
        self.assertEqual(str(momentum), "3.000 m kg s⁻¹")

    def test_selectable_string_formats_and_si_prefixes_do_not_change_math(self):
        measurement = Measurement(2_000_000, 100_000)
        self.assertEqual(measurement.to_string(format="raw"), "2000000.000 ± 100000.000")
        self.assertEqual(measurement.to_string(), "2.000 × 10⁶ ± 1.000 × 10⁵")
        self.assertEqual(
            Measurement(4).to_string(format="scientific"),
            "4.000 × 10⁰",
        )
        self.assertEqual(
            measurement.to_string(unit="Pa", prefix="mega"),
            "(2.000 ± 0.100) MPa",
        )
        self.assertEqual(
            Measurement(2_000_000_000).to_string(unit="Pa", prefix="G"),
            "2.000 GPa",
        )
        self.assertEqual(Measurement(999).to_string(), "999.000")
        self.assertEqual(Measurement(0.001).to_string(), "0.001")
        self.assertEqual(Measurement(0.0001).to_string(), "1.000 × 10⁻⁴")
        self.assertEqual(measurement.to_string(decimals=1), "2.0 × 10⁶ ± 1.0 × 10⁵")
        self.assertEqual(measurement.to_string(decimals=None), "2 × 10⁶ ± 1 × 10⁵")
        self.assertEqual(measurement.value, 2_000_000)
        self.assertEqual((measurement + Measurement(1)).value, 2_000_001)

    def test_stored_display_units_do_not_affect_arithmetic(self):
        measurement = Measurement(2_000_000, 100_000)
        measurement.set_unit("Pa", "mega")
        self.assertEqual(str(measurement), "(2.000 ± 0.100) MPa")
        self.assertEqual(measurement.unit.symbol, "Pa")
        self.assertEqual(measurement.prefix, "mega")
        self.assertEqual((measurement + Measurement(1)).unit.symbol, "Pa")
        self.assertEqual(measurement.value, 2_000_000)

        measurement.set_unit("m")
        self.assertEqual(str(measurement), "(2.000 × 10⁶ ± 1.000 × 10⁵) m")
        measurement.set_unit(None)
        self.assertIsNone(measurement.unit)
        self.assertEqual(str(measurement), "2.000 × 10⁶ ± 1.000 × 10⁵")

    def test_scientific_rounding_normalizes_exponent(self):
        self.assertEqual(Measurement(9_999).to_string(decimals=0), "1 × 10⁴")

    def test_string_format_rejects_invalid_options(self):
        with self.assertRaisesRegex(ValueError, "prefix requires"):
            Measurement(1).to_string(prefix="k")
        with self.assertRaisesRegex(ValueError, "unsupported SI prefix"):
            Measurement(1).to_string(unit="m", prefix="unknown")
        with self.assertRaisesRegex(ValueError, "decimals"):
            Measurement(1).to_string(decimals=-1)
        with self.assertRaisesRegex(ValueError, "prefix requires"):
            Measurement(1).set_unit(None, prefix="k")
        with self.assertRaisesRegex(ValueError, "unsupported SI prefix"):
            Measurement(1).set_unit("m", prefix="unknown")

    def test_dataframe_columns_and_plot_integration(self):
        import matplotlib.pyplot as plt

        frame = pd.DataFrame({"time": [0, 1, 2], "distance": [1, 3, 5], "error": [0.2] * 3})
        m = Measurement.from_dataframe(frame, "distance", uncertainty="error")
        fit = polynomial_fit(frame["time"], m)
        np.testing.assert_allclose(fit.coefficients, [2, 1])
        self.assertIsNotNone(fit.chi_squared)
        fig = errorbar_plot(frame["time"], m)
        self.assertEqual(len(fig.axes[0].containers), 1)
        fig2 = scatter_with_residuals(frame["time"], m)
        self.assertEqual(len(fig2.axes[0].containers), 1)
        column = pd.Series([Measurement.from_pm(v, 0.2) for v in frame["distance"]])
        fig3 = errorbar_plot(frame["time"], column)
        self.assertEqual(len(fig3.axes[0].containers), 1)
        np.testing.assert_allclose(polynomial_fit(frame["time"], column).coefficients, [2, 1])
        plt.close(fig)
        plt.close(fig2)
        plt.close(fig3)

    def test_dataframe_columns_accept_positions_and_units(self):
        frame = pd.DataFrame({
            "time": [0, 1],
            "distance": [1.0, 2.0],
            "error": [0.1, 0.2],
        })

        by_position = Measurement.from_dataframe(
            frame, 1, uncertainty=-1, unit=metre
        )
        by_name = Measurement.from_dataframe(
            frame, "distance", uncertainty="error", unit="m"
        )

        np.testing.assert_array_equal(by_position.value, by_name.value)
        np.testing.assert_array_equal(by_position.uncertainty, by_name.uncertainty)
        self.assertIs(by_position.unit, metre)
        self.assertEqual(by_name.unit.symbol, "m")

    def test_csv_can_be_read_without_an_intermediate_dataframe(self):
        csv = StringIO("time;distance;error;relative\n0;2;0.2;0.05\n1;4;0.3;0.1\n")
        measurement = Measurement.from_csv(
            csv,
            "distance",
            uncertainty=2,
            relative=3,
            unit="m",
            sep=";",
        )

        np.testing.assert_allclose(measurement.value, [2, 4])
        np.testing.assert_allclose(measurement.uncertainty, np.sqrt(
            np.array([0.2, 0.3]) ** 2 + np.array([0.1, 0.4]) ** 2
        ))
        self.assertEqual(measurement.unit.symbol, "m")

    def test_dataframe_column_errors_are_clear(self):
        frame = pd.DataFrame({"value": [1, 2]})
        with self.assertRaisesRegex(IndexError, "column position 2"):
            Measurement.from_dataframe(frame, 2)
        with self.assertRaisesRegex(KeyError, "missing.*not found"):
            Measurement.from_dataframe(frame, "missing")
        with self.assertRaisesRegex(TypeError, "header name or integer position"):
            Measurement.from_dataframe(frame, 1.0)

    def test_partial_missing_column_errors_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "mixes"):
            errorbar_plot([1, 2], pd.Series([Measurement(1), Measurement(2, 0.1)]))

    def test_trigonometry_accepts_radians_degrees_and_angle_units(self):
        self.assertAlmostEqual(float(sin(np.pi / 6).value), 0.5)
        self.assertAlmostEqual(float(cos(60, degrees=True).value), 0.5)
        self.assertAlmostEqual(float(tan(45, degrees=True).value), 1.0)

        angle = Measurement(30, 1, unit="degree")
        result = sin(angle)
        self.assertAlmostEqual(float(result.value), 0.5)
        self.assertAlmostEqual(
            float(result.uncertainty), np.cos(np.deg2rad(30)) * np.deg2rad(1)
        )
        self.assertIsNone(result.unit)
        self.assertEqual(str(angle), "(30.000 ± 1.000)°")

    def test_hyperbolic_trigonometry_accepts_radians_degrees_and_angle_units(self):
        self.assertAlmostEqual(float(sinh(1).value), np.sinh(1))
        self.assertAlmostEqual(float(cosh(60, degrees=True).value), np.cosh(np.pi / 3))
        self.assertAlmostEqual(float(tanh(np.pi / 4).value), np.tanh(np.pi / 4))

        angle = Measurement(30, 1, unit="degree")
        radians = np.deg2rad(30)
        uncertainty = np.deg2rad(1)
        for function, expected, derivative in (
            (sinh, np.sinh(radians), np.cosh(radians)),
            (cosh, np.cosh(radians), np.sinh(radians)),
            (tanh, np.tanh(radians), 1 / np.cosh(radians) ** 2),
        ):
            with self.subTest(function=function.__name__):
                result = function(angle)
                self.assertAlmostEqual(float(result.value), expected)
                self.assertAlmostEqual(
                    float(result.uncertainty), derivative * uncertainty
                )
                self.assertIsNone(result.unit)

    def test_inverse_trigonometry_can_return_degrees(self):
        angle = arctan(1, degrees=True)
        self.assertAlmostEqual(float(angle.value), 45)
        self.assertEqual(angle.unit.symbol, "°")
        self.assertAlmostEqual(float(arcsin(0.5).value), np.pi / 6)
        self.assertAlmostEqual(float(arccos(0.5, degrees=True).value), 60)
        self.assertAlmostEqual(float(arctan(Measurement(1, 0.01), degrees=True).uncertainty),
                               np.rad2deg(0.01 / 2))

    def test_trigonometry_rejects_non_angle_units(self):
        with self.assertRaisesRegex(ValueError, "angle or dimensionless"):
            sin(Measurement(1, unit="m"))
        with self.assertRaisesRegex(ValueError, "dimensionless"):
            arcsin(Measurement(0.5, unit="m"))
        with self.assertRaisesRegex(TypeError, "degrees"):
            sin(1, degrees=1)
        with self.assertRaises(ValueError):
            arcsin(Measurement(1, 0.1))


if __name__ == "__main__":
    unittest.main()
