"""Overall SEO score = weighted average of the five metric scores. Weights live in config.WEIGHTS."""
from app import config


def overall_score(metrics: dict, weights: dict = config.WEIGHTS) -> float:
    total_weight = sum(weights.values())
    weighted = sum(metrics[name]["score"] * weight for name, weight in weights.items())
    return round(weighted / total_weight, 1)
