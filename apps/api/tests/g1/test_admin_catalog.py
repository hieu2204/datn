"""Quản trị viên thêm khoa, bác sĩ mới và tải ảnh."""

import base64
import io

from PIL import Image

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


def _picture(size=(1600, 1200)) -> str:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode()


def test_upload_photo_replaces_the_old_file(login, client, make_doctor, upload_dir):
    doctor = make_doctor()
    admin = login("admin")
    path = f"/api/v1/admin/doctors/{doctor.id}/photo"

    first = admin.put(path, json={"image": _picture()})
    assert first.status_code == 200
    url = first.json()["photo_url"]
    served = client.get(url)
    assert served.headers["content-type"] == "image/webp"
    assert max(Image.open(io.BytesIO(served.content)).size) == 900

    second = admin.put(path, json={"image": _picture((300, 300))}).json()["photo_url"]
    assert second != url and client.get(url).status_code == 404
    assert len(list((upload_dir / "doctors").iterdir())) == 1


def test_upload_rejects_what_is_not_a_picture(login, client, make_doctor, upload_dir):
    doctor = make_doctor()
    admin = login("admin")
    path = f"/api/v1/admin/doctors/{doctor.id}/photo"
    for data in (base64.b64encode(b"<svg onload=1>").decode(), "khong-phai-base64"):
        assert admin.put(path, json={"image": data}).json()["code"] == "VALIDATION_ERROR"
    assert client.get("/api/v1/media/doctors/..%2F..%2F.env").status_code == 404
    assert not (upload_dir / "doctors").exists()


def test_renaming_a_department_updates_doctor_search(login, client, make_doctor):
    make_doctor()
    admin = login("admin")
    admin.post("/api/v1/admin/departments", json=DEPARTMENT)
    admin.post("/api/v1/admin/doctors", json=DOCTOR | {"department_id": "noi-tiet"})
    admin.patch("/api/v1/admin/departments/noi-tiet", json={"name": "Chuyển hóa"})

    def found(word):
        return [item["id"] for item in client.get(f"/api/v1/doctors?q={word}").json()["items"]]

    assert found("chuyen hoa") == ["tran-thu"]
    assert found("noi tiet") == []
