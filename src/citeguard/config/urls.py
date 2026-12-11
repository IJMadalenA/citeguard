from django.urls import path

from citeguard.config.api import api

urlpatterns: list = [path("api/v1/", api.urls)]
