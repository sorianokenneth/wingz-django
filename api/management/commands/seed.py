from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta

from api.models import User, Ride, RideEvent


class Command(BaseCommand):
    help = 'Seed the database with sample data for testing'

    def handle(self, *args, **kwargs):
        self.stdout.write('Seeding database...')

        # Clear existing non-admin data
        RideEvent.objects.all().delete()
        Ride.objects.all().delete()
        User.objects.filter(role__in=['rider', 'driver']).delete()

        # Create drivers
        driver1 = User.objects.create_user(
            email='chris.h@wingz.com', password='pass123',
            first_name='Chris', last_name='H', role='driver',
            phone_number='+14155550001',
        )
        driver2 = User.objects.create_user(
            email='howard.y@wingz.com', password='pass123',
            first_name='Howard', last_name='Y', role='driver',
            phone_number='+14155550002',
        )
        driver3 = User.objects.create_user(
            email='randy.w@wingz.com', password='pass123',
            first_name='Randy', last_name='W', role='driver',
            phone_number='+14155550003',
        )

        # Create riders
        rider1 = User.objects.create_user(
            email='john.doe@wingz.com', password='pass123',
            first_name='John', last_name='Doe', role='rider',
            phone_number='+14155550101',
        )
        rider2 = User.objects.create_user(
            email='jane.smith@wingz.com', password='pass123',
            first_name='Jane', last_name='Smith', role='rider',
            phone_number='+14155550102',
        )

        # Create rides
        now = timezone.now()

        ride1 = Ride.objects.create(
            status='en-route',
            id_rider=rider1, id_driver=driver1,
            pickup_latitude=37.7749, pickup_longitude=-122.4194,
            dropoff_latitude=37.8044, dropoff_longitude=-122.2712,
            pickup_time=now - timedelta(hours=1),
        )
        ride2 = Ride.objects.create(
            status='pickup',
            id_rider=rider2, id_driver=driver2,
            pickup_latitude=40.7128, pickup_longitude=-74.0060,
            dropoff_latitude=40.7306, dropoff_longitude=-73.9352,
            pickup_time=now - timedelta(hours=2),
        )
        ride3 = Ride.objects.create(
            status='dropoff',
            id_rider=rider1, id_driver=driver3,
            pickup_latitude=34.0522, pickup_longitude=-118.2437,
            dropoff_latitude=34.0622, dropoff_longitude=-118.2537,
            pickup_time=now - timedelta(hours=3),
        )
        ride4 = Ride.objects.create(
            status='en-route',
            id_rider=rider2, id_driver=driver1,
            pickup_latitude=41.8781, pickup_longitude=-87.6298,
            dropoff_latitude=41.8827, dropoff_longitude=-87.6233,
            pickup_time=now - timedelta(hours=4),
        )
        ride5 = Ride.objects.create(
            status='pickup',
            id_rider=rider1, id_driver=driver2,
            pickup_latitude=29.7604, pickup_longitude=-95.3698,
            dropoff_latitude=29.7704, dropoff_longitude=-95.3598,
            pickup_time=now - timedelta(hours=5),
        )

        # Create ride events (within last 24h — will appear in todays_ride_events)
        RideEvent.objects.create(id_ride=ride1, description='Status changed to pickup')
        RideEvent.objects.create(id_ride=ride1, description='Status changed to dropoff')
        RideEvent.objects.create(id_ride=ride2, description='Status changed to pickup')
        RideEvent.objects.create(id_ride=ride3, description='Status changed to pickup')
        RideEvent.objects.create(id_ride=ride3, description='Status changed to dropoff')
        RideEvent.objects.create(id_ride=ride4, description='Status changed to pickup')
        RideEvent.objects.create(id_ride=ride5, description='Status changed to pickup')
        RideEvent.objects.create(id_ride=ride5, description='Status changed to dropoff')

        # Create an old event (older than 24h — will NOT appear in todays_ride_events)
        old_event = RideEvent.objects.create(
            id_ride=ride1, description='Status changed to pickup'
        )
        RideEvent.objects.filter(pk=old_event.pk).update(
            created_at=now - timedelta(hours=30)
        )

        self.stdout.write(self.style.SUCCESS(
            f'\nSeeding complete!'
            f'\n  Users   : {User.objects.count()} (1 admin + 3 drivers + 2 riders)'
            f'\n  Rides   : {Ride.objects.count()}'
            f'\n  Events  : {RideEvent.objects.count()} (1 older than 24h)'
        ))
