# distribution/utils.py

from django.db.models import Sum
from datetime import datetime, timedelta
from decimal import Decimal
from .models import (
    Zone, DistributionMeter, DistributionMeterReading, BillingCycle,
    CustomerBillingData, DailyDistribution, MonthlyDistribution,
    RegionalDistribution, TransmissionLoss, GlobalNRWPerformance
)
from production.models import MonthlyProduction


def aggregate_daily_distribution(zone, date):
    """
    Aggregate meter readings into daily distribution record for a zone.
    
    Args:
        zone: Zone instance
        date: Date to aggregate (datetime.date object)
    
    Returns:
        DailyDistribution instance or None
    """
    # Get all active meters for this zone
    zone_meters = DistributionMeter.objects.filter(
        zone=zone,
        is_active=True
    )
    
    # Get readings for this date
    readings = DistributionMeterReading.objects.filter(
        meter__in=zone_meters,
        reading_date=date,
        is_validated=True
    )
    
    # Calculate total volume supplied
    volume_supplied = readings.aggregate(
        total=Sum('volume_supplied')
    )['total'] or Decimal('0')
    
    if volume_supplied == 0:
        return None
    
    # Check if complete
    is_complete = readings.count() == zone_meters.count()
    
    # Create or update daily distribution record
    daily_dist, created = DailyDistribution.objects.update_or_create(
        zone=zone,
        distribution_date=date,
        defaults={
            'volume_supplied_m3': volume_supplied,
            'is_complete': is_complete
        }
    )
    
    return daily_dist


def aggregate_monthly_distribution(zone, billing_cycle):
    """
    Aggregate daily distribution and billing data into monthly record.
    
    Args:
        zone: Zone instance
        billing_cycle: BillingCycle instance
    
    Returns:
        MonthlyDistribution instance
    """
    # Get daily distribution records for this billing cycle
    daily_records = DailyDistribution.objects.filter(
        zone=zone,
        distribution_date__gte=billing_cycle.start_date,
        distribution_date__lte=billing_cycle.end_date,
        is_validated=True
    )
    
    # Aggregate volumes
    aggregated = daily_records.aggregate(
        volume_supplied=Sum('volume_supplied_m3')
    )
    
    volume_supplied = aggregated['volume_supplied'] or Decimal('0')
    
    # Get customer billing data for this cycle
    try:
        billing_data = CustomerBillingData.objects.get(
            zone=zone,
            billing_cycle=billing_cycle
        )
        volume_billed = billing_data.total_volume_billed_m3
    except CustomerBillingData.DoesNotExist:
        volume_billed = Decimal('0')
    
    # Create or update monthly distribution record
    monthly_dist, created = MonthlyDistribution.objects.update_or_create(
        zone=zone,
        billing_cycle=billing_cycle,
        defaults={
            'volume_supplied_m3': volume_supplied,
            'volume_billed_m3': volume_billed
        }
    )
    
    return monthly_dist


def aggregate_regional_distribution(region, billing_cycle):
    """
    Aggregate all zones in a region for a billing cycle.
    
    Args:
        region: DistributionRegion instance
        billing_cycle: BillingCycle instance
    
    Returns:
        RegionalDistribution instance
    """
    # Get all zones in region
    zones = region.zones.filter(is_active=True)
    
    # Get monthly distribution for all zones
    monthly_records = MonthlyDistribution.objects.filter(
        zone__in=zones,
        billing_cycle=billing_cycle
    )
    
    # Aggregate
    aggregated = monthly_records.aggregate(
        volume_supplied=Sum('volume_supplied_m3'),
        volume_billed=Sum('volume_billed_m3')
    )
    
    # Create or update regional distribution
    regional_dist, created = RegionalDistribution.objects.update_or_create(
        region=region,
        billing_cycle=billing_cycle,
        defaults={
            'volume_supplied_m3': aggregated['volume_supplied'] or Decimal('0'),
            'volume_billed_m3': aggregated['volume_billed'] or Decimal('0')
        }
    )
    
    return regional_dist


