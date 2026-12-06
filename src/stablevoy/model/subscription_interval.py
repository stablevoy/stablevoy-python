from typing import Final


class SubscriptionInterval:
    """The unit of a billing interval; interval_count says how many of them make one period."""

    DAY: Final = "day"
    WEEK: Final = "week"
    MONTH: Final = "month"
    YEAR: Final = "year"

    ALL: Final = (DAY, WEEK, MONTH, YEAR)
