import pandas as pd

from queries import fill_gaps


def test_windows_without_trips_become_zero():
    start = pd.Timestamp("2023-01-10 07:00")
    minutes = lambda n: pd.Timedelta(minutes=n)
    history = pd.DataFrame(
        {
            "window_start": [start + minutes(10), start],
            "window_end": [start + minutes(20), start + minutes(10)],
            "trips": [4, 2],
        }
    )

    filled = fill_gaps(history, until=start + minutes(15))

    assert filled.trips.tolist() == [2, 0, 4, 0]
    assert filled.window_end.iloc[-1] == start + minutes(25)
