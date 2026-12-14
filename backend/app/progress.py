def progress_percent(override, total: int, completed: int) -> float:
    if override is not None:
        return float(override)
    if total <= 0:
        return 0.0
    return round(100.0 * completed / total, 1)
