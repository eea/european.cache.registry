from cache_registry.api.views import ApiView


class CrashMe(ApiView):
    def get(self):
        raise RuntimeError("Crashing as requested by you")
