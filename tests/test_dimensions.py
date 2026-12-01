import unittest
from fractions import Fraction

import numpy as np

from octopy import Measurement, Unit


class UnitTests(unittest.TestCase):
    def setUp(self):
        self.meter = Unit("metre", "m", (1, 0, 0, 0, 0, 0, 0))
        self.second = Unit("second", "s", (0, 1, 0, 0, 0, 0, 0))

    def test_stores_seven_si_base_dimension_exponents(self):
        speed = self.meter / self.second
        self.assertEqual(speed.dimensions, (1, -1, 0, 0, 0, 0, 0))
        self.assertEqual(speed.vector, speed.dimensions)
        self.assertEqual(str(speed), "metre second⁻¹")
        named_speed = Unit("fard", "m/s", speed.vector)
        self.assertEqual(str(named_speed), "fard")
        Unit.set_display_style("symbol")
        try:
            self.assertEqual(str(speed), "m s⁻¹")
            self.assertEqual(str(named_speed), "m s⁻¹")
        finally:
            Unit.set_display_style("name")

    def test_multiplication_and_division_add_and_subtract_exponents(self):
        speed = self.meter / self.second
        acceleration = speed / self.second
        self.assertEqual(acceleration.dimensions, (1, -2, 0, 0, 0, 0, 0))
        self.assertEqual((speed * self.second).dimensions, self.meter.dimensions)
        self.assertTrue((self.meter / self.meter).is_dimensionless)

    def test_derived_units_are_used_when_dimensions_match(self):
        force = self.meter * Unit.parse("kg") / self.second**2
        higher_order = force / self.second

        self.assertEqual(str(force), "newton")
        self.assertEqual(force.to_string(prefix="k"), "kilonewton")
        Unit.set_display_style("symbol")
        try:
            self.assertEqual(str(force), "N")
            self.assertEqual(str(higher_order), "m kg s⁻³")
            self.assertEqual(force.to_string(prefix="k"), "kN")
        finally:
            Unit.set_display_style("name")

    def test_powers_and_dimension_compatibility(self):
        area = self.meter**2
        self.assertEqual(area.dimensions, (2, 0, 0, 0, 0, 0, 0))
        self.assertTrue(self.meter.is_compatible(Unit("distance", "x", (1, 0, 0, 0, 0, 0, 0))))
        self.assertNotEqual(self.meter, self.second)
        self.assertTrue((area**0.5).is_compatible(self.meter))
        self.assertTrue((area**Fraction(1, 2)).is_compatible(self.meter))
        self.assertTrue((self.meter**0).is_dimensionless)

    def test_rejects_invalid_dimensions_and_powers(self):
        with self.assertRaisesRegex(ValueError, "seven exponents"):
            Unit("invalid", "x", (1, 0, 0))
        with self.assertRaisesRegex(ValueError, "finite real"):
            Unit("invalid", "x", (1, 0, 0, 0, 0, float("inf"), 0))
        with self.assertRaisesRegex(ValueError, "finite real"):
            Unit("invalid", "x", (1, 0, 0, 0, 0, True, 0))
        with self.assertRaisesRegex(ValueError, "power"):
            self.meter**float("nan")

    def test_measurement_arithmetic_propagates_units_when_present(self):
        distance = Measurement(10, 0.1, unit=self.meter)
        duration = Measurement(2, 0.1, unit=self.second)
        speed = distance / duration
        self.assertEqual(speed.unit.vector, (1, -1, 0, 0, 0, 0, 0))
        self.assertEqual((distance * distance).unit.vector, (2, 0, 0, 0, 0, 0, 0))
        self.assertEqual((distance + Measurement(1)).unit, self.meter)
        self.assertIsNone((Measurement(1) * Measurement(2)).unit)
        with self.assertRaisesRegex(ValueError, "incompatible units"):
            distance + duration

    def test_parses_aliases_prefixes_and_scaled_powers(self):
        cm = Unit.parse("cm")
        centimetre = Unit.parse("centimetre")
        area = Unit.parse("cm^2")

        self.assertTrue(cm.is_compatible(self.meter))
        self.assertEqual(cm.scale, 0.01)
        self.assertEqual(centimetre.scale, 0.01)
        self.assertEqual(area.scale, 0.0001)
        self.assertEqual(area.symbol, "cm²")
        self.assertEqual(Unit.parse("MPa").scale, 1_000_000)
        self.assertEqual(Unit.parse("m s⁻²").vector, (1, -2, 0, 0, 0, 0, 0))
        self.assertEqual(Unit.parse("m · s⁻²").vector, (1, -2, 0, 0, 0, 0, 0))

    def test_scaled_measurements_convert_during_addition_and_preserve_display_units(self):
        distance_cm = Measurement(100, 1, unit="cm")
        distance_m = Measurement(2, 0.1, unit="m")

        total = distance_cm + distance_m
        area = distance_cm**2

        np.testing.assert_allclose((total.value, total.uncertainty), (300, np.hypot(1, 10)))
        self.assertEqual(total.unit.symbol, "cm")
        self.assertEqual(area.unit.scale, 0.0001)
        self.assertAlmostEqual(float(area.value * area.unit.scale), 1)
        self.assertEqual(str(distance_cm), "(100.000 ± 1.000) cm")

    def test_degrees_are_a_scaled_dimensionless_angle_unit(self):
        degree = Unit.parse("degrees")

        self.assertTrue(degree.is_dimensionless)
        self.assertEqual(degree.symbol, "°")
        self.assertAlmostEqual(degree.convert(180, "radian"), np.pi)
        self.assertAlmostEqual(Unit.parse("radian").convert(np.pi, degree), 180)
        self.assertAlmostEqual(Measurement(180, 2, unit="deg").to("rad").value, np.pi)
        self.assertAlmostEqual(
            float(Measurement(180, 2, unit="deg").to("rad").uncertainty),
            2 * np.pi / 180,
        )
        self.assertAlmostEqual((degree**2).scale, (np.pi / 180)**2)
        self.assertEqual((degree**2).symbol, "°²")

    def test_derived_unit_dimensions_follow_si(self):
        self.assertEqual(Unit.parse("lx").vector, (-2, 0, 0, 0, 0, 0, 1))
        self.assertEqual(Unit.parse("Gy").vector, (2, -2, 0, 0, 0, 0, 0))
        self.assertEqual(Unit.parse("kat").vector, (0, -1, 0, 0, 0, 1, 0))


if __name__ == "__main__":
    unittest.main()
