from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import Ride, RideEvent, User

RIDES_URL = '/api/rides/'


def make_user(email, role='rider', first='Test', last='User', password='pass'):
    return User.objects.create_user(
        email=email, password=password,
        first_name=first, last_name=last, role=role,
    )


def make_ride(rider, driver, status='en-route', lat=37.77, lon=-122.41, pickup_time=None):
    if pickup_time is None:
        pickup_time = timezone.now()
    return Ride.objects.create(
        status=status,
        id_rider=rider,
        id_driver=driver,
        pickup_latitude=lat,
        pickup_longitude=lon,
        dropoff_latitude=lat + 0.1,
        dropoff_longitude=lon + 0.1,
        pickup_time=pickup_time,
    )


class AuthenticationTests(TestCase):
    def test_unauthenticated_returns_401(self):
        resp = APIClient().get(RIDES_URL)
        self.assertEqual(resp.status_code, 401)

    def test_non_admin_role_returns_403(self):
        rider = make_user('rider@test.com', role='rider')
        token = Token.objects.create(user=rider)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        resp = client.get(RIDES_URL)
        self.assertEqual(resp.status_code, 403)

    def test_admin_role_returns_200(self):
        admin = make_user('admin@test.com', role='admin')
        token = Token.objects.create(user=admin)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        resp = client.get(RIDES_URL)
        self.assertEqual(resp.status_code, 200)


class RideListTests(TestCase):
    def setUp(self):
        self.admin = make_user('admin@test.com', role='admin')
        self.token = Token.objects.create(user=self.admin)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        self.rider = make_user('rider@test.com', role='rider')
        self.driver = make_user('driver@test.com', role='driver')

    def test_returns_paginated_list(self):
        make_ride(self.rider, self.driver)
        resp = self.client.get(RIDES_URL)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('results', resp.data)
        self.assertIn('count', resp.data)
        self.assertEqual(resp.data['count'], 1)

    def test_ride_contains_rider_and_driver(self):
        make_ride(self.rider, self.driver)
        resp = self.client.get(RIDES_URL)
        ride = resp.data['results'][0]
        self.assertEqual(ride['rider']['email'], self.rider.email)
        self.assertEqual(ride['driver']['email'], self.driver.email)

    def test_ride_contains_todays_ride_events_field(self):
        make_ride(self.rider, self.driver)
        resp = self.client.get(RIDES_URL)
        ride = resp.data['results'][0]
        self.assertIn('todays_ride_events', ride)

    def test_filter_by_status(self):
        make_ride(self.rider, self.driver, status='en-route')
        make_ride(self.rider, self.driver, status='pickup')
        resp = self.client.get(RIDES_URL + '?status=en-route')
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(resp.data['results'][0]['status'], 'en-route')

    def test_filter_by_rider_email(self):
        rider2 = make_user('rider2@test.com', role='rider')
        make_ride(self.rider, self.driver)
        make_ride(rider2, self.driver)
        resp = self.client.get(RIDES_URL + f'?rider_email={self.rider.email}')
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(resp.data['results'][0]['rider']['email'], self.rider.email)

    def test_sort_by_pickup_time_default(self):
        t1 = timezone.now() - timedelta(hours=2)
        t2 = timezone.now() - timedelta(hours=1)
        make_ride(self.rider, self.driver, pickup_time=t2)
        make_ride(self.rider, self.driver, pickup_time=t1)
        resp = self.client.get(RIDES_URL)
        times = [r['pickup_time'] for r in resp.data['results']]
        self.assertLessEqual(times[0], times[1])

    def test_sort_by_distance(self):
        # Ride far from San Francisco (New York area)
        make_ride(self.rider, self.driver, lat=40.71, lon=-74.00)
        # Ride close to San Francisco
        make_ride(self.rider, self.driver, lat=37.78, lon=-122.42)
        resp = self.client.get(RIDES_URL + '?sort=distance&lat=37.77&lon=-122.41')
        self.assertEqual(resp.status_code, 200)
        results = resp.data['results']
        # The SF ride should come first (closer distance)
        self.assertAlmostEqual(results[0]['pickup_latitude'], 37.78, places=1)
        self.assertAlmostEqual(results[1]['pickup_latitude'], 40.71, places=1)

    def test_sort_distance_invalid_coords_falls_back(self):
        make_ride(self.rider, self.driver)
        resp = self.client.get(RIDES_URL + '?sort=distance&lat=bad&lon=coords')
        self.assertEqual(resp.status_code, 200)

    def test_pagination_page_size(self):
        for _ in range(5):
            make_ride(self.rider, self.driver)
        resp = self.client.get(RIDES_URL + '?page_size=2')
        self.assertEqual(len(resp.data['results']), 2)
        self.assertEqual(resp.data['count'], 5)


class TodaysRideEventsTests(TestCase):
    def setUp(self):
        self.admin = make_user('admin@test.com', role='admin')
        self.token = Token.objects.create(user=self.admin)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        self.rider = make_user('rider@test.com', role='rider')
        self.driver = make_user('driver@test.com', role='driver')

    def test_only_last_24h_events_returned(self):
        ride = make_ride(self.rider, self.driver)
        # Recent event — should appear
        RideEvent.objects.create(id_ride=ride, description='Recent event')
        # Old event — manually backdate to 25 hours ago
        old = RideEvent.objects.create(id_ride=ride, description='Old event')
        RideEvent.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(hours=25)
        )
        resp = self.client.get(RIDES_URL)
        descriptions = [e['description'] for e in resp.data['results'][0]['todays_ride_events']]
        self.assertIn('Recent event', descriptions)
        self.assertNotIn('Old event', descriptions)

    def test_zero_events_when_none_in_last_24h(self):
        ride = make_ride(self.rider, self.driver)
        old = RideEvent.objects.create(id_ride=ride, description='Old event')
        RideEvent.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(hours=25)
        )
        resp = self.client.get(RIDES_URL)
        self.assertEqual(resp.data['results'][0]['todays_ride_events'], [])


class QueryCountTests(TestCase):
    """Verify the ride list endpoint uses at most 4 DB queries (including token lookup)."""

    def setUp(self):
        self.admin = make_user('admin@test.com', role='admin')
        self.token = Token.objects.create(user=self.admin)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        rider = make_user('rider@test.com', role='rider')
        driver = make_user('driver@test.com', role='driver')
        for _ in range(5):
            make_ride(rider, driver)

    def test_query_count_is_at_most_4(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as ctx:
            resp = self.client.get(RIDES_URL)
        self.assertEqual(resp.status_code, 200)
        # token lookup (1) + COUNT (1) + rides+users JOIN (1) + events prefetch (1) = 4
        self.assertLessEqual(len(ctx.captured_queries), 4)
