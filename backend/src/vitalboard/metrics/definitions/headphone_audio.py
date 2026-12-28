from vitalboard.metrics.base import Aggregation, Category, Explanation, Metric

METRIC = Metric(
    id="headphone_audio",
    name="Kopfhörerlautstärke",
    category=Category.HEARING,
    unit="dB",
    aggregation=Aggregation.AVERAGE,
    valid=(0, 140),
    apple="HeadphoneAudioExposure",
    hae="headphone_audio_exposure",
    higher_is_better=False,
    explanation=Explanation(
        what="Durchschnittliche Lautstärke deiner Kopfhörer.",
        how="Das iPhone berechnet sie für unterstützte Kopfhörer. Laut WHO sind 80 dB bis zu 40 Stunden pro Woche unbedenklich.",
        source_name="WHO",
        source_url="https://www.who.int/news-room/questions-and-answers/item/deafness-and-hearing-loss-safe-listening",
    ),
)
