from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.marketplace.matching import recommend_matches
from apps.marketplace.serializers.public import PublicFirmCardSerializer, PublicLawyerCardSerializer


class MatchRequestSerializer(serializers.Serializer):
    description = serializers.CharField(min_length=20, max_length=4000)
    practice_area = serializers.CharField(required=False, allow_blank=True, max_length=140)
    county = serializers.CharField(required=False, allow_blank=True, max_length=140)
    language = serializers.CharField(required=False, allow_blank=True, max_length=140)
    remote = serializers.BooleanField(required=False, allow_null=True)
    pro_bono = serializers.BooleanField(required=False, allow_null=True)


class MarketplaceMatchView(APIView):
    """Suggest filters and explainable matches without retaining the narrative."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'marketplace_match'

    def post(self, request):
        serializer = MatchRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = recommend_matches(**serializer.validated_data)
        rendered = []
        for match in result.pop('matches'):
            item = match['item']
            card = PublicLawyerCardSerializer if hasattr(item, 'professional_kind') else PublicFirmCardSerializer
            rendered.append({
                'professional': card(item, context={'request': request}).data,
                'reasons': match['reasons'],
            })
        return Response({**result, 'matches': rendered})


__all__ = ['MarketplaceMatchView']