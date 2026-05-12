from datetime import timedelta

from django.db.models import FloatField, Prefetch
from django.db.models.expressions import RawSQL
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics
from rest_framework.authentication import TokenAuthentication

from .filters import RideFilter
from .models import Ride, RideEvent
from .pagination import StandardResultsPagination
from .permissions import IsAdminRole
from .serializers import RideListSerializer

# Haversine formula — calculates distance in km between a reference GPS point
# and each ride's pickup location. Column names match the actual DB column names.
_HAVERSINE_SQL = """
    6371 * 2 * ASIN(SQRT(
        POWER(SIN(RADIANS(%s - pickup_latitude) / 2), 2)
      + COS(RADIANS(pickup_latitude))
      * COS(RADIANS(%s))
      * POWER(SIN(RADIANS(%s - pickup_longitude) / 2), 2)
    ))
"""


class RideListView(generics.ListAPIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAdminRole]
    serializer_class = RideListSerializer
    pagination_class = StandardResultsPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = RideFilter

    def get_queryset(self):
        cutoff = timezone.now() - timedelta(hours=24)

        # Prefetch only last-24h events for all rides on this page in a single IN-query.
        # to_attr name must match the serializer field name exactly.
        todays_events_prefetch = Prefetch(
            'events',
            queryset=RideEvent.objects.filter(created_at__gte=cutoff).order_by('created_at'),
            to_attr='todays_ride_events',
        )

        # select_related → single JOIN for both rider and driver (Query 1)
        # prefetch_related → one IN-query for today's events (Query 2)
        # COUNT(*) for pagination adds Query 3 — total: 3 queries
        qs = (
            Ride.objects
            .select_related('id_rider', 'id_driver')
            .prefetch_related(todays_events_prefetch)
        )

        sort = self.request.query_params.get('sort', 'pickup_time')
        lat = self.request.query_params.get('lat')
        lon = self.request.query_params.get('lon')

        if sort == 'distance' and lat is not None and lon is not None:
            try:
                lat_f = float(lat)
                lon_f = float(lon)
            except ValueError:
                return qs.order_by('pickup_time')

            qs = qs.annotate(
                distance=RawSQL(
                    _HAVERSINE_SQL,
                    (lat_f, lat_f, lon_f),
                    output_field=FloatField(),
                )
            ).order_by('distance')
        else:
            qs = qs.order_by('pickup_time')

        return qs
