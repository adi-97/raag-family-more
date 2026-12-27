from typing import Annotated

from pydantic import StringConstraints


def trimmed(max_length: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)]
