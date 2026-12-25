"""Danh mục trên dữ liệu mẫu thật, 07:40 thứ Tư 23/12/2026."""

import pytest

pytestmark = [pytest.mark.keep_db, pytest.mark.usefixtures("seeded")]


@pytest.fixture
def get(client):
    def call(path, status=200, **params):
        answer = client.get(f"/api/v1{path}", params=params)
        assert answer.status_code == status, answer.text
        return answer.json()

    return call


def ids(page):
    return [item["id"] for item in page["items"]]


def test_hospital(get):
    body = get("/hospital")
    assert body["name"] == "Bệnh viện An Tâm"
    assert body["policies"]["hold_minutes"] == 10
    assert body["policies"]["no_show_lock"] == {"count": 3, "window_days": 90, "lock_days": 30}
    assert (body["stats"]["doctors"], body["stats"]["departments"]) == (37, 15)
    assert 4 < body["stats"]["rating"] <= 5
    assert body["server_now"].startswith("2026-12-23T07:4")


@pytest.mark.parametrize("q", ["tim mach", "Tim mạch", "TIM  MACH", "khoa tim mạch"])
def test_department_search_without_accents(get, q):
    assert ids(get("/departments", q=q)) == ["tim-mach"]


def test_departments(get):
    items = get("/departments")["items"]
    assert len(items) == 15 and items[0]["id"] == "noi-tong-quat"
    assert sum(item["doctor_count"] for item in items) == 37
    assert "tieu-hoa" in ids(get("/departments", q="đau bụng"))
    assert get("/departments", q="không có khoa này")["items"] == []
    # Tên khoa đứng trước khoa chỉ nhắc từ đó trong mô tả.
    assert ids(get("/departments", q="mat"))[0] in ("mat", "rang-ham-mat")


def test_department_detail(get):
    body = get("/departments/tim-mach")
    assert body["doctor_count"] == len(body["doctors"]) == 4
    assert get("/departments/khong-co", 404)["code"] == "NOT_FOUND"


@pytest.mark.parametrize("q", ["le minh", "Lê Minh", "bác sĩ lê minh", "ThS.BS Lê Minh"])
def test_doctor_search_by_name(get, q):
    assert ids(get("/doctors", q=q)) == ["le-minh"]


def test_doctor_search_escapes_wildcards(get):
    assert get("/doctors", q="%")["total"] == get("/doctors", q="_")["total"] == 0


def test_doctor_filters(get):
    def items(**params):
        page = get("/doctors", page_size=100, sort="rating", **params)
        assert page["total"] == len(page["items"]) > 0
        return page["items"]

    assert {item["department"]["id"] for item in items(department_id="nhi")} == {"nhi"}
    assert {item["title"] for item in items(title_group=["ck", "bs"])} == {
        "BS.CKI",
        "BS.CKII",
        "BS",
    }
    assert {item["gender"] for item in items(gender="female")} == {"female"}
    assert all(item["fee"] < 250_000 for item in items(fee_band="lt250"))
    assert {item["fee"] for item in items(fee_band=["250to400"])} == {300_000, 350_000, 400_000}
    assert not any(item["accepts_bhyt"] for item in items(accepts_bhyt="false"))
    both = items(department_id="tim-mach", gender="male")
    assert {item["id"] for item in both} == {"le-minh", "do-tuan"}
    assert get("/doctors", fee_band="gt400")["total"] == 0
    assert get("/doctors", 400, gender="nam")["code"] == "VALIDATION_ERROR"


def test_doctor_sorting(get):
    def values(sort, field):
        return [item[field] for item in get("/doctors", sort=sort, page_size=100)["items"]]

    assert values("rating", "rating") == sorted(values("rating", "rating"), reverse=True)
    years = values("experience", "years_experience")
    assert years == sorted(years, reverse=True)
    assert values("fee_asc", "fee") == sorted(values("fee_asc", "fee"))
    firsts = [
        item["next_slots"][0]["starts_at"]
        for item in get("/doctors", page_size=100)["items"]
        if item["next_slots"]
    ]
    assert len(firsts) == 37 and firsts == sorted(firsts)


def test_doctor_paging(get):
    whole = ids(get("/doctors", page_size=100))
    pages = [ids(get("/doctors", page=page, page_size=15)) for page in (1, 2, 3, 4)]
    assert [len(page) for page in pages] == [15, 15, 7, 0]
    assert [doctor_id for page in pages for doctor_id in page] == whole


def test_next_slots(get):
    minh = get("/doctors", q="le minh")["items"][0]
    assert minh["next_slots_date"] == "2026-12-23"
    # 08:00 đã đến, 08:15 và 08:30 đã đặt; 09:00 phải trống.
    assert [slot["time"] for slot in minh["next_slots"]] == [
        "07:45",
        "08:45",
        "09:00",
        "09:15",
        "09:45",
    ]


