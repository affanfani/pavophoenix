def validate_phone(
    phone: Optional[str], type: Optional[str] = "phone"
) -> Optional[str]:
    if phone is None:
        return phone

    m = re_phone.match(phone)
    if m is None:
        # e.g. type can also be "fax"
        raise ValueError(
            f"{type} # {phone} must have 10 digits in groups of 3, 4, and 4, respectively, and cannot start with a zero or one"
        )

    # this is a standard, legible format for US phone numbers
    return "({0}) {1}-{2}".format(*m.groups())


# TODO currently phone validation is US-only
# US area codes cannot start with 0 or 1 (https://en.wikipedia.org/wiki/Category:Area_codes_in_the_United_States)
# this takes any format at all: parens, dashes, periods, spaces.
# it only has to have 10 digits grouped as 3-3-4.
re_phone = re.compile(r".*([2-9]\d{2}).*(\d{3}).*(\d{4})")