def calculate_transmission_loss(billing_cycle):
    """
    Calculate transmission loss between production and distribution.
    
    Args:
        billing_cycle: BillingCycle instance
    
    Returns:
        TransmissionLoss instance or None
    """
    # Get production data for this period
    production_data = MonthlyProduction.objects.filter(
        start_date__lte=billing_cycle.end_date,
        closing_date__gte=billing_cycle.start_date
    ).aggregate(
        total_available=Sum('water_available_for_sale_m3')
    )
    
    water_from_production = production_data['total_available'] or Decimal('0')
    
    if water_from_production == 0:
        return None
    
    # Get total volume supplied to distribution network
    regional_data = RegionalDistribution.objects.filter(
        billing_cycle=billing_cycle
    ).aggregate(
        total_supplied=Sum('volume_supplied_m3')
    )
    
    water_to_distribution = regional_data['total_supplied'] or Decimal('0')
    
    # Create or update transmission loss record
    trans_loss, created = TransmissionLoss.objects.update_or_create(
        billing_cycle=billing_cycle,
        defaults={
            'water_available_from_production_m3': water_from_production,
            'water_available_to_distribution_m3': water_to_distribution
        }
    )
    
    return trans_loss


def calculate_global_nrw(billing_cycle):
    """
    Calculate overall system NRW performance.
    
    Args:
        billing_cycle: BillingCycle instance
    
    Returns:
        GlobalNRWPerformance instance
    """
    # Get production data
    production_data = MonthlyProduction.objects.filter(
        start_date__lte=billing_cycle.end_date,
        closing_date__gte=billing_cycle.start_date
    ).aggregate(
        total_available=Sum('water_available_for_sale_m3')
    )
    
    water_available = production_data['total_available'] or Decimal('0')
    
    # Get total billed to customers
    billing_data = CustomerBillingData.objects.filter(
        billing_cycle=billing_cycle
    ).aggregate(
        total_billed=Sum('total_volume_billed_m3')
    )
    
    volume_billed = billing_data['total_billed'] or Decimal('0')
    
    # Get transmission loss and regional NRW
    try:
        trans_loss = TransmissionLoss.objects.get(billing_cycle=billing_cycle)
        transmission_loss_pct = trans_loss.transmission_loss_percentage
    except TransmissionLoss.DoesNotExist:
        transmission_loss_pct = None
    
    regional_data = RegionalDistribution.objects.filter(
        billing_cycle=billing_cycle
    ).aggregate(
        avg_nrw=Sum('nrw_m3'),
        total_supplied=Sum('volume_supplied_m3')
    )
    
    if regional_data['total_supplied'] and regional_data['total_supplied'] > 0:
        regional_nrw_pct = (
            regional_data['avg_nrw'] / regional_data['total_supplied'] * 100
        )
    else:
        regional_nrw_pct = None
    
    # Create or update global NRW record
    global_nrw, created = GlobalNRWPerformance.objects.update_or_create(
        billing_cycle=billing_cycle,
        defaults={
            'water_available_for_sale_m3': water_available,
            'volume_billed_to_customers_m3': volume_billed,
            'transmission_loss_percentage': transmission_loss_pct,
            'regional_nrw_percentage': regional_nrw_pct
        }
    )
    
    return global_nrw


def bulk_aggregate_monthly_distribution(billing_cycle):
    """
    Aggregate monthly distribution for all zones in a billing cycle.
    
    Args:
        billing_cycle: BillingCycle instance
    
    Returns:
        Dictionary with results
    """
    zones = billing_cycle.region.zones.filter(is_active=True)
    results = {
        'successful': [],
        'failed': []
    }
    
    for zone in zones:
        try:
            aggregate_monthly_distribution(zone, billing_cycle)
            results['successful'].append(zone.code)
        except Exception as e:
            results['failed'].append({
                'zone': zone.code,
                'error': str(e)
            })
    
    return results


