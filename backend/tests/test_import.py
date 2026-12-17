from decimal import Decimal


def test_idempotent_correction(client):
    url = "/api/v1/integrations/demo"

    def report():
        return client.get("/api/v1/analytics/overview").json()

    initial = report()
    preview = client.get(url).json()
    assert preview["changed"] and not preview["history"]
    assert report() == initial
    result = client.post(url, json={}).json()
    assert result["changed"] and len(result["history"]) == 1
    assert Decimal(result["after"]["profit"]) == 620
    assert Decimal(report()["summary"]["profit"]) == 1580
    assert len(report()["sales"]) == 3
    repeat = client.post(url, json={}).json()
    assert not repeat["changed"] and repeat["history"] == result["history"]
    assert client.get(url + "?restore=true").json()["changed"]
    assert len(client.post(url, json={"restore": True}).json()["history"]) == 2
    assert report() == initial
