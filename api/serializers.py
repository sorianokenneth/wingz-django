from rest_framework import serializers

from .models import Ride, RideEvent, User


class UserBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id_user', 'first_name', 'last_name', 'email', 'phone_number', 'role']


class RideEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = RideEvent
        fields = ['id_ride_event', 'description', 'created_at']


class RideListSerializer(serializers.ModelSerializer):
    rider = UserBriefSerializer(source='id_rider', read_only=True)
    driver = UserBriefSerializer(source='id_driver', read_only=True)
    # Reads from the pre-fetched 'todays_ride_events' attribute set by Prefetch(to_attr=...)
    todays_ride_events = RideEventSerializer(many=True, read_only=True)

    class Meta:
        model = Ride
        fields = [
            'id_ride',
            'status',
            'pickup_time',
            'pickup_latitude',
            'pickup_longitude',
            'dropoff_latitude',
            'dropoff_longitude',
            'rider',
            'driver',
            'todays_ride_events',
        ]
