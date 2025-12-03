# production/utils.py

from django.db.models import Sum, Q
from django.utils import timezone
from datetime import datetime, timedelta
from decimal import Decimal
from .models import (
    ProductionSite, Meter, MeterReading, DailyProduction,
    MonthlyProduction, ProductionTarget, WaterQualityTest
)


def aggregate_daily_production(production_site, date):
    """
    Aggregate meter readings into daily production record for a specific date.
    
    Args:
        production_site: ProductionSite instance
        date: Date to aggregate (datetime.date object)
    
    Returns:
        DailyProduction instance or None if no readings available
    """
    # Get all active meters for this site
    water_meters = Meter.objects.filter(
        production_site=production_site,
        meter_type='WATER',
        is_active=True
    )
    
    grid_meters = Meter.objects.filter(
        production_site=production_site,
        meter_type='POWER_GRID',
        is_active=True
    )
    
    solar_meters = Meter.objects.filter(
        production_site=production_site,
        meter_type='POWER_SOLAR',
        is_active=True
    )
    
    # Get readings for this date
    water_readings = MeterReading.objects.filter(
        meter__in=water_meters,
        reading_date=date,
        is_validated=True
    )
    
    grid_readings = MeterReading.objects.filter(
        meter__in=grid_meters,
        reading_date=date,
        is_validated=True
    )
    
    solar_readings = MeterReading.objects.filter(
        meter__in=solar_meters,
        reading_date=date,
        is_validated=True
    )
    
    # Calculate totals
    water_abstracted = water_readings.aggregate(
        total=Sum('consumption')
    )['total'] or Decimal('0')
    
    power_grid = grid_readings.aggregate(
        total=Sum('consumption')
    )['total'] or Decimal('0')
    
    power_solar = solar_readings.aggregate(
        total=Sum('consumption')
    )['total'] or Decimal('0')
    
    # Check if we have complete data
    is_complete = (
        water_readings.count() == water_meters.count() and
        grid_readings.count() == grid_meters.count() and
        (solar_readings.count() == solar_meters.count() if solar_meters.exists() else True)
    )
    
    if water_abstracted == 0:
        return None
    
    # Create or update daily production record
    daily_prod, created = DailyProduction.objects.update_or_create(
        production_site=production_site,
        production_date=date,
        defaults={
            'water_abstracted_m3': water_abstracted,
            'power_grid_kwh': power_grid,
            'power_solar_kwh': power_solar,
            'is_complete': is_complete
        }
    )
    
    return daily_prod


