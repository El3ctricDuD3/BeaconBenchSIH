"""Opt-in wall-clock stage measurements; never part of the scoring log."""

import time

import numpy as np


class FrameProfile:
    def __init__(self):
        self.samples = {}

    def record(self, stage, started):
        self.samples.setdefault(stage, []).append(time.perf_counter() - started)

    def summary(self):
        return {
            stage: {
                "calls": len(values),
                "total_ms": sum(values) * 1000,
                "mean_ms": float(np.mean(values)) * 1000,
                "p95_ms": float(np.percentile(values, 95)) * 1000,
            }
            for stage, values in self.samples.items() if values
        }
