from radiotelescope.models.radioModels import ScienceGoal, ScienceGoals

# Definição dos objetivos das observações
goals = [
    ScienceGoal(id=1, group=1, name="BEAM_01_SKY"),
    ScienceGoal(
        id=2,
        group=1,
        name="BEAM_01_COLD",
        mode=1,
        device="CalUnit",
        duration="15 min",
    ),
    ScienceGoal(
        id=3,
        group=1,
        name="BEAM_01_WARM",
        mode=2,
        device="CalUnit",
        duration="15 min",
    ),
    ScienceGoal(
        id=4,
        group=1,
        name="BEAM_01_HOT",
        mode=3,
        device="CalUnit",
        duration="15 min",
    ),
    ScienceGoal(id=5, group=1, name="BEAM_02_SKY", beam=2, device="usrp_02"),
    ScienceGoal(id=6, group=2, name="BEAM_02_CALLISTO", beam=2, mode=59, device="Callisto", frequency_range=[900, 1300], device_config={"sample_rate": 400, "band_fraction": 1}),
    ScienceGoal(
        id=7, group=1, name="BEAM_01_SKY_HI", frequency_range=[1410, 1430]
    ),
    ScienceGoal(
        id=8,
        group=1,
        name="BEAM_01_COLD_HI",
        frequency_range=[1410, 1430],
        mode=1,
        device="CalUnit",
        duration="15 min",
    ),
    ScienceGoal(
        id=9,
        group=1,
        name="BEAM_01_WARM_HI",
        frequency_range=[1410, 1430],
        mode=2,
        device="CalUnit",
        duration="15 min",
    ),
    ScienceGoal(
        id=10,
        group=1,
        name="BEAM_01_HOT_HI",
        frequency_range=[1410, 1430],
        mode=3,
        device="CalUnit",
        duration="15 min",
    ),
    ScienceGoal(
        id=11,
        group=1,
        name="BEAM_02_SKY_HI",
        frequency_range=[1410, 1430],
        mode=59,
        device="usrp_02",
        duration="15 min",
    ),
]

import json
from pathlib import Path

path = str(Path("../../data/settings/Observation_01_2024/science_goals.json").resolve())
with open(path, "w")as f:
    json.dump(Goals.model_dump(mode="json"), f, indent=4)
with open(path)as f:
    data = json.load(f)
ScienceGoals.from_list(data["goals"])
