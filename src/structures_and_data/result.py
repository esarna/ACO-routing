from dataclasses import dataclass



@dataclass
class RouteResult:
    path: list | None
    cost: float
    time: float
    history: list | None


