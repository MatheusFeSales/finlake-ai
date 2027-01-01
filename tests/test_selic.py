import unittest

from datetime import date
from unittest.mock import ANY, call, patch

from finlake_ai.ingestion import selic


class TestSelic(unittest.TestCase):

    def test_single_day_fetches_and_writes_once(self):
        """Ensure a single-day request fetches and writes exactly once."""

        day = date(2024, 1, 1)

        rows = [
            {"data": "01/01/2024", "valor": "11.75"}
        ]

        with (
            patch.object(
                selic,
                "fetch_sgs_series",
                return_value=rows,
            ) as fetch,

            patch.object(
                selic,
                "write_sgs_batch",
                autospec=True,
            ) as write,
        ):

            total = selic.run(day, day)

        self.assertEqual(total, 1)

        fetch.assert_called_once_with(
            ANY, 432, day, day
        )

        write.assert_called_once_with(
            records=rows,
            series_id=432,
            start=day,
            end=day,
        )

    def test_year_boundary_splits_the_requested_range(self):
        """Ensure requests crossing years are split into yearly batches."""

        start = date(2023, 12, 30)
        end = date(2024, 1, 2)

        december = [
            {"data": "30/12/2023", "valor": "11.75"},
            {"data": "31/12/2023", "valor": "11.75"},
        ]

        january = [
            {"data": "01/01/2024", "valor": "11.75"},
            {"data": "02/01/2024", "valor": "11.75"},
        ]

        with (
            patch.object(
                selic,
                "fetch_sgs_series",
            ) as fetch,

            patch.object(
                selic,
                "write_sgs_batch",
                autospec=True,
            ) as write,
        ):

            fetch.side_effect = [december, january]

            total = selic.run(start, end)

        self.assertEqual(total, 4)

        self.assertEqual(
            fetch.call_args_list,
            [
                call(ANY, 432, start, date(2023, 12, 31)),
                call(ANY, 432, date(2024, 1, 1), end),
            ],
        )

        self.assertEqual(write.call_count, 2)

        write.assert_has_calls(
            [
                call(
                    records=december,
                    series_id=432,
                    start=start,
                    end=date(2023, 12, 31),
                ),
                call(
                    records=january,
                    series_id=432,
                    start=date(2024, 1, 1),
                    end=end,
                ),
            ]
        )

    def test_incomplete_batch_is_never_written(self):
        """Ensure incomplete batches are rejected before storage."""

        rows = [
            {"data": "01/01/2024", "valor": "11.75"}
        ]

        with (
            patch.object(
                selic,
                "fetch_sgs_series",
                return_value=rows,
            ),

            patch.object(
                selic,
                "write_sgs_batch",
            ) as write,
        ):

            with self.assertRaisesRegex(
                ValueError,
                "Incomplete SELIC batch",
            ):

                selic.run(
                    date(2024, 1, 1),
                    date(2024, 1, 2),
                )

        write.assert_not_called()


if __name__ == "__main__":
    unittest.main()