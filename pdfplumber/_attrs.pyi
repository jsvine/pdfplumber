from typing import Any, Callable, Dict, Set

def collect(
    fields: Dict[str, Any], allowed: Set[str], resolve: Callable[[Any], Any], /
) -> Dict[str, Any]: ...
