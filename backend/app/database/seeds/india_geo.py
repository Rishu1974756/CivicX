from typing import Any, Dict, List, Optional


# Complete verified ISO-3166-2:IN registry of all 28 States and 8 Union Territories of India.
# Adding a geographic record does NOT imply active API access in that jurisdiction.
INDIA_STATES_AND_UTS: List[Dict[str, Any]] = [
    {"_id": "IN-AP", "name": "Andhra Pradesh", "country": "India", "type": "state", "active": True},
    {"_id": "IN-AR", "name": "Arunachal Pradesh", "country": "India", "type": "state", "active": True},
    {"_id": "IN-AS", "name": "Assam", "country": "India", "type": "state", "active": True},
    {"_id": "IN-BR", "name": "Bihar", "country": "India", "type": "state", "active": True},
    {"_id": "IN-CT", "name": "Chhattisgarh", "country": "India", "type": "state", "active": True},
    {"_id": "IN-GA", "name": "Goa", "country": "India", "type": "state", "active": True},
    {"_id": "IN-GJ", "name": "Gujarat", "country": "India", "type": "state", "active": True},
    {"_id": "IN-HR", "name": "Haryana", "country": "India", "type": "state", "active": True},
    {"_id": "IN-HP", "name": "Himachal Pradesh", "country": "India", "type": "state", "active": True},
    {"_id": "IN-JH", "name": "Jharkhand", "country": "India", "type": "state", "active": True},
    {"_id": "IN-KA", "name": "Karnataka", "country": "India", "type": "state", "active": True},
    {"_id": "IN-KL", "name": "Kerala", "country": "India", "type": "state", "active": True},
    {"_id": "IN-MP", "name": "Madhya Pradesh", "country": "India", "type": "state", "active": True},
    {"_id": "IN-MH", "name": "Maharashtra", "country": "India", "type": "state", "active": True},
    {"_id": "IN-MN", "name": "Manipur", "country": "India", "type": "state", "active": True},
    {"_id": "IN-ML", "name": "Meghalaya", "country": "India", "type": "state", "active": True},
    {"_id": "IN-MZ", "name": "Mizoram", "country": "India", "type": "state", "active": True},
    {"_id": "IN-NL", "name": "Nagaland", "country": "India", "type": "state", "active": True},
    {"_id": "IN-OR", "name": "Odisha", "country": "India", "type": "state", "active": True},
    {"_id": "IN-PB", "name": "Punjab", "country": "India", "type": "state", "active": True},
    {"_id": "IN-RJ", "name": "Rajasthan", "country": "India", "type": "state", "active": True},
    {"_id": "IN-SK", "name": "Sikkim", "country": "India", "type": "state", "active": True},
    {"_id": "IN-TN", "name": "Tamil Nadu", "country": "India", "type": "state", "active": True},
    {"_id": "IN-TG", "name": "Telangana", "country": "India", "type": "state", "active": True},
    {"_id": "IN-TR", "name": "Tripura", "country": "India", "type": "state", "active": True},
    {"_id": "IN-UP", "name": "Uttar Pradesh", "country": "India", "type": "state", "active": True},
    {"_id": "IN-UT", "name": "Uttarakhand", "country": "India", "type": "state", "active": True},
    {"_id": "IN-WB", "name": "West Bengal", "country": "India", "type": "state", "active": True},
    # 8 Union Territories
    {"_id": "IN-AN", "name": "Andaman and Nicobar Islands", "country": "India", "type": "union_territory", "active": True},
    {"_id": "IN-CH", "name": "Chandigarh", "country": "India", "type": "union_territory", "active": True},
    {
        "_id": "IN-DH",
        "name": "Dadra and Nagar Haveli and Daman and Diu",
        "country": "India",
        "type": "union_territory",
        "active": True,
    },
    {"_id": "IN-DL", "name": "Delhi", "country": "India", "type": "union_territory", "active": True},
    {"_id": "IN-JK", "name": "Jammu and Kashmir", "country": "India", "type": "union_territory", "active": True},
    {"_id": "IN-LA", "name": "Ladakh", "country": "India", "type": "union_territory", "active": True},
    {"_id": "IN-LD", "name": "Lakshadweep", "country": "India", "type": "union_territory", "active": True},
    {"_id": "IN-PY", "name": "Puducherry", "country": "India", "type": "union_territory", "active": True},
]

