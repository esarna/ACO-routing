"""Runs ACO (main from src/algorithms/aco/__main__.py).

    python run_aco.py Geant2010 0 20
    python run_aco.py Geant2010 0 20 --ants 30 --iterations 100 --seed 1
    python run_aco.py --help
"""
from src.algorithms.aco.__main__ import main

if __name__ == "__main__":
    main()
