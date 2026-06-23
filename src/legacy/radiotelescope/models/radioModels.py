import json
from datetime import datetime
from typing import Any

import pandas as pd
from pydantic import BaseModel

#import radiotelescope

class ScienceGoal(BaseModel):
    id: int|None = None
    group: int|None = None
    name: str|None = None
    description: str|None = None
    beam: int|None = 1
    device: str|None = "usrp_01"
    device_config: dict[Any, Any]|None = {"sample_rate": 25, "band_fraction": 0.8}
    pipeline: dict[Any, Any] = {"GNURadio": "gr_flow_Uirapuru_2024"}
    frequency_range: list[float, float] = [1150, 1300]
    mode: float|None = 59
    time: datetime|None = None
    duration: str|None = None
    period: str|None = "1 Day"
    repeat: list[str]|None = ["cycle", "sync_freq"] # "once", "fixed", "cycle", "shuffle"
    n_repeat: int|None = 10

class ScienceGoals(BaseModel):
    goals: list[ScienceGoal]

    @classmethod
    def from_list(cls, goals_list: list[ScienceGoal]):
        return cls(goals=goals_list)

    @classmethod
    def from_json(cls, file_path: str):
        with open(file_path) as file:
            data = json.load(file)
        goals_list = [ScienceGoal(**item) for item in data]
        return cls(goals=goals_list)

    @classmethod
    def from_dataframe(cls, df: pd.DataFrame):
        goals_list = [ScienceGoal(**row) for index, row in df.iterrows()]
        return cls(goals=goals_list)

    def to_dataframe(self):
        def flatten_dict(d, parent_key='', sep='_'):
            items = []
            for k, v in d.items():
                new_key = f"{parent_key}{sep}{k}" if parent_key else k
                if isinstance(v, dict):
                    items.extend(flatten_dict(v, new_key, sep=sep).items())
                else:
                    items.append((new_key, v))
            return dict(items)

        flattened_goals = [flatten_dict(goal.dict()) for goal in self.goals]
        return pd.DataFrame(flattened_goals)


