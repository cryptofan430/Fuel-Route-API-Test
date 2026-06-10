from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import TemplateView
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from routing.serializers import RouteRequestSerializer
from routing.services.route_planner import RoutePlannerError, plan_route


@method_decorator(ensure_csrf_cookie, name="dispatch")
class MapViewerView(TemplateView):
    template_name = "routing/map_viewer.html"


class RoutePlanView(APIView):
    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = plan_route(
                start_location=serializer.validated_data["start"],
                end_location=serializer.validated_data["finish"],
            )
        except RoutePlannerError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(result, status=status.HTTP_200_OK)