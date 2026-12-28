from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="environmental_audio",
    name="Umgebungslautstärke",
    category=Category.HEARING,
    unit="dB",
    aggregation=Aggregation.AVERAGE,
    valid=(0, 140),
    apple="EnvironmentalAudioExposure",
    hae="environmental_audio_exposure",
    higher_is_better=False,
    explanation=Explanation(
        what="Durchschnittliche Lautstärke deiner Umgebung.",
        how="Das Mikrofon der Uhr misst nur den Pegel.",
    ),
)
