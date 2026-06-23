import logging
from typing import ClassVar

import numpy as np
import pandas as pd

from _archive._arquive.radiotelescope.models.radioModels import ScienceGoals

logger = logging.getLogger(__name__)


########################################################
class ObservationFactory:
    _dtypes: ClassVar = {
        "beam": "int64",
        "id": "int64",
        "group": "int64",
        "freq": "float64",
        "device": "O",
        "mode": "float",
        "period": "timedelta64[s]",
        "n_repeat": "int64",
        "repeat": "O",
        "time": "datetime64[s]",
        "duration": "timedelta64[s]",
        "name": "O",
        "n_int": "int64",
        "repeat_0": "O",
        "repeat_1": "O",
        "order": "int64",
    }
    _levels: ClassVar = [
        "group",
        "beam",
        "id",
        "order",
        "freq",
        "mode",
        "device",
    ]

    def __init__(self, runner=None, config=None):
        self.runner = runner
        self.config = config
        self.goals_df = None

    def _set_types(self, df, dtypes=None):
        if dtypes is None:
            dtypes = ObservationFactory._dtypes
        for col, dtype in dtypes.items():
            if col in df.columns:
                df[col] = df[col].astype(dtype)
        return df

    def handle_science_task(self, task):
        """Decompose and schedule dependent system tasks for a science task."""
        system_tasks = self.create_system_tasks(task)

        # Submit system tasks with dependencies
        for system_task in system_tasks:
            self.runner.scheduler.submit(system_task)

    def read_goals(self, goals=None, file=None):
        """Read science goals from a file or DataFrame."""
        goals_df = []
        if file:
            goals_df.append(ScienceGoals.from_json(file).to_dataframe())
        if isinstance(goals, pd.DataFrame):
            goals_df.append(ScienceGoals.from_dataframe(goals).to_dataframe())
        if isinstance(goals, list):
            goals_df.append(ScienceGoals.from_list(goals).to_dataframe())
        if isinstance(goals, ScienceGoals):
            goals_df.append(goals.to_dataframe())
        self.goals_df = pd.concat(goals_df)
        return self

    def set_bands(self, goals_df=None):
        if goals_df is None:
            goals_df = self.goals_df
        _df = goals_df.loc[
            :,
            [
                "device_config_sample_rate",
                "frequency_range",
                "device_config_band_fraction",
            ],
        ]
        cols_0 = _df.columns.to_list()
        __df = utils.expand_df(_df)
        __df.columns = [*cols_0, "f_min", "f_max"]
        __df = __df.rename(
            columns={
                "device_config_sample_rate": "rate",
                "device_config_band_fraction": "fraction",
            }
        )
        __df["intervals"] = __df.apply(
            lambda _df: pd.interval_range(
                start=_df.f_min, end=_df.f_max, freq=(_df.rate * _df.fraction)
            ),
            axis=1,
        )
        __df["n_int"] = __df.intervals.apply(lambda x: len(x) + 1)
        __df["freq"] = __df.intervals.apply(lambda x: x.mid.values)

        self.bands_df = (
            pd.DataFrame(
                __df.intervals.explode()
                .drop_duplicates()
                .sort_values()
                .reset_index(drop=True)
            )
            .reset_index()
            .set_index("index")
            .rename_axis("band_id")
        )

        _df = goals_df.merge(
            __df.drop(columns=["rate", "fraction", "intervals"]).reset_index(drop=True),
            left_index=True,
            right_index=True,
        )

        cols = [
            "beam",
            "group",
            "id",
            "freq",
            "device",
            "mode",
            "period",
            "n_repeat",
            "repeat",
            "time",
            "duration",
            "name",
            "n_int",
        ]
        _df = _df[cols]
        return _df

    def set_delays(self, df, delay="2 min"):
        cols = [
            "beam",
            "group",
            "id",
            "freq",
            "device",
            "mode",
            "period",
            "n_repeat",
            "repeat",
            "time",
            "duration",
            "name",
            "n_int",
        ]
        df = df.sort_values(["beam", "freq", "device", "mode", "name"]).reset_index(
            drop=True
        )
        df = df.loc[df.index.repeat(2)].reset_index(drop=True)
        df.loc[0::2, "name"] = "RECONFIGURE_START"
        df.loc[0::2, "duration"] = delay
        df.loc[0::2, "mode"] = -0.1 + (df.loc[0::2, "mode"]).fillna(0)
        # remove the last one
        if len(df) % 2 == 1:
            df = df.iloc[:-1]
        df = df.reset_index(drop=True)
        df["order"] = df.groupby(["group", "beam", "freq"]).cumcount()
        return df

    def _set_schedule(self, _start):
        # FALTA
        ## Consertando durações com grupos
        data = self.goals_df
        data = data[data["device"] != "Callisto"]

        grouped_01 = data.groupby(["beam"])

        for beam, group1 in grouped_01:
            group1 = group1.sort_values("time")
            grouped_02 = group1.groupby("freq")
            for freq, group2 in grouped_02:
                duration = (
                    group2.period / grouped_02.ngroups - group2.duration.sum()
                ) / group2[group2.duration.isna()].shape[0]
                group2.loc[:, "duration"] = group2.loc[:, "duration"].fillna(duration)
                group1.loc[group2.index, "duration"] = group2["duration"]
            group1 = group1.sort_values(["freq", "mode"])
            time = group1.duration.cumsum().shift().fillna(pd.Timedelta(0))
            group1.loc[:, "time"] = _start + time
            data.loc[group1.index, ["time", "duration"]] = group1[["time", "duration"]]

        filtered_data = data[data["mode"] == 59]
        grouped = filtered_data.groupby(["beam"])[["freq", "time", "duration"]]

        beam_1 = grouped.get_group(1)
        beam_2 = grouped.get_group(2)
        # Separar os grupos beam 1 e beam 2
        for (freq, b1), (freq, b2) in zip(
            beam_1.groupby("freq"), beam_2.groupby("freq"), strict=False
        ):
            b2["time"] = b1["time"].values
            b2["duration"] = b1["duration"].values
            beam_2.loc[b2.index, ["time", "duration"]] = b2[["time", "duration"]]

        # Atualizar o DataFrame original
        data.update(beam_2)
        data.loc[data.name == "RECONFIGURE_START", "duration"] = pd.Timedelta("2 min")

        data = data[
            [
                "beam",
                "freq",
                "mode",
                "device",
                "name",
                "time",
                "duration",
                "duration",
                "n_repeat",
                "period",
            ]
        ].sort_values("time")
        return data

    def repetitions(self, df):
        inc = (
            np.outer(np.arange(df.n_repeat.max()), np.ones(df.shape[0])).ravel()
            * df.period.max()
        )

        shuffled_times = []
        times_vec = []
        for beam in df.beam.unique():
            _df = df[df.beam == beam]
            times = _df.time.values
            n_repeat = _df.n_repeat.max()
            for ii in np.arange(n_repeat):
                t = np.roll(times, ii * _df.groupby("freq").time.count())
                times_vec.append(t)
            T_vec = np.concatenate(times_vec).ravel()
        shuffled_times.append(T_vec)

        TIMES = np.concatenate(shuffled_times) + inc
        sched = pd.concat(
            [df] * df.n_repeat.max(), ignore_index=True, axis=0
        ).reset_index(drop=True)
        sched["time"] = TIMES
        try:
            sched["N"] = ((sched.time - sched.time.min()) / sched.period).astype(int)
        except:
            sched["N"] = 0
        return sched

    def process_goals(self, goals=None, file=None, _start=None):
        """Read and process science goals."""
        self.read_goals(goals=goals, file=file)
        self.goals_df = self.set_bands(self.goals_df)
        self.goals_df = utils.expand_df(self.goals_df.explode("freq")).reset_index(
            drop=True
        )
        self.goals_df = self.set_delays(self.goals_df)
        self.goals_df = self._set_types(self.goals_df)
        self.goals_df = self._set_schedule(_start)
        self.goals_df = self.repetitions(self.goals_df)
        return self