def aggregate_monthly_production(production_site, year, month):
    """
    Aggregate daily production into monthly production record.
    
    Args:
        production_site: ProductionSite instance
        year: Year (int)
        month: Month (int, 1-12)
    
    Returns:
        MonthlyProduction instance
    """
    # Get all daily production records for this month
    daily_records = DailyProduction.objects.filter(
        production_site=production_site,
        production_date__year=year,
        production_date__month=month,
        is_validated=True
    )
    
    # Aggregate values
    aggregated = daily_records.aggregate(
        water_abstracted=Sum('water_abstracted_m3'),
        production_loss=Sum('production_loss_m3'),
        power_grid=Sum('power_grid_kwh'),
        power_solar=Sum('power_solar_kwh')
    )
    
    # Get water quality test counts for this month
    start_date = datetime(year, month, 1).date()
    if month == 12:
        end_date = datetime(year + 1, 1, 1).date() - timedelta(days=1)
    else:
        end_date = datetime(year, month + 1, 1).date() - timedelta(days=1)
    
    quality_tests = WaterQualityTest.objects.filter(
        production_site=production_site,
        test_date__gte=start_date,
        test_date__lte=end_date
    )
    
    chemical_prod = quality_tests.filter(
        test_type='CHEMICAL',
        test_location='PRODUCTION'
    ).count()
    
    biological_prod = quality_tests.filter(
        test_type='BIOLOGICAL',
        test_location='PRODUCTION'
    ).count()
    
    chemical_consumer = quality_tests.filter(
        test_type='CHEMICAL',
        test_location='CONSUMER'
    ).count()
    
    biological_consumer = quality_tests.filter(
        test_type='BIOLOGICAL',
        test_location='CONSUMER'
    ).count()
    
    # Calculate compliance percentages
    def calculate_compliance(test_type, location):
        tests = quality_tests.filter(test_type=test_type, test_location=location)
        total = tests.count()
        if total == 0:
            return Decimal('100')
        compliant = tests.filter(is_compliant=True).count()
        return Decimal(compliant / total * 100)
    
    who_chem_prod = calculate_compliance('CHEMICAL', 'PRODUCTION')
    who_bio_prod = calculate_compliance('BIOLOGICAL', 'PRODUCTION')
    who_chem_consumer = calculate_compliance('CHEMICAL', 'CONSUMER')
    who_bio_consumer = calculate_compliance('BIOLOGICAL', 'CONSUMER')
    
    # Get or create target for comparison
    try:
        target = ProductionTarget.objects.get(
            production_site=production_site,
            year=year,
            month=month
        )
    except ProductionTarget.DoesNotExist:
        target = None
    
    # Create or update monthly production record
    monthly_prod, created = MonthlyProduction.objects.update_or_create(
        production_site=production_site,
        year=year,
        month=month,
        defaults={
            'water_abstracted_m3': aggregated['water_abstracted'] or Decimal('0'),
            'production_loss_m3': aggregated['production_loss'] or Decimal('0'),
            'power_grid_kwh': aggregated['power_grid'] or Decimal('0'),
            'power_solar_kwh': aggregated['power_solar'] or Decimal('0'),
            'chemical_tests_production': chemical_prod,
            'biological_tests_production': biological_prod,
            'chemical_tests_consumer': chemical_consumer,
            'biological_tests_consumer': biological_consumer,
            'who_compliance_chemical_production': who_chem_prod,
            'who_compliance_biological_production': who_bio_prod,
            'who_compliance_chemical_consumer': who_chem_consumer,
            'who_compliance_biological_consumer': who_bio_consumer,
            'target': target,
            'closing_date': end_date
        }
    )
    
    return monthly_prod


def calculate_previous_reading(meter):
    """
    Get the most recent validated reading for a meter.
    
    Args:
        meter: Meter instance
    
    Returns:
        Decimal value of the last reading or initial_reading if no readings exist
    """
    last_reading = meter.readings.filter(is_validated=True).first()
    if last_reading:
        return last_reading.current_reading
    return meter.initial_reading


def detect_anomalous_readings(meter, threshold_percentage=50):
    """
    Detect anomalous meter readings based on consumption variance.
    
    Args:
        meter: Meter instance
        threshold_percentage: Percentage variance to flag as anomaly
    
    Returns:
        List of MeterReading instances flagged as anomalies
    """
    readings = meter.readings.filter(consumption__isnull=False).order_by('-reading_date')[:30]
    
    if readings.count() < 5:
        return []
    
    # Calculate average consumption
    consumptions = [reading.consumption for reading in readings]
    avg_consumption = sum(consumptions) / len(consumptions)
    
    if avg_consumption == 0:
        return []
    
    # Flag readings with high variance
    anomalies = []
    for reading in readings:
        variance_percent = abs(
            (reading.consumption - avg_consumption) / avg_consumption * 100
        )
        if variance_percent > threshold_percentage:
            if not reading.is_anomaly:
                reading.is_anomaly = True
                reading.save()
            anomalies.append(reading)
    
    return anomalies


def bulk_aggregate_daily_production(date):
    """
    Aggregate daily production for all active production sites for a specific date.
    
    Args:
        date: Date to aggregate (datetime.date object)
    
    Returns:
        Dictionary with results
    """
    sites = ProductionSite.objects.filter(is_active=True)
    results = {
        'successful': [],
        'failed': [],
        'no_data': []
    }
    
    for site in sites:
        try:
            daily_prod = aggregate_daily_production(site, date)
            if daily_prod:
                results['successful'].append(site.code)
            else:
                results['no_data'].append(site.code)
        except Exception as e:
            results['failed'].append({
                'site': site.code,
                'error': str(e)
            })
    
    return results


def bulk_aggregate_monthly_production(year, month):
    """
    Aggregate monthly production for all active production sites.
    
    Args:
        year: Year (int)
        month: Month (int, 1-12)
    
    Returns:
        Dictionary with results
    """
    sites = ProductionSite.objects.filter(is_active=True)
    results = {
        'successful': [],
        'failed': []
    }
    
    for site in sites:
        try:
            monthly_prod = aggregate_monthly_production(site, year, month)
            results['successful'].append(site.code)
        except Exception as e:
            results['failed'].append({
                'site': site.code,
                'error': str(e)
            })
    
    return results


