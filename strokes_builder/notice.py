"""The notice that the Arphic Public License wants in each file of strokes."""

from datetime import date


def notice(changed: date) -> str:
    return (
        "Outlines from TW-Kai (CNS11643, Ministry of Digital Affairs, Taiwan, Open Government Data License 1.0) and "
        "Free HK Kai (Free Hong Kong Fonts, CC BY 4.0). They were cut into strokes with drafts derived from "
        f"Make Me a Hanzi and animCJK, and last changed on {changed.isoformat()}. Arphic Public License: see "
        "ARPHICPL.TXT and NOTICE.md."
    )
