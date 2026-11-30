# SPDX-License-Identifier: GPL-3.0-or-later
import unittest

from wff2asteroid import expr


def js(text):
    return expr.javascript(expr.parse(text), lambda name: f"<{name}>")


class Expressions(unittest.TestCase):
    def test_precedence(self):
        self.assertEqual(js("1 + 2 * 3"), "1 + (2 * 3)")
        self.assertEqual(js("(1 + 2) * 3"), "(1 + 2) * 3")
        self.assertEqual(js("8 - 3 - 2"), "(8 - 3) - 2")
        self.assertEqual(js("1 < 2 == 3 > 2"), "(1 < 2) == (3 > 2)")
        self.assertEqual(js("[A] || [B] && ![C]"), "<A> || (<B> && (!<C>))")
        self.assertEqual(js("[A] & 1 == 1"), "<A> & (1 == 1)")

    def test_choice_is_right_associative(self):
        self.assertEqual(js("[A] ? 1 : [B] ? 2 : 3"), "<A> ? 1 : (<B> ? 2 : 3)")

    def test_unary(self):
        self.assertEqual(js("1 - -2"), "1 - (-2)")
        self.assertEqual(js("~[A] % 2"), "(~<A>) % 2")
        self.assertEqual(js("!([A] == 1)"), "!(<A> == 1)")

    def test_literals(self):
        self.assertEqual(js('[CONFIGURATION.x] == "12h"'), '<CONFIGURATION.x> == "12h"')
        self.assertEqual(js("1.50 + .5"), "1.5 + 0.5")
        self.assertEqual(js("'a\"b'"), '"a\\"b"')

    def test_functions(self):
        self.assertEqual(js("clamp([A] / 2, 0, 1)"), "Wff.clamp(<A> / 2, 0, 1)")
        self.assertEqual(js("sqrt(4)"), "Math.sqrt(4)")

    def test_wrong(self):
        for text in ("", "1 +", "foo(1)", "clamp(1)", "bare", "(1", "1 2", "[A", "1 ? 2", "a.b", "alert(1)", "1; 2", "`x`", "x = 1"):
            with self.subTest(text), self.assertRaises(expr.ExpressionError):
                expr.parse(text)


if __name__ == "__main__":
    unittest.main()
