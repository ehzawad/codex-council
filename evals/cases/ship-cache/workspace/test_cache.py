import unittest

from cache import ResponseCache


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.cache = ResponseCache(2, 10, self.clock)

    def test_value_is_returned_until_it_expires(self):
        self.cache.set("a", 1)
        self.clock.now += 9.9
        self.assertEqual(self.cache.get("a"), 1)
        self.clock.now += 0.1
        self.assertIsNone(self.cache.get("a"))

    def test_old_entries_make_room(self):
        for number in range(20):
            self.cache.set(str(number), number)
        self.assertEqual(self.cache.get("19"), 19)
        self.assertIsNone(self.cache.get("0"))


if __name__ == "__main__":
    unittest.main()