def generate_distribution_dashboard(billing_cycle, region=None):
    """
    Generate comprehensive distribution dashboard data.
    
    Args:
        billing_cycle: BillingCycle instance
        region: Optional DistributionRegion instance
    
    Returns:
        Dictionary with dashboard data
    """
    # Filter by region if specified
    if region:
        zones = region.zones.filter(is_active=True)
    else:
        zones = Zone.objects.filter(is_active=True)
    
    # Get monthly distribution for all zones
    monthly_records = MonthlyDistribution.objects.filter(
        zone__in=zones,
        billing_cycle=billing_cycle
    ).select_related('zone__region')
    
    # Zone-level data
    zone_data = []
    for record in monthly_records:
        zone_data.append({
            'zone_code': record.zone.code,
            'zone_name': record.zone.name,
            'region': record.zone.region.name,
            'volume_supplied': record.volume_supplied_m3,
            'volume_billed': record.volume_billed_m3,
            'nrw_m3': record.nrw_m3,
            'nrw_percentage': record.nrw_percentage,
            'nrw_target': record.nrw_target_percentage,
            'volume_supplied_realization': record.volume_supplied_realization_percent,
            'is_finalized': record.is_finalized
        })
    
    # Regional summaries
    regional_summaries = []
    for region_obj in zones.values('region').distinct():
        region_records = monthly_records.filter(zone__region_id=region_obj['region'])
        aggregated = region_records.aggregate(
            total_supplied=Sum('volume_supplied_m3'),
            total_billed=Sum('volume_billed_m3'),
            total_nrw=Sum('nrw_m3')
        )
        
        total_supplied = aggregated['total_supplied'] or Decimal('0')
        nrw_pct = (
            (aggregated['total_nrw'] / total_supplied * 100)
            if total_supplied > 0 else Decimal('0')
        )
        
        regional_summaries.append({
            'region': region_obj['region'],
            'volume_supplied': total_supplied,
            'volume_billed': aggregated['total_billed'] or Decimal('0'),
            'nrw_percentage': nrw_pct,
            'zone_count': region_records.count()
        })
    
    # Overall totals
    overall = monthly_records.aggregate(
        total_supplied=Sum('volume_supplied_m3'),
        total_billed=Sum('volume_billed_m3'),
        total_nrw=Sum('nrw_m3')
    )
    
    total_supplied = overall['total_supplied'] or Decimal('0')
    overall_nrw_pct = (
        (overall['total_nrw'] / total_supplied * 100)
        if total_supplied > 0 else Decimal('0')
    )
    
    # Get global NRW if available
    try:
        global_nrw = GlobalNRWPerformance.objects.get(billing_cycle=billing_cycle)
        global_data = {
            'water_available': global_nrw.water_available_for_sale_m3,
            'volume_billed': global_nrw.volume_billed_to_customers_m3,
            'global_nrw_percentage': global_nrw.global_nrw_percentage,
            'transmission_loss_percentage': global_nrw.transmission_loss_percentage
        }
    except GlobalNRWPerformance.DoesNotExist:
        global_data = None
    
    return {
        'billing_cycle': {
            'year': billing_cycle.year,
            'month': billing_cycle.month,
            'start_date': billing_cycle.start_date,
            'end_date': billing_cycle.end_date,
            'days': billing_cycle.number_of_days
        },
        'summary': {
            'total_zones': monthly_records.count(),
            'volume_supplied': total_supplied,
            'volume_billed': overall['total_billed'] or Decimal('0'),
            'nrw_m3': overall['total_nrw'] or Decimal('0'),
            'nrw_percentage': overall_nrw_pct
        },
        'global_nrw': global_data,
        'regional_summaries': regional_summaries,
        'zone_data': zone_data
    }