class Observation:
    devices = None

    def __init__(self, runner=None, config=None, goals=None, deviceConfig=None):
        self.runner = runner
        self.config = config
        self.goals_df = goals.to_dataframe()
        self.devices = self.connet_devices()

    def connect_devices(self):
        device_list = self.goals_df.device.unique()
        Observation.devices = [DeviceFactory(device) for device in device_list]
        self.deviceConfig = {
            name: {"host": hosts.device.name, "config": host.device}
            for host in hosts
            for name, deviceConfig in zip(hosts.devices, device_list, strict=False)
            if host.device.name == name
        }
        self.goals_df["device_target"] = self.goals_df.device.apply(
            lambda x: deviceConfig[x]["host"]
        )
        self.goals_df["device_conn"] = self.goals_df.device.apply(
            lambda x: deviceConfig[x]["config"].Protocol
        )
        for device in Observation.devices:
            device.connect()

    def read_goals(self, goals=None, file=None):
        """Read science goals from a file or DataFrame."""
        goals_df = []
        if file:
            goals_df.append(ScienceGoals.from_json(file).to_dataframe())
        if isinstance(goals, pd.DataFrame):
            goals_df.append(ScienceGoals.from_dataframe(goals).to_dataframe())
        if isinstance(goals, list):
            goals_df.append(ScienceGoals.from_list(goals).to_dataframe())
        if isinstance(goals, ScienceGoals):
            goals_df.append(goals.to_dataframe())
        self.goals_df = pd.concat(goals_df)
        return self

    def setup(self):
        # Prepara lista de tarefas para devices
        # dispositivo ligado liga flag
        # para device
        # configura device
        # Cria tarefas para devices
        # Cria tarefas para pipeline
        # Cria tarefas para scheduler
        pass

    def set_task_type(host, target, protocol):

        if host == target:
            task = "DAEMON_PROCESS"
        elif protocol == "SSH":
            task = "SSH"
        elif protocol == "SERIAL":
            task = "CALLABLE" if host == target else "TCP_SERIAL"
        return task

    def taskFactory(self):
        # System tasks
        astrotasks = self.goals_df[
            [
                "beam",
                "freq",
                "device",
                "mode",
                "time",
                "duration",
                "n_repeat",
                "period",
                "name",
            ]
        ].copy()
        timestamp = get_timestampUTC()

        tasks = self.goals_df.copy()
        tasks["sched"] = tasks.timestamp
        tasks["delay"] = 0
        tasks["type"] = tasks.apply(
            lambda x: Observation.set_task_type(x.host, x.target, x.protocol), axis=1
        )
        tasks["ctx"] = "RADIO"

        tasks["host"] = tasks.host.apply(lambda x: self.self.deviceConfig[x]["host"])
        tasks["target"] = tasks.hosts.apply(
            lambda x: (
                self.localhost if x == "localhost" else self.deviceConfig[x]["host"]
            )
        )

        tasks["device"] = tasks.device.apply(
            lambda x: self.deviceConfig[x]["config"].device
        )
        tasks["Protocol"] = tasks.device.apply(lambda x: self.deviceConfig[x].protocol)
        commands = [
            Observation.devices["device"].run(
                params=[mode, freq, sample_rate, pipeline], config=protocol, dummy=True
            )
            for device in Observation.devices
        ]
        commands_df = self.list2df(commands)
        tasks["commands"] = commands_df.commands
        tasks["args"] = commands_df.args
        tasks["kwargs"] = commands_df.kwargs
        tasks["dependencies"] = commands_df.dependencies

        return self.tasks

    def submit(self):
        self.register()
        self.runner.scheduler.submit(self.tasks)
        # roda pipeline
        # desliga device
        # Registra dados
        # responde a queries
        # prepara lista de tasks para runner
        # Roda as tasks
        pass

    def stop(self):
        # desliga devices
        # responde a queries
        # registra dados
        pass

    def listen(self):
        # responde a queries
        pass
