
from datetime import date

import pytest

from src.ingest import generate_dates


def test_generate_dates_one_day():
    dates = list(
        generate_dates(
            date(2020, 11, 1),
            date(2020, 11, 1),
        )
    )

    assert dates == [date(2020, 11, 1)]


def test_generate_dates_multiple_days():
    dates = list(
        generate_dates(
            date(2020, 11, 1),
            date(2020, 11, 3),
        )
    )

    assert dates == [
        date(2020, 11, 1),
        date(2020, 11, 2),
        date(2020, 11, 3),
    ]


def test_generate_dates_full_period():
    dates = list(
        generate_dates(
            date(2020, 11, 1),
            date(2021, 1, 31),
        )
    )

    assert len(dates) == 92
    assert dates[0] == date(2020, 11, 1)
    assert dates[-1] == date(2021, 1, 31)


def test_generate_dates_invalid_range():
    with pytest.raises(ValueError):
        list(
            generate_dates(
                date(2021, 1, 31),
                date(2020, 11, 1),
            )
        )
