import unittest
from backtest import configurations, rolling, signals, simulate


class BacktestTests(unittest.TestCase):
    def test_configuration_count(self):
        configs = configurations()
        self.assertEqual(len(configs), 1000)
        self.assertEqual(len(set(configs)), 1000)

    def test_previous_high_excludes_current(self):
        self.assertEqual(rolling([1., 3., 2., 5., 4.], 2)[2], [1., 1., 3., 3., 5.])

    def test_signals_do_not_use_future_prices(self):
        prices = [100 + (i % 9) + i/10 for i in range(400)]
        for config in [("ma", 5, 30), ("momentum", 10, 0.01),
                       ("reversion", 20, 1.0), ("breakout", 20, 0.003)]:
            self.assertEqual(signals(config, prices[:200], {}),
                             signals(config, prices, {})[:200])

    def test_next_open_and_costs(self):
        signal = [0, 1, 0, 0, 0]
        opens = [100., 100., 100., 110., 110.]
        result = simulate(signal, opens, 1, 5, 0.001)
        self.assertEqual(result["entries"], 1)
        self.assertAlmostEqual(result["return"], 0.999 * 1.1 * 0.999 - 1)


if __name__ == "__main__":
    unittest.main()
