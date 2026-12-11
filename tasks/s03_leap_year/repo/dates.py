def is_leap_year(year):
    if year % 4 != 0:
        return False
    if year % 100 == 0:
        return False
    return True


def days_in_february(year):
    return 29 if is_leap_year(year) else 28
