# distribution/serializers.py

from rest_framework import serializers
from .models import (
    DistributionRegion, Zone, DMA, DistributionMeter, DistributionMeterReading,
    BillingCycle, CustomerBillingData, DailyDistribution, MonthlyDistribution,
    RegionalDistribution, TransmissionLoss, GlobalNRWPerformance
)


class DistributionRegionSerializer(serializers.ModelSerializer):
    production_region_name = serializers.CharField(
        source='production_region.name',
        read_only=True,
        allow_null=True
    )
    zone_count = serializers.SerializerMethodField()
    
    class Meta:
        model = DistributionRegion
        fields = [
            'id', 'name', 'code', 'description', 'production_region',
            'production_region_name', 'default_billing_day', 'zone_count',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def get_zone_count(self, obj):
        return obj.zones.filter(is_active=True).count()


class DMASerializer(serializers.ModelSerializer):
    zone_name = serializers.CharField(source='zone.name', read_only=True)
    
    class Meta:
        model = DMA
        fields = [
            'id', 'zone', 'zone_name', 'name', 'code', 'description',
            'number_of_connections', 'average_pressure_bar',
            'expected_daily_consumption_m3', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class ZoneSerializer(serializers.ModelSerializer):
    region_name = serializers.CharField(source='region.name', read_only=True)
    dma_count = serializers.SerializerMethodField()
    dmas = DMASerializer(many=True, read_only=True)
    
    class Meta:
        model = Zone
        fields = [
            'id', 'region', 'region_name', 'name', 'code', 'description',
            'zone_type', 'estimated_population', 'number_of_connections',
            'area_km2', 'dma_count', 'dmas', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def get_dma_count(self, obj):
        return obj.dmas.filter(is_active=True).count()


class DistributionMeterSerializer(serializers.ModelSerializer):
    zone_name = serializers.CharField(source='zone.name', read_only=True, allow_null=True)
    dma_name = serializers.CharField(source='dma.name', read_only=True, allow_null=True)
    meter_location_display = serializers.CharField(
        source='get_meter_location_type_display',
        read_only=True
    )
    
    class Meta:
        model = DistributionMeter
        fields = [
            'id', 'meter_location_type', 'meter_location_display',
            'zone', 'zone_name', 'dma', 'dma_name', 'meter_number',
            'manufacturer', 'model', 'diameter_mm', 'is_active',
            'installation_date', 'last_calibration_date',
            'next_calibration_date', 'initial_reading', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class DistributionMeterReadingSerializer(serializers.ModelSerializer):
    meter_number = serializers.CharField(source='meter.meter_number', read_only=True)
    zone_name = serializers.CharField(source='meter.zone.name', read_only=True, allow_null=True)
    
    class Meta:
        model = DistributionMeterReading
        fields = [
            'id', 'meter', 'meter_number', 'zone_name', 'reading_date',
            'reading_time', 'current_reading', 'previous_reading',
            'volume_supplied', 'read_by', 'reading_method',
            'is_validated', 'is_anomaly', 'validated_by', 'validated_at',
            'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['volume_supplied', 'created_at', 'updated_at']


class BillingCycleSerializer(serializers.ModelSerializer):
    region_name = serializers.CharField(source='region.name', read_only=True)
    number_of_days = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = BillingCycle
        fields = [
            'id', 'region', 'region_name', 'year', 'month',
            'start_date', 'end_date', 'number_of_days',
            'billing_run_date', 'is_finalized', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class CustomerBillingDataSerializer(serializers.ModelSerializer):
    zone_name = serializers.CharField(source='zone.name', read_only=True)
    billing_cycle_details = BillingCycleSerializer(source='billing_cycle', read_only=True)
    
    class Meta:
        model = CustomerBillingData
        fields = [
            'id', 'zone', 'zone_name', 'billing_cycle', 'billing_cycle_details',
            'total_volume_billed_m3', 'number_of_bills_generated',
            'number_of_active_connections', 'total_revenue', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class DailyDistributionSerializer(serializers.ModelSerializer):
    zone_name = serializers.CharField(source='zone.name', read_only=True)
    zone_code = serializers.CharField(source='zone.code', read_only=True)
    
    class Meta:
        model = DailyDistribution
        fields = [
            'id', 'zone', 'zone_name', 'zone_code', 'distribution_date',
            'volume_supplied_m3', 'volume_billed_m3', 'nrw_m3',
            'nrw_percentage', 'is_complete', 'is_validated', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['nrw_m3', 'nrw_percentage', 'created_at', 'updated_at']


class MonthlyDistributionSerializer(serializers.ModelSerializer):
    zone_name = serializers.CharField(source='zone.name', read_only=True)
    zone_code = serializers.CharField(source='zone.code', read_only=True)
    region_name = serializers.CharField(source='zone.region.name', read_only=True)
    billing_cycle_details = BillingCycleSerializer(source='billing_cycle', read_only=True)
    
    class Meta:
        model = MonthlyDistribution
        fields = [
            'id', 'zone', 'zone_name', 'zone_code', 'region_name',
            'billing_cycle', 'billing_cycle_details',
            'volume_supplied_m3', 'volume_billed_m3', 'nrw_m3', 'nrw_percentage',
            'nrw_target_percentage', 'volume_supplied_target_m3',
            'volume_supplied_realization_percent', 'nrw_realization_percent',
            'is_finalized', 'finalized_by', 'finalized_at',
            'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'nrw_m3', 'nrw_percentage', 'volume_supplied_realization_percent',
            'nrw_realization_percent', 'created_at', 'updated_at'
        ]


class RegionalDistributionSerializer(serializers.ModelSerializer):
    region_name = serializers.CharField(source='region.name', read_only=True)
    billing_cycle_details = BillingCycleSerializer(source='billing_cycle', read_only=True)
    
    class Meta:
        model = RegionalDistribution
        fields = [
            'id', 'region', 'region_name', 'billing_cycle', 'billing_cycle_details',
            'volume_supplied_m3', 'volume_billed_m3', 'nrw_m3', 'nrw_percentage',
            'nrw_target_percentage', 'is_finalized', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['nrw_m3', 'nrw_percentage', 'created_at', 'updated_at']


class TransmissionLossSerializer(serializers.ModelSerializer):
    billing_cycle_details = BillingCycleSerializer(source='billing_cycle', read_only=True)
    production_region_name = serializers.CharField(
        source='production_region.name',
        read_only=True,
        allow_null=True
    )
    
    class Meta:
        model = TransmissionLoss
        fields = [
            'id', 'billing_cycle', 'billing_cycle_details',
            'production_region', 'production_region_name',
            'water_available_from_production_m3',
            'water_available_to_distribution_m3',
            'transmission_loss_m3', 'transmission_loss_percentage',
            'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'transmission_loss_m3', 'transmission_loss_percentage',
            'created_at', 'updated_at'
        ]


class GlobalNRWPerformanceSerializer(serializers.ModelSerializer):
    billing_cycle_details = BillingCycleSerializer(source='billing_cycle', read_only=True)
    
    class Meta:
        model = GlobalNRWPerformance
        fields = [
            'id', 'billing_cycle', 'billing_cycle_details',
            'water_available_for_sale_m3', 'volume_billed_to_customers_m3',
            'global_nrw_m3', 'global_nrw_percentage',
            'transmission_loss_percentage', 'regional_nrw_percentage',
            'global_nrw_target_percentage', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'global_nrw_m3', 'global_nrw_percentage',
            'created_at', 'updated_at'
        ]