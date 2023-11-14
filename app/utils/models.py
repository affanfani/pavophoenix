from typing import Optional


def validate_fee_types(
    fees: Optional[list] = None, level: Optional[str] = "application"
) -> list:
    if fees is None:
        return []
    assert level in ["application", "policy"]
    fee_types = [fee.type for fee in fees]
    if len(set(fee_types)) == len(fee_types):
        return fees
    raise ValueError(f"each {level}-level fee type can be used only once per {level}")
