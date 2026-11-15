from datetime import date

import pytest

from app.models.holiday import Holiday
from tests.helpers import _employee, _headers, _type, _user, create_absence

def _absence(client, cast, absence_type, start="2026-03-02", end="2026-03-06", creator="hr", reason=None):
    body = {"employee_id": cast["employee"].id, "absence_type_id": absence_type.id, "start_date": start, "end_date": end, "reason": reason}
    response = client.post("/api/v1/absences", json=body, headers=cast[creator])
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_detail_has_everything_and_computes_days_like_the_balance(client, db_session, cast):
    business = _type(db_session, code="habiles", counts_business_days=True)
    db_session.add(Holiday(date=date(2026, 3, 4), name="Feriado", kind="feriado", excludes_business_days=True))
    db_session.commit()
    absence_id = _absence(client, cast, business, reason="Control", creator="anal")

    detail = client.get(f"/api/v1/absences/{absence_id}", headers=cast["hr"]).json()

    assert detail["employee"]["legajo"] == "E1" and detail["employee"]["area"] == "Logistica"
    assert detail["absence_type"]["name"] == "habiles" and detail["status"] == "pending"
    assert (detail["start_date"], detail["end_date"]) == ("2026-03-02", "2026-03-06")
    assert detail["days"] == 4 and detail["days_basis"] == "habiles"  # lun a vie con un feriado
    assert detail["reason"] == "Control" and detail["decision"] is None
    assert [event["kind"] for event in detail["events"]] == ["registered"]
    assert detail["events"][0]["by_name"] == "Usuario" and detail["events"][0]["at"]
    assert detail["can_validate"] is True and detail["attachments"] == [] and detail["has_attachments"] is False


def test_calendar_day_types_count_every_day(client, db_session, cast):
    corridos = _type(db_session, code="corridos", counts_business_days=False)
    absence_id = _absence(client, cast, corridos)
    detail = client.get(f"/api/v1/absences/{absence_id}", headers=cast["hr"]).json()
    assert detail["days"] == 5 and detail["days_basis"] == "corridos"


def test_days_are_also_in_the_lists(client, db_session, cast):
    _absence(client, cast, _type(db_session, code="habiles", counts_business_days=True))
    for headers, path in ((cast["hr"], "/absences"), (cast["owner"], "/me/absences"), (cast["coord"], "/validations")):
        rows = client.get(f"/api/v1{path}", headers=headers).json()
        assert rows[0]["days"] == 5 and rows[0]["days_basis"] == "habiles", path


def test_history_shows_registration_and_resolution_with_author_date_and_comment(client, db_session, cast):
    absence_id = _absence(client, cast, _type(db_session), creator="anal")
    client.put(f"/api/v1/validations/{absence_id}/reject", json={"comment": "Sin documentacion"}, headers=cast["coord"])

    for headers in (cast["owner"], cast["hr"]):
        detail = client.get(f"/api/v1/absences/{absence_id}", headers=headers).json()
        registered, resolved = detail["events"]
        assert registered["kind"] == "registered" and registered["by_name"] == "Usuario"
        assert resolved["kind"] == "rejected" and resolved["comment"] == "Sin documentacion" and resolved["at"]
        assert detail["decision"]["validator_name"] == "Usuario" and detail["status"] == "rejected"
        assert detail["can_validate"] is False


@pytest.mark.parametrize(
    "role, expected",
    [("owner", 200), ("other", 403), ("hr", 200), ("coord", 200), ("anal", 200), ("it", 403)],
)
def test_detail_permissions_by_role(client, db_session, cast, role, expected):
    absence_id = _absence(client, cast, _type(db_session))
    assert client.get(f"/api/v1/absences/{absence_id}", headers=cast[role]).status_code == expected


