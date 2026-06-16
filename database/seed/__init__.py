"""
database/seed/__init__.py — expose run_seed for use by main.py lifespan.
run_seed() (no-arg) is the public API that main.py calls on startup.
"""
from database.seed.seed_all import run_all_seeds as run_seed  # noqa: F401

__all__ = ["run_seed"]
