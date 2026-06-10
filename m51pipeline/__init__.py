"""M51 pipeline — Half 1: deterministic linear masters.

Calibrate -> cosmetic -> register -> integrate -> resample -> super-luminance -> preview.
One correct output per stage, verified by metrics (see verify/). The config file
(config.toml) is the keystone: every path, param, and knob lives there.
"""
