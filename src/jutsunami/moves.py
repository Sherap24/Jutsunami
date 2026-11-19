"""MVP move metadata."""

from .domain import Move

MOVES = {
    "shadow_clone": Move(
        "shadow_clone", "Shadow Clone-inspired Sign", "Naruto", (40, 170, 255),
        "Two close, central hands with index and middle fingers extended.",
    ),
    "kamehameha": Move(
        "kamehameha", "Kamehameha-inspired Wave", "Dragon Ball", (255, 170, 30),
        "Two-stage movement: hands charge together at one side, then extend centrally.",
    ),
    "unlimited_void": Move(
        "unlimited_void", "Unlimited Void-inspired Sign", "Jujutsu Kaisen", (230, 80, 210),
        "A single index-pointing hand held high near the face.",
    ),
    "gear_second": Move(
        "gear_second", "Gear Second-inspired Stance", "One Piece", (70, 70, 240),
        "Two separated fists held low with bent arms.",
    ),
}

