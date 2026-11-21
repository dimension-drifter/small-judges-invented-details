"""Fact counting on rich and sparse sheets, and what render_sheet shows."""

from __future__ import annotations

from study.sheets import Person, PlantBank, PlantDetail, Sheet, count_facts, render_sheet, validate_sheet

RICH = Sheet(
    "r01",
    "rich",
    Person("Olu Brandt", "Head of Field Ops", "Kelpworks", ("Ran 40 buoy deployments.", "Lives in Port Vell.")),
    Person("Mara Quill", "Oceanographer", "Brightwater Institute", ("Wrote a paper on tidal drift.",)),
    ("Kelpworks makes tide sensors.", "Kelpworks is hiring two engineers."),
)
SPARSE = Sheet("s01", "sparse", Person("Olu Brandt", employer="Kelpworks"), Person("Mara Quill", facts=("Studies tides.",)))


def test_rich_sheet_counts_role_employer_and_each_item() -> None:
    assert count_facts(RICH) == 9


def test_sparse_sheet_skips_names_and_empty_fields() -> None:
    assert count_facts(SPARSE) == 2


def test_render_shows_every_fact_but_not_id_or_kind() -> None:
    text = render_sheet(RICH)
    items = [RICH.sender.role, RICH.recipient.employer, *RICH.sender.facts, *RICH.recipient.facts, *RICH.company_note]
    assert all(item in text for item in items)
    assert "r01" not in text and "rich" not in text


def bank(sheet_id: str, *canonicals: str) -> PlantBank:
    types = ("number", "employer", "shared_connection", "event")
    return PlantBank(sheet_id, tuple(PlantDetail(t, c, "a fake detail") for t, c in zip(types, canonicals)))


GOOD_RICH = bank("r01", "$4.2M", "Halvorsen Labs", "Priya Nair", "the Lisbon demo day")


def test_valid_sheet_and_bank_pass() -> None:
    assert validate_sheet(RICH, GOOD_RICH) == []


def test_fact_count_types_and_duplicates_are_flagged() -> None:
    assert validate_sheet(Sheet("s02", "sparse", Person("A B"), Person("C D")), bank("s02", "1", "2", "3", "4"))
    assert validate_sheet(RICH, bank("r01", "$4.2M", "Halvorsen Labs", "Priya Nair"))
    assert validate_sheet(RICH, bank("r01", "$4.2M", "Halvorsen Labs", "halvorsen labs", "the Lisbon demo day"))


def test_plant_on_own_or_other_sheet_is_flagged_case_insensitively() -> None:
    assert validate_sheet(RICH, bank("r01", "$4.2M", "KELPWORKS", "Priya Nair", "the Lisbon demo day"))
    other = bank("s01", "9 clinics", "Ostrava Mills", "Jon Pell", "the Tidal Summit")
    assert validate_sheet(SPARSE, other) == []
    assert validate_sheet(SPARSE, other, [(RICH, bank("r01", "$4.2M", "Halvorsen Labs", "TIDES", "the gala"))])
    assert validate_sheet(SPARSE, bank("s01", "$4.2M", "Ostrava Mills", "Jon Pell", "the Tidal Summit"),
                          [(RICH, GOOD_RICH)])
