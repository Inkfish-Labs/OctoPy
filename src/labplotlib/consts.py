"""Scientific constants in SI units (CODATA 2018; SI-defining values are exact).

Usage: ``from labplotlib import consts; consts.kb``
"""
if __package__:
    from .dimensions import (
        Unit,
        ampere,
        coulomb,
        dimensionless,
        farad,
        joule,
        kelvin,
        kilogram,
        metre,
        mole,
        newton,
        pascal,
        second,
        tesla,
        watt,
    )
    from .symbols import symbols
else:
    from dimensions import (
        Unit,
        ampere,
        coulomb,
        dimensionless,
        farad,
        joule,
        kelvin,
        kilogram,
        metre,
        mole,
        newton,
        pascal,
        second,
        tesla,
        watt,
    )
    from symbols import symbols

SQ = symbols["squared"]


class Constant(float):
    """A float carrying a name, unit and reference.

    Behaves as a plain number, so it multiplies directly into a Measurement.
    """

    name: str
    unit: Unit
    ref: str

    def __new__(cls, name: str, value: float, unit: Unit, ref: str) -> "Constant":
        obj = super().__new__(cls, value)
        obj.name = name
        obj.unit = unit
        obj.ref = ref
        return obj

    @property
    def value(self) -> float:
        return float(self)

    def __repr__(self) -> str:
        return f"Constant({self.name}={float(self)!r} {self.unit}, ref='{self.ref}')"

# Exact (SI 2019 defining constants)
pi = Constant("pi", 3.141_592_653_589_793, dimensionless, "SI 2019")  # pi [dimensionless]
c = Constant("c", 299_792_458.0, metre / second, "SI 2019")
h = Constant("h", 6.626_070_15e-34, joule * second, "SI 2019")
hbar = Constant("hbar", h / (2 * pi), joule * second, "SI 2019")
e = Constant("e", 1.602_176_634e-19, coulomb, "SI 2019")
kb = Constant("kb", 1.380_649e-23, joule / kelvin, "SI 2019")
Na = Constant("Na", 6.022_140_76e23, dimensionless / mole, "SI 2019")
R = Constant("R", kb * Na, joule / (mole * kelvin), "SI 2019")
F = Constant("F", e * Na, coulomb / mole, "SI 2019")
sigma = Constant(
    "sigma",
    2 * pi**5 * kb**4 / (15 * h**3 * c**2),
    watt / (metre**2 * kelvin**4),
    "SI 2019",
)

# Measured (CODATA 2018)
g = Constant("g", 9.80665, metre / second**2, "CODATA 2018")
G = Constant("G", 6.674_30e-11, metre**3 / (kilogram * second**2), "CODATA 2018")
eps0 = Constant("eps0", 8.854_187_8128e-12, farad / metre, "CODATA 2018")
mu0 = Constant("mu0", 1.256_637_062_12e-6, newton / ampere**2, "CODATA 2018")
me = Constant("me", 9.109_383_7015e-31, kilogram, "CODATA 2018")
mp = Constant("mp", 1.672_621_923_69e-27, kilogram, "CODATA 2018")
mn = Constant("mn", 1.674_927_498_04e-27, kilogram, "CODATA 2018")
amu = Constant("amu", 1.660_539_066_60e-27, kilogram, "CODATA 2018")
alpha = Constant("alpha", 7.297_352_5693e-3, dimensionless, "CODATA 2018")
rydberg = Constant("rydberg", 10_973_731.568_160, dimensionless / metre, "CODATA 2018")
bohr_radius = Constant("bohr_radius", 5.291_772_109_03e-11, metre, "CODATA 2018")
muB = Constant("muB", 9.274_010_0783e-24, joule / tesla, "CODATA 2018")

# Conversions
ev = Constant("ev", float(e), joule, "SI 2019")
atm = Constant("atm", 101_325.0, pascal, "CODATA 2018")
zero_celsius = Constant("zero_celsius", 273.15, kelvin, "CODATA 2018")

__all__ = [
    "alpha",
    "amu",
    "atm",
    "bohr_radius",
    "c",
    "e",
    "eps0",
    "ev",
    "F",
    "g",
    "G",
    "h",
    "hbar",
    "kb",
    "me",
    "mn",
    "mp",
    "mu0",
    "muB",
    "Na",
    "pi",
    "R",
    "rydberg",
    "sigma",
    "zero_celsius",
]

if __name__ == "__main__":
    for const in __all__:
        print(f"{const} = {globals()[const]}")