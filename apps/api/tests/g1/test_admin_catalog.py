"""Quản trị viên thêm khoa và bác sĩ mới."""

DEPARTMENT = {
    "name": "Nội tiết",
    "short_name": "Nội tiết",
    "group": "Nội",
    "location": "Tầng 2, nhà A",
    "description": "Khám đái tháo đường và tuyến giáp",
    "symptoms": ["khát nước nhiều"],
}
DOCTOR = {
    "name": "Trần Thử",
    "title": "ThS.BS",
    "gender": "female",
    "years_experience": 5,
    "position": "Bác sĩ điều trị",
    "focus": ["Đái tháo đường"],
    "fee": 250000,
    "accepts_bhyt": True,
    "room": "Phòng 201",
    "bio": "",
}


def test_new_department_and_doctor_appear_to_patients(login, client, make_doctor):
    make_doctor()
    admin = login("admin")
    created = admin.post("/api/v1/admin/departments", json=DEPARTMENT)
    assert created.status_code == 201
    department_id = created.json()["id"]
    assert department_id == "noi-tiet"

    doctor = admin.post("/api/v1/admin/doctors", json=DOCTOR | {"department_id": department_id})
    assert doctor.status_code == 201
    assert doctor.json()["id"] == "tran-thu"
    assert (doctor.json()["display_name"], doctor.json()["shifts"]) == ("ThS.BS Trần Thử", [])
    # Trùng tên thì mã thêm số, không đè hồ sơ cũ.
    again = admin.post("/api/v1/admin/doctors", json=DOCTOR | {"department_id": department_id})
    assert again.json()["id"] == "tran-thu-2"

    page = client.get(f"/api/v1/departments/{department_id}").json()
    assert (page["doctor_count"], {item["id"] for item in page["doctors"]}) == (
        2,
        {"tran-thu", "tran-thu-2"},
    )
    assert client.get("/api/v1/doctors/tran-thu").json()["rating"] in (0, None)

    edited = admin.patch(f"/api/v1/admin/departments/{department_id}", json={"location": "Tầng 9"})
    assert edited.json()["location"] == "Tầng 9"


def test_rejects_duplicates_and_unknown_department(login, make_doctor):
    make_doctor()
    admin = login("admin")
    admin.post("/api/v1/admin/departments", json=DEPARTMENT)
    duplicate = admin.post("/api/v1/admin/departments", json=DEPARTMENT | {"name": "noi tiet"})
    assert duplicate.json()["code"] == "VALIDATION_ERROR"
    lost = admin.post("/api/v1/admin/doctors", json=DOCTOR | {"department_id": "khong-co"})
    assert lost.json()["code"] == "VALIDATION_ERROR"
    assert admin.patch("/api/v1/admin/departments/khong-co", json={}).status_code == 404