def calculate_regional_summary(region, year, month):
    """
    Calculate aggregated production summary for a region.
    
    Args:
        region: Region instance
        year: Year (int)
        month: Month (int, 1-12)
    
    Returns:
        Dictionary with regional summary
    """
    sites = region.production_sites.filter(is_active=True)
    monthly_records = MonthlyProduction.objects.filter(
        production_site__in=sites,
        year=year,
        month=month
    )
    
    aggregated = monthly_records.aggregate(
        total_water_abstracted=Sum('water_abstracted_m3'),
        total_production_loss=Sum('production_loss_m3'),
        total_water_available=Sum('water_available_for_sale_m3'),
        total_power_grid=Sum('power_grid_kwh'),
        total_power_solar=Sum('power_solar_kwh'),
        total_power=Sum('total_power_kwh'),
        total_costs=Sum('total_direct_costs')
    )
    
    total_water = aggregated['total_water_abstracted'] or Decimal('0')
    total_power = aggregated['total_power'] or Decimal('0')
    total_solar = aggregated['total_power_solar'] or Decimal('0')
    
    return {
        'region': region.name,
        'period': f"{year}-{month:02d}",
        'number_of_sites': sites.count(),
        'water_abstracted_m3': total_water,
        'production_loss_m3': aggregated['total_production_loss'] or Decimal('0'),
        'production_loss_percent': (
            (aggregated['total_production_loss'] / total_water * 100)
            if total_water > 0 else Decimal('0')
        ),
        'water_available_for_sale_m3': aggregated['total_water_available'] or Decimal('0'),
        'power_consumption_kwh': total_power,
        'power_efficiency_kwh_per_m3': (
            total_power / total_water if total_water > 0 else Decimal('0')
        ),
        'solar_percentage': (
            total_solar / total_power * 100 if total_power > 0 else Decimal('0')
        ),
        'total_direct_costs': aggregated['total_costs'] or Decimal('0'),
        'cost_per_m3': (
            aggregated['total_costs'] / total_water
            if total_water > 0 else Decimal('0')
        )
    }


def compare_with_target(monthly_production):
    """
    Compare monthly production actuals with target and return variance.
    
    Args:
        monthly_production: MonthlyProduction instance
    
    Returns:
        Dictionary with comparison data
    """
    if not monthly_production.target:
        return {
            'has_target': False,
            'message': 'No target set for this period'
        }
    
    target = monthly_production.target
    
    return {
        'has_target': True,
        'water_abstraction': {
            'target': target.water_abstraction_target_m3,
            'actual': monthly_production.water_abstracted_m3,
            'variance': monthly_production.water_abstracted_m3 - target.water_abstraction_target_m3,
            'realization_percent': monthly_production.water_abstraction_realization_percent
        },
        'production_loss': {
            'target_m3': target.production_loss_target_m3,
            'actual_m3': monthly_production.production_loss_m3,
            'target_percent': target.production_loss_target_percent,
            'actual_percent': monthly_production.production_loss_percentage
        },
        'power_consumption': {
            'grid_target': target.power_grid_target_kwh,
            'grid_actual': monthly_production.power_grid_kwh,
            'solar_target': target.power_solar_target_kwh,
            'solar_actual': monthly_production.power_solar_kwh,
            'total_target': target.total_power_target_kwh,
            'total_actual': monthly_production.total_power_kwh
        },
        'efficiency': {
            'target': target.power_efficiency_target_kwh_per_m3,
            'actual': monthly_production.power_efficiency_kwh_per_m3,
            'variance': (
                monthly_production.power_efficiency_kwh_per_m3 - 
                target.power_efficiency_target_kwh_per_m3
            ) if monthly_production.power_efficiency_kwh_per_m3 and 
                 target.power_efficiency_target_kwh_per_m3 else None
        },
        'costs': {
            'power_cost_per_m3_target': target.power_cost_per_m3_target,
            'power_cost_per_m3_actual': monthly_production.power_cost_per_m3,
            'power_cost_per_kwh_target': target.power_cost_per_kwh_target,
            'power_cost_per_kwh_actual': monthly_production.power_cost_per_kwh
        }
    }


