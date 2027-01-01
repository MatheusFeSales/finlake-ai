import json
import unittest

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from finlake_ai.storage.bronze import (
    batch_path,
    write_sgs_batch,
)


class TestBronze(unittest.TestCase):

    def test_batch_path(self):

        result = batch_path(
            root=Path("data/bronze"),
            series_id=432,
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
        )

        expected = Path(
            "data/bronze/bcb/sgs/"
            "series_id=432/year=2024/"
            "2024-01-01_2024-12-31.json"
        )

        self.assertEqual(result, expected)

    def test_write_sgs_batch_is_idempotent(self):
        records = [
            {"data": "01/01/2024", "valor": "11.75"}
        ]

        start = date(2024, 1, 1)
        end = date(2024, 1, 1)

        with TemporaryDirectory() as temp_dir:

            root = Path(temp_dir)

            first = write_sgs_batch(
                records,
                432,
                start,
                end,
                root=root,
            )

            original = first.read_bytes()

            second = write_sgs_batch(
                records, 432, start, end, root=root
            )

            self.assertEqual(first, second)

            self.assertEqual(
                original,
                second.read_bytes(),
            )

            self.assertEqual(
                json.loads(original)["records"],
                records,
            )

            self.assertEqual(
                len(list(root.rglob("*.json"))),
                1,
            )