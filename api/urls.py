from django.urls import path

from .views import RideListView

urlpatterns = [
    path('rides/', RideListView.as_view(), name='ride-list'),
]
