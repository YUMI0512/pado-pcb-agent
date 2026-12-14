"""Offline negative cases inject model proposals. No EDA or model is invoked."""
from pathlib import Path
import runpy
import unittest

api = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'outputs/pado.py'))
WIDTH, EDGE = api['WIDTH'], api['EDGE']


def parse(request, line='', edge='', **extra):
    return api['validate'](request, {'status': 'ready', WIDTH: line, EDGE: edge, **extra})


class PlannerTests(unittest.TestCase):
    def test_metric_and_order(self):
        rules = parse('铜到板边至少０.５０８毫米，线宽 8 MIL', '线宽 8 MIL', '铜到板边至少０.５０８毫米')
        self.assertEqual([r['type'] for r in rules], [WIDTH, EDGE])
        self.assertAlmostEqual(rules[1]['thresholdMil'], 20)
        self.assertEqual(parse('线宽0.1524mm', '线宽0.1524mm')[0]['thresholdMil'], 6)
        self.assertEqual(parse('板框间距 25 密耳', edge='板框间距 25 密耳')[0]['thresholdMil'], 25)

    def test_missing_or_invalid_units(self):
        for value in ['8', '-8mil', '0 mil', '8milx', '0.001 mil', '8 mm2', '1e9 mm']:
            text = '线宽 ' + value
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse(text, text)

    def test_model_cannot_invent_or_drop_constraints(self):
        text = '走线 8 mil，铜到板边 20 mil'
        for line, edge in [('走线 8 mil', ''), ('走线 9 mil', '铜到板边 20 mil'),
                           ('铜到板边 20 mil', '走线 8 mil')]:
            with self.assertRaises(ValueError):
                parse(text, line, edge)
        with self.assertRaises(ValueError):
            parse('线宽 8 mil', '线宽 8 mil', command='save')
        for text in ['线宽不超过 8 mil', '线宽大于 8 mil', '线宽 8 mil 或 10 mil']:
            with self.assertRaises(ValueError):
                parse(text, text)

    def test_shared_units_and_duplicate_values(self):
        with self.assertRaises(ValueError):
            parse('走线和板边间距均为 10 mil', '走线和板边间距均为 10 mil', '板边间距均为 10 mil')
        self.assertEqual(len(parse('线宽8mil，铜到板边8mil', '线宽8mil', '铜到板边8mil')), 2)


if __name__ == '__main__':
    unittest.main()
