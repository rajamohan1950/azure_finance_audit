"""
Azure FinOps Audit - Cost Forecaster
=====================================
Projects future costs based on historical trends.
Shows before/after optimization forecasts.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional
import math


class CostForecaster:
    """
    Forecasts Azure costs using linear regression and seasonal adjustment.
    Produces before/after optimization projections.
    """

    def __init__(self, logger=None):
        self.logger = logger

    def _linear_regression(self, x: List[float], y: List[float]) -> tuple:
        """Simple linear regression. Returns (slope, intercept, r_squared)."""
        n = len(x)
        if n < 2:
            return 0, y[0] if y else 0, 0

        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(xi * yi for xi, yi in zip(x, y))
        sum_x2 = sum(xi ** 2 for xi in x)

        denom = n * sum_x2 - sum_x ** 2
        if denom == 0:
            return 0, sum_y / n, 0

        slope = (n * sum_xy - sum_x * sum_y) / denom
        intercept = (sum_y - slope * sum_x) / n

        # R-squared
        y_mean = sum_y / n
        ss_tot = sum((yi - y_mean) ** 2 for yi in y)
        ss_res = sum((yi - (slope * xi + intercept)) ** 2 for xi, yi in zip(x, y))
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0

        return slope, intercept, r_squared

    def forecast_costs(self, cost_data: Dict, months_ahead: int = 6) -> Dict:
        """
        Forecast future costs based on historical data.
        Returns month-by-month projections.
        """
        # Extract monthly totals from cost data
        monthly_costs = self._extract_monthly_totals(cost_data)

        if len(monthly_costs) < 2:
            return {
                'error': 'Insufficient historical data for forecasting',
                'data_points': len(monthly_costs)
            }

        # Sort by date
        monthly_costs.sort(key=lambda x: x['month'])

        # Prepare regression data
        x = list(range(len(monthly_costs)))
        y = [m['cost'] for m in monthly_costs]

        slope, intercept, r_squared = self._linear_regression(x, y)

        # Generate forecast
        forecast = []
        last_month = datetime.strptime(monthly_costs[-1]['month'], '%Y-%m')

        for i in range(1, months_ahead + 1):
            future_x = len(monthly_costs) - 1 + i
            projected_cost = slope * future_x + intercept
            projected_cost = max(0, projected_cost)  # No negative costs

            forecast_month = last_month + timedelta(days=31 * i)
            forecast.append({
                'month': forecast_month.strftime('%Y-%m'),
                'projected_cost': round(projected_cost, 2),
                'confidence': 'HIGH' if r_squared > 0.7 else 'MEDIUM' if r_squared > 0.4 else 'LOW',
            })

        # Calculate trend
        if len(y) >= 2:
            monthly_change = slope
            monthly_change_pct = (slope / y[-1] * 100) if y[-1] > 0 else 0
        else:
            monthly_change = 0
            monthly_change_pct = 0

        return {
            'historical': monthly_costs,
            'forecast': forecast,
            'trend': {
                'direction': 'INCREASING' if slope > 0 else 'DECREASING' if slope < 0 else 'STABLE',
                'monthly_change_inr': round(monthly_change, 2),
                'monthly_change_pct': round(monthly_change_pct, 2),
                'r_squared': round(r_squared, 4),
                'model_fit': 'GOOD' if r_squared > 0.7 else 'MODERATE' if r_squared > 0.4 else 'POOR',
            },
            'summary': {
                'current_monthly': round(y[-1], 2) if y else 0,
                'projected_3_month': round(forecast[2]['projected_cost'], 2) if len(forecast) >= 3 else None,
                'projected_6_month': round(forecast[5]['projected_cost'], 2) if len(forecast) >= 6 else None,
                'projected_annual_total': round(sum(f['projected_cost'] for f in forecast[:12]), 2),
            }
        }

    def forecast_with_optimizations(self, cost_data: Dict,
                                     optimization_results: Dict,
                                     months_ahead: int = 6) -> Dict:
        """
        Forecast with and without optimizations applied.
        Shows the delta and ROI timeline.
        """
        # Baseline forecast
        baseline = self.forecast_costs(cost_data, months_ahead)
        if 'error' in baseline:
            return baseline

        # Calculate monthly savings from optimizations
        total_monthly_savings = optimization_results.get(
            'total_estimated_monthly_savings_inr', 0)

        # Phased implementation (not all savings on day 1)
        # Month 1: 20% (quick wins), Month 2: 50%, Month 3+: 80% (conservative)
        phase_multipliers = [0.2, 0.5, 0.8] + [0.8] * (months_ahead - 3)

        optimized_forecast = []
        cumulative_savings = 0

        for i, month in enumerate(baseline.get('forecast', [])):
            multiplier = phase_multipliers[i] if i < len(phase_multipliers) else 0.8
            monthly_savings = total_monthly_savings * multiplier
            optimized_cost = max(0, month['projected_cost'] - monthly_savings)
            cumulative_savings += monthly_savings

            optimized_forecast.append({
                'month': month['month'],
                'baseline_cost': month['projected_cost'],
                'optimized_cost': round(optimized_cost, 2),
                'monthly_savings': round(monthly_savings, 2),
                'cumulative_savings': round(cumulative_savings, 2),
                'savings_pct': round(monthly_savings / month['projected_cost'] * 100, 1)
                    if month['projected_cost'] > 0 else 0,
                'phase': f'{int(multiplier * 100)}% implemented',
            })

        # Savings by priority/effort
        savings_by_effort = {'LOW': 0, 'MEDIUM': 0, 'HIGH': 0}
        for rec in optimization_results.get('recommendations', []):
            effort = rec.get('effort', 'MEDIUM')
            savings_by_effort[effort] += rec.get('estimated_monthly_savings_inr', 0)

        return {
            'baseline_forecast': baseline,
            'optimized_forecast': optimized_forecast,
            'savings_summary': {
                'total_monthly_savings_potential': total_monthly_savings,
                'total_annual_savings_potential': total_monthly_savings * 12,
                'savings_by_effort': savings_by_effort,
                'quick_wins_monthly': savings_by_effort.get('LOW', 0),
                'medium_effort_monthly': savings_by_effort.get('MEDIUM', 0),
                'high_effort_monthly': savings_by_effort.get('HIGH', 0),
                'cumulative_6_month_savings': round(cumulative_savings, 2),
            },
            'implementation_phases': [
                {
                    'phase': 1,
                    'name': 'Quick Wins',
                    'timeline': 'Week 1-2',
                    'effort': 'LOW',
                    'monthly_savings': savings_by_effort.get('LOW', 0),
                    'actions': 'Delete zombies, orphaned resources, right-size obvious cases'
                },
                {
                    'phase': 2,
                    'name': 'Medium Effort',
                    'timeline': 'Week 3-4',
                    'effort': 'MEDIUM',
                    'monthly_savings': savings_by_effort.get('MEDIUM', 0),
                    'actions': 'Reservations, tier changes, scheduling, tag governance'
                },
                {
                    'phase': 3,
                    'name': 'Architectural Changes',
                    'timeline': 'Month 2-3',
                    'effort': 'HIGH',
                    'monthly_savings': savings_by_effort.get('HIGH', 0),
                    'actions': 'Service migrations, Container Apps, network redesign'
                },
            ]
        }

    def _extract_monthly_totals(self, cost_data: Dict) -> List[Dict]:
        """Extract monthly totals from various cost data formats."""
        monthly = []

        # Try Cost Management query format
        service_data = cost_data.get('cost_by_service', {})
        if isinstance(service_data, dict):
            data = service_data.get('data', [])
            # Aggregate by month
            month_totals = {}
            for row in data:
                cost = row.get('Cost', row.get('totalCost', 0))
                # Try to find month column
                for key in ['BillingMonth', 'UsageDate', 'Month']:
                    if key in row:
                        month_key = str(row[key])[:7]  # YYYY-MM
                        month_totals[month_key] = month_totals.get(month_key, 0) + cost
                        break

            for month, total in sorted(month_totals.items()):
                monthly.append({'month': month, 'cost': total})

        # Try daily costs aggregation
        if not monthly:
            daily_data = cost_data.get('daily_costs', {})
            if isinstance(daily_data, dict):
                rows = daily_data.get('properties', {}).get('rows', [])
                month_totals = {}
                for row in rows:
                    if len(row) >= 2:
                        cost = row[0]
                        date_val = str(row[1])[:7] if len(str(row[1])) >= 7 else str(row[1])
                        # Handle numeric dates (20250101)
                        if date_val.isdigit() and len(date_val) >= 6:
                            date_val = f"{date_val[:4]}-{date_val[4:6]}"
                        month_totals[date_val] = month_totals.get(date_val, 0) + cost
                for month, total in sorted(month_totals.items()):
                    monthly.append({'month': month, 'cost': total})

        return monthly

    def generate_executive_summary(self, forecast_data: Dict,
                                    optimization_data: Dict) -> Dict:
        """Generate executive-level summary for CTO/CFO."""
        baseline = forecast_data.get('baseline_forecast', {})
        optimized = forecast_data.get('optimized_forecast', [])
        savings = forecast_data.get('savings_summary', {})
        phases = forecast_data.get('implementation_phases', [])

        current = baseline.get('summary', {}).get('current_monthly', 0)
        savings_monthly = savings.get('total_monthly_savings_potential', 0)

        return {
            'headline': f'Azure Cost Optimization: ₹{savings_monthly:,.0f}/month savings potential',
            'current_state': {
                'monthly_spend': current,
                'annual_projected': current * 12,
                'trend': baseline.get('trend', {}).get('direction', 'UNKNOWN'),
            },
            'optimized_state': {
                'monthly_spend': current - savings_monthly,
                'annual_projected': (current - savings_monthly) * 12,
                'total_savings_pct': round(savings_monthly / current * 100, 1) if current > 0 else 0,
            },
            'roi': {
                'month_1_savings': savings.get('quick_wins_monthly', 0) * 0.2,
                'month_3_savings': savings_monthly * 0.8,
                'annual_savings': savings_monthly * 12 * 0.8,
                'implementation_cost': 'Internal team effort only',
            },
            'phases': phases,
            'top_5_recommendations': optimization_data.get('recommendations', [])[:5],
        }
