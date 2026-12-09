"""Aikatietojen tulkinta."""
from datetime import datetime, timezone

from custom_components.telia_prepaid import api


def test_to_datetime_variants():
    utc = timezone.utc
    assert api._to_datetime("2027-10-16T21:00:00.000Z") == datetime(2027, 10, 16, 21, tzinfo=utc)
    assert api._to_datetime("$D2027-10-16T21:00:00.000Z") == datetime(2027, 10, 16, 21, tzinfo=utc)
    assert api._to_datetime("2027-10-16T21:00:00") == datetime(2027, 10, 16, 21, tzinfo=utc)
    assert api._to_datetime("2027-10-17T00:00:00+03:00") == datetime(2027, 10, 16, 21, tzinfo=utc)
    # pelkkä päivä = päivän alku Suomen aikaa (talviaika +02, kesäaika +03)
    assert api._to_datetime("2027-02-01") == datetime(2027, 1, 31, 22, tzinfo=utc)
    assert api._to_datetime("17.10.2027") == datetime(2027, 10, 16, 21, tzinfo=utc)
    assert api._to_datetime("ei päivä") is None
    assert api._to_datetime(None) is None


def test_days_remaining_uses_finnish_calendar_days():
    sub = api.Subscription(number="040", valid_until=datetime(2027, 10, 16, 21, tzinfo=timezone.utc))
    assert sub.valid_until_local.strftime("%d.%m.%Y %H:%M") == "17.10.2027 00:00"
    # 18.10.2026 klo 20.59 UTC = 23.59 Suomessa -> vielä 18.10.
    assert sub.days_remaining(datetime(2026, 10, 18, 20, 59, tzinfo=timezone.utc)) == 364
    # 18.10.2026 klo 21.01 UTC = 19.10. 00.01 Suomessa
    assert sub.days_remaining(datetime(2026, 10, 18, 21, 1, tzinfo=timezone.utc)) == 363
    assert sub.days_remaining(datetime(2027, 10, 17, 10, tzinfo=timezone.utc)) == 0


def test_mask_hides_personal_data_but_keeps_balances():
    page = (
        '1:{"msisdn":"358408179596","displayName":"Veikon liittymä","email":"veikko@example.com",'
        '"balanceInEuros":11.41,"expiryDateUtc":"2027-10-16T21:00:00.000Z","ulmId":42522967}'
        "\nSoita numeroon 0401234567 tai +358501234567"
    )
    masked = api.mask(page)
    for secret in ("358408179596", "Veikon", "veikko@", "0401234567", "358501234567"):
        assert secret not in masked
    assert '"balanceInEuros":11.41' in masked
    assert "2027-10-16T21:00:00.000Z" in masked
    assert "42522967" in masked
    assert "987654321" not in api.mask('{"lastStep":true,"userId":987654321}')


def test_next_local_midnight():
    from custom_components.telia_prepaid.sensor import next_local_midnight

    utc = timezone.utc
    # kesäaika (+03) ja talviaika (+02)
    assert next_local_midnight(datetime(2026, 10, 18, 20, 59, tzinfo=utc)) == datetime(
        2026, 10, 18, 21, 0, 2, tzinfo=utc
    )
    assert next_local_midnight(datetime(2026, 12, 1, 12, 0, tzinfo=utc)) == datetime(
        2026, 12, 1, 22, 0, 2, tzinfo=utc
    )


def test_parse_maintenance_page():
    from . import mock_server

    title, ends_at = api.parse_maintenance_page(mock_server.MAINTENANCE_HTML)
    assert title == "Huoltotyö Prepaid-palveluissa"
    # 10.12.2026 klo 8.00 Suomen aikaa (talviaika +02)
    assert ends_at == datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)
    assert api.parse_maintenance_page("<html>ei tietoja</html>") == (None, None)