def generate_dashboard_data(year, month, region=None):
    """
    Generate comprehensive dashboard data for a specific period.
    
    Args:
        year: Year (int)
        month: Month (int, 1-12)
        region: Optional Region instance to filter by
    
    Returns:
        Dictionary with dashboard data
    """
    queryset = MonthlyProduction.objects.filter(year=year, month=month)
    
    if region:
        queryset = queryset.filter(production_site__region=region)
    
    # Site-level data
    site_data = []
    for record in queryset:
        site_data.append({
            'site_code': record.production_site.code,
            'site_name': record.production_site.name,
            'region': record.production_site.region.name,
            'water_abstracted': record.water_abstracted_m3,
            'production_loss': record.production_loss_m3,
            'production_loss_percent': record.production_loss_percentage,
            'power_consumption': record.total_power_kwh,
            'power_efficiency': record.power_efficiency_kwh_per_m3,
            'solar_percentage': record.solar_percentage,
            'total_costs': record.total_direct_costs,
            'cost_per_m3': record.total_cost_per_m3,
            'realization_percent': record.water_abstraction_realization_percent,
            'is_finalized': record.is_finalized
        })
    
    # Aggregated totals
    aggregated = queryset.aggregate(
        total_water=Sum('water_abstracted_m3'),
        total_loss=Sum('production_loss_m3'),
        total_power=Sum('total_power_kwh'),
        total_solar=Sum('power_solar_kwh'),
        total_costs=Sum('total_direct_costs')
    )
    
    total_water = aggregated['total_water'] or Decimal('0')
    total_power = aggregated['total_power'] or Decimal('0')
    
    summary = {
        'period': f"{year}-{month:02d}",
        'region': region.name if region else 'All Regions',
        'total_sites': queryset.count(),
        'total_water_abstracted': total_water,
        'total_production_loss': aggregated['total_loss'] or Decimal('0'),
        'production_loss_percentage': (
            (aggregated['total_loss'] / total_water * 100)
            if total_water > 0 else Decimal('0')
        ),
        'total_power_consumption': total_power,
        'solar_power_percentage': (
            (aggregated['total_solar'] / total_power * 100)
            if total_power > 0 else Decimal('0')
        ),
        'average_power_efficiency': (
            total_power / total_water if total_water > 0 else Decimal('0')
        ),
        'total_costs': aggregated['total_costs'] or Decimal('0'),
        'average_cost_per_m3': (
            aggregated['total_costs'] / total_water
            if total_water > 0 else Decimal('0')
        )
    }
    
    return {
        'summary': summary,
        'site_data': site_data
    }


def validate_meter_reading(meter, reading_date, current_reading):
    """
    Validate a meter reading before saving.
    
    Args:
        meter: Meter instance
        reading_date: Date of reading
        current_reading: Current meter reading value
    
    Returns:
        Dictionary with validation results
    """
    errors = []
    warnings = []
    
    # Check if reading is not less than initial reading
    if current_reading < meter.initial_reading:
        errors.append(
            f"Reading {current_reading} is less than initial reading {meter.initial_reading}"
        )
    
    # Check against previous reading
    previous = meter.readings.filter(
        reading_date__lt=reading_date
    ).first()
    
    if previous:
        if current_reading < previous.current_reading:
            errors.append(
                f"Reading {current_reading} is less than previous reading {previous.current_reading}"
            )
        
        # Check for unusual consumption
        consumption = current_reading - previous.current_reading
        days_diff = (reading_date - previous.reading_date).days
        
        if days_diff > 0:
            daily_consumption = consumption / days_diff
            
            # Get average daily consumption from last 30 days
            recent_readings = meter.readings.filter(
                consumption__isnull=False
            )[:30]
            
            if recent_readings.count() >= 5:
                avg_consumption = sum(
                    [r.consumption for r in recent_readings]
                ) / recent_readings.count()
                
                if abs(daily_consumption - avg_consumption) > avg_consumption * 0.5:
                    warnings.append(
                        f"Daily consumption {daily_consumption} varies significantly "
                        f"from average {avg_consumption}"
                    )
    
    # Check meter capacity
    if meter.capacity and current_reading > meter.capacity:
        errors.append(
            f"Reading {current_reading} exceeds meter capacity {meter.capacity}"
        )
    
    return {
        'is_valid': len(errors) == 0,
        'errors': errors,
        'warnings': warnings
    }