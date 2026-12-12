"""Pure validation helpers shared by Step 3 ingestion tests."""
from decimal import Decimal


def coordinates_are_valid(latitude, longitude, normalized_latitude=None, normalized_longitude=None):
    if latitude is None or longitude is None:
        return False
    if not latitude.is_finite() or not longitude.is_finite():
        return False
    if not Decimal("-90") <= latitude <= Decimal("90"):
        return False
    if not Decimal("-180") <= longitude <= Decimal("180"):
        return False
    if latitude == 0 and longitude == 0:
        return False
    if normalized_latitude is not None and normalized_longitude is not None:
        if normalized_latitude == 0 and normalized_longitude == 0:
            return False
    return True


def sampling_rate_is_valid(sampling_rate):
    return sampling_rate is None or (sampling_rate.is_finite() and sampling_rate >= 0)
