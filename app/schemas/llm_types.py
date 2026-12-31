from typing import Annotated, Any

from pydantic import BeforeValidator


def _none_to_list(value: Any) -> Any:
    return [] if value is None else value


def _none_to_str(value: Any) -> Any:
    return "" if value is None else value


# LLM replies (and older database rows) use null for "nothing here".
StrList = Annotated[list[str], BeforeValidator(_none_to_list)]
StrOrEmpty = Annotated[str, BeforeValidator(_none_to_str)]
NoneToList = BeforeValidator(_none_to_list)
