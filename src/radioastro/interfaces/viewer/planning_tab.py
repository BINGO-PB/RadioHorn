"""Aba de Planejamento de Observação (Interface Panel)."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import holoviews as hv
import pandas as pd
import panel as pn
import yaml
from astropy.time import Time

from radioastro.domain.shared.value_objects.observatory import Observatory
from radioastro.domain.shared.value_objects.time_range import TimeRange
from radioastro.infrastructure.adapters.skyfield_adapter import SkyfieldProvider
from radioastro.interfaces.viewer.design_system import apply_plot_theme

# Inicializar extensões
pn.extension(sizing_mode="stretch_width")
hv.extension("bokeh")


class PlanningTab:
    """Aba de Planejamento para o dashboard Panel."""

    def __init__(self) -> None:
        self.provider = SkyfieldProvider()

        # 1. Componentes de Entrada (Widgets)
        self.observer_input = pn.widgets.TextInput(
            name="Observador", value="Raphael Ramos", placeholder="Seu nome"
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena/Corneta", value="Minihorn-01", placeholder="ID do hardware"
        )
        self.target_select = pn.widgets.Select(
            name="Alvo Astronômico",
            options=["Sun", "Moon", "Galactic Center", "Custom RA/Dec"],
            value="Sun",
        )
        self.custom_coords = pn.widgets.TextInput(
            name="Coordenadas Customizadas (RA:graus, DEC:graus)",
            value="ra:266.40, dec:-28.93",
            visible=False,
        )

        self.lat_input = pn.widgets.FloatInput(name="Latitude (graus)", value=-7.23)
        self.lon_input = pn.widgets.FloatInput(name="Longitude (graus)", value=-35.88)
        self.el_input = pn.widgets.FloatInput(name="Altitude (m)", value=550.0)

        # Datas e Horas (fuso de Brasília por padrão)
        local_tz = ZoneInfo("America/Recife")
        now_local = datetime.now(local_tz)
        self.start_date_picker = pn.widgets.DatetimePicker(
            name="Data/Hora de Início", value=now_local
        )
        self.end_date_picker = pn.widgets.DatetimePicker(
            name="Data/Hora de Fim", value=now_local + timedelta(hours=4)
        )
        self.interval_select = pn.widgets.Select(
            name="Intervalo de Amostragem",
            options={"5 minutos": 5, "15 minutos": 15, "30 minutos": 30, "1 hora": 60},
            value=15,
        )

        self.calculate_btn = pn.widgets.Button(
            name="Calcular Visibilidade", button_type="primary"
        )

        # Configurar interatividade de visibilidade para coordenadas customizadas
        self.target_select.param.watch(self._toggle_custom_coords, "value")

        # 2. Componentes de Saída (Plots e Tabelas)
        self.plot_elevation_pane = pn.pane.HoloViews(
            hv.Curve([]).opts(
                title="Aguardando cálculo...",
                height=350,
                responsive=True,
                hooks=[apply_plot_theme],
            ),
            sizing_mode="stretch_width",
        )
        self.plot_sky_pane = pn.pane.HoloViews(
            hv.Scatter([]).opts(
                title="Aguardando cálculo...",
                height=350,
                responsive=True,
                hooks=[apply_plot_theme],
            ),
            sizing_mode="stretch_width",
        )
        self.data_table = pn.widgets.Tabulator(
            pd.DataFrame(
                columns=[
                    "timestamp",
                    "altitude_deg",
                    "azimuth_deg",
                    "sun_separation_deg",
                    "is_observable",
                ]
            ),
            height=250,
            sizing_mode="stretch_width",
            layout="fit_columns",
            theme="default",
            show_index=False,
            disabled=True,
        )

        # Botão de Exportação
        self.export_btn = pn.widgets.FileDownload(
            callback=self._export_plan_yaml,
            filename="observation_plan.yaml",
            button_type="success",
            label="Exportar Plano de Observação (YAML)",
            disabled=True,
        )

        # Bind do clique de calcular
        self.calculate_btn.on_click(self._on_calculate)

        # Guardar resultado do último cálculo
        self.last_track = None

    def _toggle_custom_coords(self, event: any) -> None:
        """Exibe/Oculta campo de coordenadas se 'Custom RA/Dec' for selecionado."""
        self.custom_coords.visible = event.new == "Custom RA/Dec"

    def _converter_para_utc(self, dt) -> Time:
        # Se vier string, converte para datetime
        if isinstance(dt, str):
            # .fromisoformat() aceita o formato que o Panel retorna, incluindo o offset -03:00
            dt = datetime.fromisoformat(dt)

        # Converte timezone para UTC
        if dt.tzinfo is not None:
            dt = dt.astimezone(UTC).replace(tzinfo=None)

        return Time(dt, scale="utc")

    def _on_calculate(self, event: any) -> None:
        """Callback executado ao clicar no botão Calcular."""
        self.calculate_btn.loading = True
        try:
            target = self.target_select.value
            if target == "Custom RA/Dec":
                target = self.custom_coords.value

            # Cria os objetos de tempo UTC a partir da interface
            start_time_utc = self._converter_para_utc(
                self.start_date_picker.value.isoformat()
            )
            end_time_utc = self._converter_para_utc(
                self.end_date_picker.value.isoformat()
            )

            # Calcula a trajetória usando o provedor Skyfield
            track = self.provider.calculate_track(
                target=target,
                observatory=Observatory(
                    lat=self.lat_input.value,
                    lon=self.lon_input.value,
                    height=self.el_input.value,
                ),
                time_range=TimeRange.from_astropy(
                    start=start_time_utc,
                    end=end_time_utc,
                    resolution=self.interval_select.value * 60,
                ),
            )

            self.last_track = track
            df = pd.DataFrame(track)
            df["dt"] = pd.to_datetime(df["timestamp"])

            # 1. Plot de Elevação vs Tempo
            curve = hv.Curve(df, kdims="dt", vdims="altitude_deg", label="Alvo").opts(
                color="#06b6d4",
                line_width=3,
                title="Elevação do Alvo ao Longo do Tempo",
                xlabel="Hora (UTC)",
                ylabel="Elevação (graus)",
                height=350,
                responsive=True,
                ylim=(-90, 90),
                hooks=[apply_plot_theme],
            )

            horizon = hv.HLine(20.0, label="Limite Horizonte (20°)").opts(
                color="red",
                line_dash="dashed",
                line_width=1.5,
                hooks=[apply_plot_theme],
            )
            self.plot_elevation_pane.object = curve * horizon

            # 2. Plot de Trajetória no Céu (Azimute vs Elevação)
            df_sky = df.copy()
            df_sky["azimuth_deg"] = df_sky["azimuth_deg"].apply(
                lambda x: x - 360 if x > 180 else x
            )
            scatter = hv.Scatter(
                df_sky, kdims="azimuth_deg", vdims="altitude_deg", label="Posição"
            ).opts(
                color="#ffa41b",
                size=8,
                title="Trajetória no Céu (Az vs Alt)",
                xlabel="Azimute (graus)",
                ylabel="Elevação (graus)",
                xlim=(-180, 180),
                ylim=(0, 90),
                height=350,
                responsive=True,
                hooks=[apply_plot_theme],
            )
            self.plot_sky_pane.object = scatter

            # 3. Atualizar Tabela de Dados
            df_display = df[
                [
                    "timestamp",
                    "altitude_deg",
                    "azimuth_deg",
                    "sun_separation_deg",
                    "is_observable",
                ]
            ].copy()

            # Mantemos os numéricos puros como float
            df_display["altitude_deg"] = df_display["altitude_deg"].round(2)
            df_display["azimuth_deg"] = df_display["azimuth_deg"].round(2)

            # CORREÇÃO: Transformamos os resultados mistos em Strings formatadas
            df_display["sun_separation_deg"] = df_display["sun_separation_deg"].apply(
                lambda x: f"{x:.2f}" if pd.notnull(x) else "—"
            )

            # Blindagem extra para os dados serem aceitos na tabela
            df_display["timestamp"] = df_display["timestamp"].astype(str)
            df_display["is_observable"] = df_display["is_observable"].apply(
                lambda x: "Sim" if x is True else "Não"
            )

            self.data_table.value = df_display.reset_index(drop=True)

            # Desbloquear Exportação
            self.export_btn.disabled = False

        except Exception as e:
            import traceback

            print("\n--- ERRO NO CÁLCULO DE VISIBILIDADE ---")
            traceback.print_exc()

            erro_titulo = f"Erro no cálculo: {e!s}"
            self.plot_elevation_pane.object = hv.Curve([]).opts(
                title=erro_titulo, height=350
            )
            self.plot_sky_pane.object = hv.Scatter([]).opts(
                title="Aguardando correção...", height=350
            )

        finally:
            self.calculate_btn.loading = False

    def _export_plan_yaml(self) -> bytes:
        """Gera o arquivo YAML do plano de observação para download."""
        if not self.last_track:
            return io.BytesIO(b"")

        # Converte tipos numpy para Python nativo
        def converter(obj):
            if hasattr(obj, "item"):  # numpy scalar
                return obj.item()
            return obj

        track_limpo = [
            {k: converter(v) for k, v in ponto.items()} for ponto in self.last_track
        ]

        plan_data = {
            "plan_id": f"plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "target": self.target_select.value
            if self.target_select.value != "Custom RA/Dec"
            else self.custom_coords.value,
            "observer": self.observer_input.value,
            "antenna": self.antenna_input.value,
            "start_time": self.start_date_picker.value.isoformat(),
            "end_time": self.end_date_picker.value.isoformat(),
            "frequency_hz": 1420405751.78,  # Linha de 21cm de HI por padrão
            "location": {
                "latitude": self.lat_input.value,
                "longitude": self.lon_input.value,
                "elevation": self.el_input.value,
            },
            "track": track_limpo,
        }

        yaml_str = yaml.dump(plan_data, default_flow_style=False, allow_unicode=True)
        return io.BytesIO(yaml_str.encode("utf-8"))

    def get_layout(self) -> pn.Row:
        """Retorna o layout completo da aba de planejamento para renderização."""
        sidebar = pn.Card(
            self.observer_input,
            self.antenna_input,
            self.target_select,
            self.custom_coords,
            pn.layout.Divider(),
            self.lat_input,
            self.lon_input,
            self.el_input,
            pn.layout.Divider(),
            self.start_date_picker,
            self.end_date_picker,
            self.interval_select,
            self.calculate_btn,
            self.export_btn,
            title="Parâmetros de Entrada",
            header_color="#f8fafc",
            collapsible=False,
            width=320,
        )

        main_content = pn.Column(
            self.plot_elevation_pane,
            self.plot_sky_pane,
            pn.pane.Markdown("### Tabela de Posições Calculadas"),
            self.data_table,
            sizing_mode="stretch_width",
        )

        return pn.Row(sidebar, main_content, sizing_mode="stretch_width")
