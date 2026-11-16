import contextlib
import io
import unittest

from labplotlib import print_symbols, search, symbols


class SymbolTests(unittest.TestCase):
    def test_search_returns_matching_symbols(self):
        result = search("fraction_one")

        self.assertIn("fraction_one_half_1_2", result)
        self.assertNotIn("set_union", result)

    def test_symbol_mappings_are_read_only(self):
        with self.assertRaises(TypeError):
            symbols["new_symbol"] = "x"

    def test_search_is_case_insensitive(self):
        self.assertEqual(dict(search("DELTA")), dict(search("delta")))
        self.assertTrue(search("DELTA"))

    def test_print_symbols_handles_multichar_and_astral(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            print_symbols(search("degree_celsius"))
            print_symbols(search("set_universal"))

        output = buffer.getvalue()
        self.assertIn("\\u00b0 \\u0043", output)
        self.assertIn("\\U0001d54c", output)

    def test_renamed_symbols(self):
        self.assertIn("pm", symbols)
        self.assertNotIn("+/-", symbols)
        self.assertEqual(symbols["approximately_equal_to"], "≈")

    def test_planetary_symbols(self):
        expected = {
            "planet_sun": "☉",
            "planet_mercury": "☿",
            "planet_venus": "♀",
            "planet_earth": "♁",
            "planet_mars": "♂",
            "planet_jupiter": "♃",
            "planet_saturn": "♄",
            "planet_uranus": "♅",
            "planet_neptune": "♆",
            "planet_pluto": "♇",
        }

        for name, value in expected.items():
            with self.subTest(name=name):
                self.assertEqual(symbols[name], value)

        self.assertEqual(dict(search("planet_")), expected)

    def test_greek_letters(self):
        expected = {
            "greek_alpha": "α",
            "greek_beta": "β",
            "greek_gamma": "γ",
            "greek_delta": "δ",
            "greek_epsilon": "ε",
            "greek_zeta": "ζ",
            "greek_eta": "η",
            "greek_theta": "θ",
            "greek_iota": "ι",
            "greek_kappa": "κ",
            "greek_lambda": "λ",
            "greek_mu": "μ",
            "greek_nu": "ν",
            "greek_xi": "ξ",
            "greek_omicron": "ο",
            "greek_pi": "π",
            "greek_rho": "ρ",
            "greek_sigma": "σ",
            "greek_tau": "τ",
            "greek_upsilon": "υ",
            "greek_phi": "φ",
            "greek_chi": "χ",
            "greek_psi": "ψ",
            "greek_omega": "ω",
            "greek_capital_alpha": "Α",
            "greek_capital_beta": "Β",
            "greek_capital_gamma": "Γ",
            "greek_capital_delta": "Δ",
            "greek_capital_epsilon": "Ε",
            "greek_capital_zeta": "Ζ",
            "greek_capital_eta": "Η",
            "greek_capital_theta": "Θ",
            "greek_capital_iota": "Ι",
            "greek_capital_kappa": "Κ",
            "greek_capital_lambda": "Λ",
            "greek_capital_mu": "Μ",
            "greek_capital_nu": "Ν",
            "greek_capital_xi": "Ξ",
            "greek_capital_omicron": "Ο",
            "greek_capital_pi": "Π",
            "greek_capital_rho": "Ρ",
            "greek_capital_sigma": "Σ",
            "greek_capital_tau": "Τ",
            "greek_capital_upsilon": "Υ",
            "greek_capital_phi": "Φ",
            "greek_capital_chi": "Χ",
            "greek_capital_psi": "Ψ",
            "greek_capital_omega": "Ω",
            "greek_final_sigma": "ς",
        }

        for name, value in expected.items():
            with self.subTest(name=name):
                self.assertEqual(symbols[name], value)

        self.assertEqual(dict(search("greek_")), expected)


if __name__ == "__main__":
    unittest.main()