_STATE_ALIASES: Dict[str, str] = {
    "ap": "IN-AP",
    "nct of delhi": "IN-DL",
    "new delhi": "IN-DL",
    "orissa": "IN-OR",
    "pondicherry": "IN-PY",
    "uttaranchal": "IN-UT",
    "dadra and nagar haveli": "IN-DH",
    "daman and diu": "IN-DH",
    "andaman & nicobar": "IN-AN",
    "jammu & kashmir": "IN-JK",
}

_STATE_BY_ID: Dict[str, Dict[str, Any]] = {s["_id"]: s for s in INDIA_STATES_AND_UTS}
_STATE_BY_NAME: Dict[str, Dict[str, Any]] = {s["name"].lower(): s for s in INDIA_STATES_AND_UTS}


def resolve_state_record(state_name_or_code: Optional[str]) -> Optional[Dict[str, Any]]:
    """Match an Indian state/UT name or ISO-3166-2 code deterministically."""
    if not state_name_or_code:
        return None
    cleaned = state_name_or_code.strip()
    if not cleaned:
        return None
    upper = cleaned.upper()
    if upper in _STATE_BY_ID:
        return dict(_STATE_BY_ID[upper])
    lower = cleaned.lower()
    if lower in _STATE_BY_NAME:
        return dict(_STATE_BY_NAME[lower])
    if lower in _STATE_ALIASES:
        return dict(_STATE_BY_ID[_STATE_ALIASES[lower]])
    return None


INDIA_MAJOR_CITIES: List[Dict[str, Any]] = [
    {"_id": "city_in_ap_vijayawada", "name": "Vijayawada", "state_id": "IN-AP", "district": "NTR", "municipality_id": "ap_vijayawada_mc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_ap_visakhapatnam", "name": "Visakhapatnam", "state_id": "IN-AP", "district": "Visakhapatnam", "municipality_id": "ap_gvmc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_ap_guntur", "name": "Guntur", "state_id": "IN-AP", "district": "Guntur", "municipality_id": "ap_guntur_mc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_ap_tirupati", "name": "Tirupati", "state_id": "IN-AP", "district": "Tirupati", "municipality_id": "ap_tirupati_mc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_ka_bengaluru", "name": "Bengaluru", "state_id": "IN-KA", "district": "Bengaluru Urban", "municipality_id": "ka_bbmp", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_tg_hyderabad", "name": "Hyderabad", "state_id": "IN-TG", "district": "Hyderabad", "municipality_id": "tg_ghmc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_tn_chennai", "name": "Chennai", "state_id": "IN-TN", "district": "Chennai", "municipality_id": "tn_gcc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_mh_mumbai", "name": "Mumbai", "state_id": "IN-MH", "district": "Mumbai", "municipality_id": "mh_bmc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_mh_pune", "name": "Pune", "state_id": "IN-MH", "district": "Pune", "municipality_id": "mh_pmc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_dl_delhi", "name": "Delhi", "state_id": "IN-DL", "district": "New Delhi", "municipality_id": "dl_mcd", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_pb_amritsar", "name": "Amritsar", "state_id": "IN-PB", "district": "Amritsar", "municipality_id": "pb_amritsar_mc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_pb_ludhiana", "name": "Ludhiana", "state_id": "IN-PB", "district": "Ludhiana", "municipality_id": "pb_ludhiana_mc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_rj_jaipur", "name": "Jaipur", "state_id": "IN-RJ", "district": "Jaipur", "municipality_id": "rj_jmc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_wb_kolkata", "name": "Kolkata", "state_id": "IN-WB", "district": "Kolkata", "municipality_id": "wb_kmc", "jurisdiction_type": "municipal_corporation", "active": True},
    {"_id": "city_in_ch_chandigarh", "name": "Chandigarh", "state_id": "IN-CH", "district": "Chandigarh", "municipality_id": "ch_mc", "jurisdiction_type": "municipal_corporation", "active": True},
]
