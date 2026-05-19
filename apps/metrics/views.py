from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST


def metrics_view(request):
    """Expose Prometheus metrics at /metrics. Protected by Bearer token."""
    token = getattr(settings, "METRICS_TOKEN", "")
    if token:
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header.startswith("Bearer ") or auth_header[7:] != token:
            return HttpResponseForbidden("Forbidden")

    data = generate_latest()
    return HttpResponse(data, content_type=CONTENT_TYPE_LATEST)