def test_unknown_absence_is_404_and_sin_rol_cannot_see_any(client, db_session, cast):
    assert client.get("/api/v1/absences/999", headers=cast["hr"]).status_code == 404
    absence_id = _absence(client, cast, _type(db_session))
    _user(db_session, "Sin rol", "nobody@test.com")
    assert client.get(f"/api/v1/absences/{absence_id}", headers=_headers(client, "nobody@test.com")).status_code == 403


def test_my_absence_detail_is_only_for_my_own_absences_and_works_for_it(client, db_session, cast):
    absence_id = _absence(client, cast, _type(db_session))
    assert client.get(f"/api/v1/me/absences/{absence_id}", headers=cast["owner"]).status_code == 200
    assert client.get(f"/api/v1/me/absences/{absence_id}", headers=cast["other"]).status_code == 404  # no se revela que existe
    assert client.get(f"/api/v1/me/absences/{absence_id}", headers=cast["it"]).status_code == 403  # IT sin empleado vinculado

    # Un Administrador IT con empleado vinculado ve el detalle de la propia (no puede usar /absences)
    it_employee = _employee(db_session, "E9")
    _user(db_session, "Administrador IT", "it2@test.com", employee=it_employee)
    it_headers = _headers(client, "it2@test.com")
    body = {"absence_type_id": _type(db_session, code="otro").id, "start_date": "2026-04-06", "end_date": "2026-04-07"}
    own_id = client.post("/api/v1/me/absences", json=body, headers=it_headers).json()["id"]
    assert client.get(f"/api/v1/me/absences/{own_id}", headers=it_headers).status_code == 200
    assert client.get(f"/api/v1/absences/{own_id}", headers=it_headers).status_code == 403


def test_can_validate_explains_why_not(client, db_session, cast):
    coord_employee = _employee(db_session, "E7")
    coord_user = _user(db_session, "Coordinador", "coord2@test.com", employee=coord_employee)
    coord2 = _headers(client, "coord2@test.com")
    absence_type = _type(db_session)
    own_id = client.post("/api/v1/me/absences", json={"absence_type_id": absence_type.id, "start_date": "2026-03-02", "end_date": "2026-03-03"}, headers=coord2).json()["id"]
    created_by_me = _absence(client, cast, absence_type, start="2026-04-06", end="2026-04-07", creator="coord")
    done = _absence(client, cast, absence_type, start="2026-05-04", end="2026-05-05", creator="anal")
    assert client.put(f"/api/v1/validations/{done}/approve", json={}, headers=cast["hr"]).status_code == 200

    own = client.get(f"/api/v1/absences/{own_id}", headers=coord2).json()
    assert own["can_validate"] is False and "propia" in own["cannot_validate_message"]
    mine = client.get(f"/api/v1/absences/{created_by_me}", headers=cast["coord"]).json()
    assert mine["can_validate"] is False and "cargaste" in mine["cannot_validate_message"]
    resolved = client.get(f"/api/v1/absences/{done}", headers=cast["coord"]).json()
    assert resolved["can_validate"] is False and "ya fue validada" in resolved["cannot_validate_message"]
    # el Analista no valida y no se le muestra el panel: sin mensaje
    analyst_view = client.get(f"/api/v1/absences/{created_by_me}", headers=cast["anal"]).json()
    assert analyst_view["can_validate"] is False and analyst_view["cannot_validate_message"] is None
    assert coord_user.id != 0


def test_absence_list_can_be_filtered_by_overlapping_period(client, db_session, cast):
    absence_type = _type(db_session)
    march = _absence(client, cast, absence_type, start="2026-03-02", end="2026-03-04")
    april = _absence(client, cast, absence_type, start="2026-04-06", end="2026-04-08")

    def ids(query):
        return [row["id"] for row in client.get(f"/api/v1/absences?{query}", headers=cast["hr"]).json()]

    assert ids("from=2026-03-01&to=2026-03-31") == [march]
    assert ids("from=2026-03-04&to=2026-04-06") == [april, march]  # ambas se superponen con el periodo
    assert ids("from=2026-05-01&to=2026-05-31") == []
