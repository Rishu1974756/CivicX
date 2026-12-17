from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class SectorDefinition:
    id: str
    label: str
    description: str


@dataclass(frozen=True)
class CanonicalIssueDefinition:
    id: str
    sector: str
    label: str
    description: str


CANONICAL_SECTORS: Dict[str, SectorDefinition] = {
    "garbage": SectorDefinition(
        id="garbage",
        label="Garbage & Solid Waste",
        description="Uncollected waste, overflowing bins, illegal dumps, street sweeping, open burning, dead animals.",
    ),
    "drainage_sewerage": SectorDefinition(
        id="drainage_sewerage",
        label="Drainage & Sewerage",
        description="Open manholes, overflowing drains/sewers, stagnant water, septic/fecal waste issues.",
    ),
    "public_toilets": SectorDefinition(
        id="public_toilets",
        label="Public Toilets & Sanitation",
        description="Unclean, blocked, or non-functional public toilets lacking water or electricity.",
    ),
    "roads": SectorDefinition(
        id="roads",
        label="Road Damage & Footpaths",
        description="Potholes, damaged road surfaces, broken footpaths, construction debris obstructing roads.",
    ),
    "water_supply": SectorDefinition(
        id="water_supply",
        label="Water Supply",
        description="Leaking municipal pipelines, burst water mains, contaminated or absent water supply.",
    ),
    "electricity": SectorDefinition(
        id="electricity",
        label="Electricity & Power Hazards",
        description="Exposed live wires, damaged transformers, fallen electric poles.",
    ),
    "street_lighting": SectorDefinition(
        id="street_lighting",
        label="Street Lighting",
        description="Non-functional, flickering, or damaged streetlights causing dark unsafe zones.",
    ),
    "public_safety": SectorDefinition(
        id="public_safety",
        label="Public Safety & Obstructions",
        description="Unsafe manhole entry, fallen trees, dangerous public infrastructure hazards.",
    ),
    "environment": SectorDefinition(
        id="environment",
        label="Environmental Hazards",
        description="Open waste burning, hazardous dumping, air or water pollution spots.",
    ),
}


CANONICAL_ISSUES: Dict[str, CanonicalIssueDefinition] = {
    "dead_animals": CanonicalIssueDefinition("dead_animals", "garbage", "Removal of Dead Animals", "Dead animal carcass in a public area."),
    "dustbins_not_cleaned": CanonicalIssueDefinition("dustbins_not_cleaned", "garbage", "Dustbins Not Cleaned", "Overflowing or unemptied public garbage bins."),
    "garbage_dump": CanonicalIssueDefinition("garbage_dump", "garbage", "Garbage Dump", "Accumulated pile of solid waste in a public area."),
    "garbage_vehicle_not_arrived": CanonicalIssueDefinition("garbage_vehicle_not_arrived", "garbage", "Garbage Vehicle Not Arrived", "Door-to-door or area waste collection missed."),
    "sweeping_not_done": CanonicalIssueDefinition("sweeping_not_done", "garbage", "Sweeping Not Done", "Unswept streets or litter accumulation along roads."),
    "public_toilet_no_electricity": CanonicalIssueDefinition("public_toilet_no_electricity", "public_toilets", "No Electricity in Public Toilet", "Public toilet lacks lighting or electrical power."),
    "public_toilet_no_water": CanonicalIssueDefinition("public_toilet_no_water", "public_toilets", "No Water Supply in Public Toilet", "Public toilet lacks running water supply."),
    "public_toilet_blockage": CanonicalIssueDefinition("public_toilet_blockage", "public_toilets", "Blockage in Public Toilet", "Clogged or overflowing public toilet fixtures/drains."),
    "public_toilet_unclean": CanonicalIssueDefinition("public_toilet_unclean", "public_toilets", "Uncleaning Public Toilet", "Sanitation neglect or filth inside public toilet."),
    "open_manhole_or_drain": CanonicalIssueDefinition("open_manhole_or_drain", "drainage_sewerage", "Open Manholes or Drains", "Uncovered, displaced, or broken manhole or open drain."),
    "sewer_overflow": CanonicalIssueDefinition("sewer_overflow", "drainage_sewerage", "Overflow of Sewerage or Storm Water", "Sewage or stormwater overflowing onto streets."),
    "stagnant_water": CanonicalIssueDefinition("stagnant_water", "drainage_sewerage", "Stagnant Water on Road/Open Area", "Standing water pooling on road or open ground."),
    "fecal_waste_disposal": CanonicalIssueDefinition("fecal_waste_disposal", "drainage_sewerage", "Improper Disposal of Fecal Waste/Septage", "Illegal dumping of fecal sludge or septage."),
    "construction_debris": CanonicalIssueDefinition("construction_debris", "roads", "Removal of Debris/Construction Material", "Rubble or construction material blocking roads/drains."),
    "burning_garbage": CanonicalIssueDefinition("burning_garbage", "environment", "Burning of Garbage in Open Space", "Open burning of trash emitting smoke/pollutants."),
    "open_defecation": CanonicalIssueDefinition("open_defecation", "public_toilets", "Open Defecation", "Open defecation sanitation concern in public space."),
    "septic_tank_overflow": CanonicalIssueDefinition("septic_tank_overflow", "drainage_sewerage", "Overflow of Septic Tanks", "Septic tank leaking or overflowing."),
    "yellow_spot_urination": CanonicalIssueDefinition("yellow_spot_urination", "public_toilets", "Yellow Spot (Public Urination Spot)", "Chronic public urination hygiene hotspot."),
    "cleanliness_target_unit": CanonicalIssueDefinition("cleanliness_target_unit", "garbage", "Cleanliness Target Unit (Dirty Spot)", "Persistent neglected dirty spot requiring cleanup."),
    "unsafe_manhole_entry": CanonicalIssueDefinition("unsafe_manhole_entry", "public_safety", "Unsafe Manhole Entry", "Hazardous manual entry into manhole or sewer without safety gear."),
    "road_pothole_damage": CanonicalIssueDefinition("road_pothole_damage", "roads", "Potholes or Road Surface Damage", "Deep potholes, cracked asphalt, or broken pavement."),
    "water_pipeline_leak": CanonicalIssueDefinition("water_pipeline_leak", "water_supply", "Water Pipeline Leakage", "Leaking or burst municipal drinking water pipe."),
    "exposed_electrical_hazard": CanonicalIssueDefinition("exposed_electrical_hazard", "electricity", "Exposed Wiring or Electrical Hazard", "Hanging live wires, open junction box, or damaged transformer."),
    "broken_streetlight": CanonicalIssueDefinition("broken_streetlight", "street_lighting", "Non-functional Street Light", "Broken, tilted, or unlit street lamp."),
}


def list_sectors_payload() -> List[Dict[str, str]]:
    """Return all canonical civic sectors for API/UI discovery."""
    return [
        {"id": s.id, "label": s.label, "description": s.description}
        for s in CANONICAL_SECTORS.values()
    ]


def get_taxonomy_for_prompt() -> List[Dict[str, str]]:
    """Serialize canonical issue list cleanly for Gemini Vision classification."""
    return [
        {
            "issue_type": item.id,
            "sector": item.sector,
            "label": item.label,
            "description": item.description,
        }
        for item in CANONICAL_ISSUES.values()
    ]
