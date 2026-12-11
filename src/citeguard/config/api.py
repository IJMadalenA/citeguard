"""Django Ninja API instance wiring every feature router."""

from ninja import NinjaAPI

from citeguard.features.health.api import router as health_router

api = NinjaAPI()
api.add_router("/health", health_router)