def test_date_and_session_filter(get):
    thursday = get("/doctors", date="2026-12-24", page_size=100)
    assert "le-minh" not in ids(thursday)
    assert {item["next_slots_date"] for item in thursday["items"]} == {"2026-12-24"}
    afternoon = get("/doctors", date="2026-12-24", session="afternoon", page_size=100)
    assert 0 < afternoon["total"] < thursday["total"]
    for item in afternoon["items"]:
        assert all(slot["time"] >= "13:00" for slot in item["next_slots"])
    assert get("/doctors", date="2027-01-01")["total"] == 0  # nghỉ lễ
    assert get("/doctors", date="2026-12-27")["total"] == 0  # Chủ nhật
    assert get("/doctors", date="2026-12-22")["total"] == 0  # đã qua


def test_doctor_detail(get):
    body = get("/doctors/le-minh")
    assert body["display_name"] == "ThS.BS Lê Minh"
    assert (body["rating"], body["review_count"]) == (4.9, 128)
    assert sum(body["rating_distribution"].values()) == 128
    assert body["shifts"][:2] == [
        {"weekday": 1, "session": "morning"},
        {"weekday": 1, "session": "afternoon"},
    ]
    assert body["career"][1]["to"] is None
    assert 1 <= body["criteria_avg"]["chuyen_mon"] <= 5
    assert {item["id"] for item in body["same_department"]} == {
        "hoang-yen",
        "do-tuan",
        "ngo-phuong",
    }
    assert get("/doctors/khong-co", 404)["code"] == "NOT_FOUND"


def test_doctor_slots(get):
    body = get("/doctors/le-minh/slots")
    assert (len(body["days"]), body["slot_minutes"]) == (7, 15)
    assert body["book_until"] == "2027-01-22"
    range_ = {"from": "2026-12-24", "to": "2027-01-23"}
    days = {day["date"]: day["status"] for day in get("/doctors/le-minh/slots", **range_)["days"]}
    assert (days["2026-12-24"], days["2026-12-30"]) == ("no_shift", "leave")
    assert (days["2027-01-01"], days["2027-01-23"]) == ("holiday", "out_of_range")
    too_long = {"from": "2026-12-24", "to": "2027-01-24"}
    assert "to" in get("/doctors/le-minh/slots", 400, **too_long)["details"]["fields"]
    backwards = {"from": "2026-12-24", "to": "2026-12-23"}
    assert get("/doctors/le-minh/slots", 400, **backwards)["code"] == "VALIDATION_ERROR"


def test_doctor_reviews(get):
    page = get("/doctors/le-minh/reviews")
    assert page["total"] == len(page["items"]) > 3
    assert {item["status"] for item in page["items"]} == {"approved"}
    dates = [item["visit_date"] for item in page["items"]]
    assert dates == sorted(dates, reverse=True)
    five = get("/doctors/le-minh/reviews", rating=5)
    assert 0 < five["total"] <= page["total"]
    assert {item["rating"] for item in five["items"]} == {5}


def test_services(get):
    groups = get("/services")["groups"]
    assert [group["name"] for group in groups][:2] == ["Khám bệnh", "Xét nghiệm"]
    items = {item["code"]: item for group in groups for item in group["items"]}
    assert len(items) == 31
    assert items["KB-TQ"]["bhyt"] == "no" and items["KB-THS"]["price_from"]
    assert items["MAT-THILUC"]["bhyt"] == items["RHM-NHORK"]["bhyt"] == "depends"
    found = get("/services", q="sieu am tim")["groups"]
    assert [item["code"] for group in found for item in group["items"]] == ["CDHA-SATIM"]


def test_real_guides_and_articles(get):
    bhyt = get("/guides/bhyt-2025")["body_md"]
    assert "Điều chưa xác minh" not in bhyt and "An Tâm xử lý thế nào" in bhyt
    assert get("/guides/chinh-sach-an-tam")["status"] == "approved"
    assert get("/guides/quy-trinh-kham")["sources"][0]["ref"].startswith("https://")
    articles = get("/articles")
    assert articles["total"] == 6
    assert {item["review_status"] for item in articles["items"]} == {"unreviewed"}
    slug = articles["items"][0]["slug"]
    assert get(f"/articles/{slug}")["body_md"]


def test_missing_articles_and_guides(get):
    assert get("/articles/khong-co", 404)["code"] == "NOT_FOUND"
    assert get("/guides/khong-co", 400)["code"] == "VALIDATION_ERROR"