def calculate_previous_meter_reading(meter):
    """
    Get the most recent validated reading for a distribution meter.
    
    Args:
        meter: DistributionMeter instance
    
    Returns:
        Decimal value of the last reading or initial_reading
    """
    last_reading = meter.readings.filter(is_validated=True).first()
    if last_reading:
        return last_reading.current_reading
    return meter.initial_reading


def detect_distribution_anomalies(meter, threshold_percentage=50):
    """
    Detect anomalous distribution meter readings.
    
    Args:
        meter: DistributionMeter instance
        threshold_percentage: Percentage variance to flag as anomaly
    
    Returns:
        List of DistributionMeterReading instances flagged as anomalies
    """
    readings = meter.readings.filter(
        volume_supplied__isnull=False
    ).order_by('-reading_date')[:30]
    
    if readings.count() < 5:
        return []
    
    # Calculate average volume
    volumes = [reading.volume_supplied for reading in readings]
    avg_volume = sum(volumes) / len(volumes)
    
    if avg_volume == 0:
        return []
    
    # Flag readings with high variance
    anomalies = []
    for reading in readings:
        variance_percent = abs(
            (reading.volume_supplied - avg_volume) / avg_volume * 100
        )
        if variance_percent > threshold_percentage:
            if not reading.is_anomaly:
                reading.is_anomaly = True
                reading.save()
            anomalies.append(reading)
    
    return anomalies


def compare_zones_performance(billing_cycle, zone_type=None):
    """
    Compare NRW performance across zones.
    
    Args:
        billing_cycle: BillingCycle instance
        zone_type: Optional filter by zone type
    
    Returns:
        List of zone performance comparisons
    """
    queryset = MonthlyDistribution.objects.filter(
        billing_cycle=billing_cycle
    ).select_related('zone')
    
    if zone_type:
        queryset = queryset.filter(zone__zone_type=zone_type)
    
    comparisons = []
    for record in queryset:
        comparisons.append({
            'zone_code': record.zone.code,
            'zone_name': record.zone.name,
            'zone_type': record.zone.zone_type,
            'nrw_percentage': record.nrw_percentage,
            'nrw_target': record.nrw_target_percentage,
            'performance_vs_target': (
                record.nrw_realization_percent
                if record.nrw_realization_percent else None
            ),
            'volume_supplied_realization': record.volume_supplied_realization_percent
        })
    
    # Sort by NRW percentage (lower is better)
    comparisons.sort(key=lambda x: x['nrw_percentage'] or 100)
    
    return comparisons


def calculate_nrw_trend(zone, number_of_cycles=6):
    """
    Calculate NRW trend for a zone over multiple billing cycles.
    
    Args:
        zone: Zone instance
        number_of_cycles: Number of recent cycles to analyze
    
    Returns:
        Dictionary with trend data
    """
    records = MonthlyDistribution.objects.filter(
        zone=zone
    ).order_by(
        '-billing_cycle__year', '-billing_cycle__month'
    )[:number_of_cycles]
    
    if not records:
        return None
    
    trend_data = []
    for record in reversed(list(records)):
        trend_data.append({
            'period': f"{record.billing_cycle.year}-{record.billing_cycle.month:02d}",
            'nrw_percentage': record.nrw_percentage,
            'volume_supplied': record.volume_supplied_m3,
            'volume_billed': record.volume_billed_m3
        })
    
    # Calculate average and trend
    nrw_values = [d['nrw_percentage'] for d in trend_data if d['nrw_percentage']]
    avg_nrw = sum(nrw_values) / len(nrw_values) if nrw_values else 0
    
    # Simple trend: compare first and last
    if len(nrw_values) >= 2:
        trend = 'improving' if nrw_values[-1] < nrw_values[0] else 'worsening'
        change = nrw_values[-1] - nrw_values[0]
    else:
        trend = 'stable'
        change = 0
    
    return {
        'zone': zone.name,
        'trend_data': trend_data,
        'average_nrw': avg_nrw,
        'trend': trend,
        'change': change
    }