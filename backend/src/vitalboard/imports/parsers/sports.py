"""Apples Sportarten auf unsere kurze Liste."""

_GROUPS = {
    "walking": "Walking WheelchairWalkPace",
    "running": "Running WheelchairRunPace TrackAndField",
    "cycling": "Cycling HandCycling",
    "hiking": "Hiking",
    "swimming": "Swimming WaterFitness",
    "rowing": "Rowing",
    "elliptical": "Elliptical",
    "stairs": "Stairs StairClimbing StepTraining",
    "strength": "TraditionalStrengthTraining FunctionalStrengthTraining CoreTraining",
    "hiit": "HighIntensityIntervalTraining CrossTraining MixedCardio JumpRope "
    "MixedMetabolicCardioTraining",
    "yoga": "Yoga",
    "pilates": "Pilates Barre",
    "dance": "Dance SocialDance CardioDance DanceInspiredTraining",
    "soccer": "Soccer",
    "basketball": "Basketball",
    "tennis": "Tennis",
    "table_tennis": "TableTennis",
    "badminton": "Badminton",
    "volleyball": "Volleyball",
    "handball": "Handball",
    "golf": "Golf",
    "skiing": "DownhillSkiing CrossCountrySkiing SnowSports",
    "snowboarding": "Snowboarding",
    "skating": "SkatingSports",
    "climbing": "Climbing",
    "martial_arts": "MartialArts TaiChi Wrestling",
    "boxing": "Boxing Kickboxing",
    "stretching": "Flexibility Cooldown PreparationAndRecovery",
    "mindfulness": "MindAndBody",
    "paddling": "PaddleSports",
    "surfing": "SurfingSports",
    "sailing": "Sailing",
    "diving": "UnderwaterDiving",
}
SPORTS = frozenset((*_GROUPS, "other"))
APPLE = {name.lower(): sport for sport, names in _GROUPS.items() for name in names.split()}


def from_apple(name: str) -> str:
    """Nimmt „HKWorkoutActivityTypeRunning“ ebenso wie „Table Tennis“."""
    key = name.removeprefix("HKWorkoutActivityType").replace(" ", "").lower()
    # FreeReps schreibt einen Namen kürzer als HealthKit.
    if key == "mixedmetaboliccardio":
        return "hiit"
    return APPLE.get(key, "other")
