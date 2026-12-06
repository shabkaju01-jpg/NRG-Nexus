import math
from collections.abc import Sequence

from ..config import DIMENSION
from ..exceptions import ErrorCode, IndexingError

NORM_TOLERANCE = 0.001


def validate_embedding(values: Sequence[float]) -> tuple[float, ...]:
    vector = tuple(float(value) for value in values)
    if (
        len(vector) != DIMENSION
        or not all(math.isfinite(value) for value in vector)
        or abs(math.hypot(*vector) - 1.0) > NORM_TOLERANCE
    ):
        raise IndexingError(ErrorCode.INVALID_EMBEDDING)
    return vector
