import unittest
from fractions import Fraction

from labplotlib import Unit


class UnitTests(unittest.TestCase):
    def setUp(self):
        self.meter = Unit("metre", "m", (1, 0, 0, 0, 0, 0, 0))
        self.second = Unit("second", "s", (0, 1, 0, 0, 0, 0, 0))

    def test_stores_seven_si_base_dimension_exponents(self):
        speed = self.meter / self.second
        self.assertEqual(speed.dimensions, (1, -1, 0, 0, 0, 0, 0))
        self.assertEqual(speed.vector, speed.dimensions)
        self.assertEqual(str(speed), "metre second^-1")
        named_speed = Unit("fard", "m/s", speed.vector)
        self.assertEqual(str(named_speed), "fard")
        Unit.set_display_style("symbol")
        try:
            self.assertEqual(str(speed), "ms^-1")
            self.assertEqual(str(named_speed), "ms^-1")
        finally:
            Unit.set_display_style("name")

    def test_multiplication_and_division_add_and_subtract_exponents(self):
        speed = self.meter / self.second
        acceleration = speed / self.second
        self.assertEqual(acceleration.dimensions, (1, -2, 0, 0, 0, 0, 0))
        self.assertEqual((speed * self.second).dimensions, self.meter.dimensions)
        self.assertTrue((self.meter / self.meter).is_dimensionless)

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
        from labplotlib import Measurement

        distance = Measurement(10, 0.1, unit=self.meter)
        duration = Measurement(2, 0.1, unit=self.second)
        speed = distance / duration
        self.assertEqual(speed.unit.vector, (1, -1, 0, 0, 0, 0, 0))
        self.assertEqual((distance * distance).unit.vector, (2, 0, 0, 0, 0, 0, 0))
        self.assertEqual((distance + Measurement(1)).unit, self.meter)
        self.assertIsNone((Measurement(1) * Measurement(2)).unit)
        with self.assertRaisesRegex(ValueError, "incompatible units"):
            distance + duration


if __name__ == "__main__":
    unittest.main()
