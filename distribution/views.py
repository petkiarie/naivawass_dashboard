# distribution/views.py

from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Sum, Avg
from django.utils import timezone

from .models import (
    DistributionRegion, Zone, DMA, DistributionMeter, DistributionMeterReading,
    BillingCycle, CustomerBillingData, DailyDistribution, MonthlyDistribution,
    RegionalDistribution, TransmissionLoss, GlobalNRWPerformance
)
from .serializers import (
    DistributionRegionSerializer, ZoneSerializer, DMASerializer,
    DistributionMeterSerializer, DistributionMeterReadingSerializer,
    BillingCycleSerializer, CustomerBillingDataSerializer,
    DailyDistributionSerializer, MonthlyDistributionSerializer,
    RegionalDistributionSerializer, TransmissionLossSerializer,
    GlobalNRWPerformanceSerializer
)


class DistributionRegionViewSet(viewsets.ModelViewSet):
    queryset = DistributionRegion.objects.all()
    serializer_class = DistributionRegionSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'code']
    ordering = ['name']
    
    @action(detail=True, methods=['get'])
    def zones(self, request, pk=None):
        """Get all zones in this region"""
        region = self.get_object()
        zones = region.zones.filter(is_active=True)
        serializer = ZoneSerializer(zones, many=True)
        return Response(serializer.data)


class ZoneViewSet(viewsets.ModelViewSet):
    queryset = Zone.objects.select_related('region').all()
    serializer_class = ZoneSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['region', 'zone_type', 'is_active']
    search_fields = ['name', 'code']
    ordering = ['region', 'name']
    
    @action(detail=True, methods=['get'])
    def performance(self, request, pk=None):
        """Get performance data for zone"""
        zone = self.get_object()
        year = request.query_params.get('year')
        month = request.query_params.get('month')
        
        queryset = zone.monthly_distribution.all()
        if year:
            queryset = queryset.filter(billing_cycle__year=year)
        if month:
            queryset = queryset.filter(billing_cycle__month=month)
        
        serializer = MonthlyDistributionSerializer(queryset, many=True)
        return Response(serializer.data)


class DMAViewSet(viewsets.ModelViewSet):
    queryset = DMA.objects.select_related('zone__region').all()
    serializer_class = DMASerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['zone', 'zone__region', 'is_active']
    search_fields = ['name', 'code']


class DistributionMeterViewSet(viewsets.ModelViewSet):
    queryset = DistributionMeter.objects.select_related('zone', 'dma').all()
    serializer_class = DistributionMeterSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['meter_location_type', 'zone', 'dma', 'is_active']
    search_fields = ['meter_number']


class DistributionMeterReadingViewSet(viewsets.ModelViewSet):
    queryset = DistributionMeterReading.objects.select_related('meter__zone').all()
    serializer_class = DistributionMeterReadingSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['meter', 'reading_date', 'is_validated', 'is_anomaly']
    ordering = ['-reading_date']


class BillingCycleViewSet(viewsets.ModelViewSet):
    queryset = BillingCycle.objects.select_related('region').all()
    serializer_class = BillingCycleSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['region', 'year', 'month', 'is_finalized']
    ordering = ['-year', '-month', 'region']
    
    @action(detail=False, methods=['get'])
    def current_cycle(self, request):
        """Get current billing cycle for a region"""
        region_id = request.query_params.get('region')
        if not region_id:
            return Response(
                {'detail': 'region parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get the most recent finalized or active cycle
        cycle = self.queryset.filter(region_id=region_id).first()
        if cycle:
            serializer = self.get_serializer(cycle)
            return Response(serializer.data)
        return Response(
            {'detail': 'No billing cycle found'},
            status=status.HTTP_404_NOT_FOUND
        )


class CustomerBillingDataViewSet(viewsets.ModelViewSet):
    queryset = CustomerBillingData.objects.select_related('zone', 'billing_cycle').all()
    serializer_class = CustomerBillingDataSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['zone', 'billing_cycle']


class DailyDistributionViewSet(viewsets.ModelViewSet):
    queryset = DailyDistribution.objects.select_related('zone').all()
    serializer_class = DailyDistributionSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['zone', 'distribution_date', 'is_validated']
    ordering = ['-distribution_date']


class MonthlyDistributionViewSet(viewsets.ModelViewSet):
    queryset = MonthlyDistribution.objects.select_related(
        'zone__region', 'billing_cycle'
    ).all()
    serializer_class = MonthlyDistributionSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = [
        'zone', 'zone__region', 'billing_cycle__year',
        'billing_cycle__month', 'is_finalized'
    ]
    ordering = ['-billing_cycle__year', '-billing_cycle__month', 'zone']
    
    @action(detail=False, methods=['get'])
    def dashboard(self, request):
        """Get distribution dashboard data"""
        year = request.query_params.get('year')
        month = request.query_params.get('month')
        region = request.query_params.get('region')
        
        queryset = self.queryset
        
        if year and month:
            queryset = queryset.filter(
                billing_cycle__year=year,
                billing_cycle__month=month
            )
        if region:
            queryset = queryset.filter(zone__region_id=region)
        
        # Aggregate data
        aggregated = queryset.aggregate(
            total_supplied=Sum('volume_supplied_m3'),
            total_billed=Sum('volume_billed_m3'),
            total_nrw=Sum('nrw_m3'),
            avg_nrw_percent=Avg('nrw_percentage')
        )
        
        return Response({
            'summary': aggregated,
            'zone_count': queryset.count(),
            'zones': MonthlyDistributionSerializer(queryset, many=True).data
        })


class RegionalDistributionViewSet(viewsets.ModelViewSet):
    queryset = RegionalDistribution.objects.select_related(
        'region', 'billing_cycle'
    ).all()
    serializer_class = RegionalDistributionSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = [
        'region', 'billing_cycle__year', 'billing_cycle__month', 'is_finalized'
    ]


class TransmissionLossViewSet(viewsets.ModelViewSet):
    queryset = TransmissionLoss.objects.select_related('billing_cycle').all()
    serializer_class = TransmissionLossSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['billing_cycle__year', 'billing_cycle__month']


class GlobalNRWPerformanceViewSet(viewsets.ModelViewSet):
    queryset = GlobalNRWPerformance.objects.select_related('billing_cycle').all()
    serializer_class = GlobalNRWPerformanceSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['billing_cycle__year', 'billing_cycle__month']