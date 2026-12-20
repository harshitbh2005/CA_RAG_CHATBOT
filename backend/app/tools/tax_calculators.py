from typing import Any


def _compute_slab_tax(income: float, slabs: list[tuple[float, float]]) -> tuple[float, list[dict[str, Any]]]:
    """Compute progressive slab tax given sorted (upper_bound, rate) pairs."""
    tax = 0.0
    prev_limit = 0.0
    breakdown: list[dict[str, Any]] = []

    for upper, rate in slabs:
        if income <= prev_limit:
            break
        taxable_in_slab = min(income, upper) - prev_limit
        slab_tax = taxable_in_slab * rate
        tax += slab_tax
        breakdown.append({
            "from": round(prev_limit, 2),
            "to": "Above" if upper == float("inf") else round(upper, 2),
            "rate_pct": round(rate * 100, 2),
            "taxable_amount": round(taxable_in_slab, 2),
            "tax": round(slab_tax, 2),
        })
        prev_limit = upper

    return round(tax, 2), breakdown


def _compute_surcharge(income: float, base_tax: float, is_new_regime: bool) -> float:
    """Compute Indian Income Tax surcharge with marginal relief."""
    if income <= 5_000_000 or base_tax <= 0:
        return 0.0

    thresholds = [
        (50_000_000, 0.25 if is_new_regime else 0.37),
        (20_000_000, 0.25),
        (10_000_000, 0.15),
        (5_000_000, 0.10),
    ]
    for limit, rate in thresholds:
        if income > limit:
            raw_surcharge = base_tax * rate
            # Marginal relief: total tax + surcharge cannot exceed (tax at threshold + excess income)
            excess_income = income - limit
            if raw_surcharge > excess_income:
                return round(max(0.0, excess_income), 2)
            return round(raw_surcharge, 2)
    return 0.0


def compare_tax_regimes(
    tax_year: str = "AY 2026-27",
    gross_salary: float = 0.0,
    other_income: float = 0.0,
    age_category: str = "below_60",
    deduction_80c: float = 0.0,
    deduction_80d: float = 0.0,
    deduction_80ccd_1b: float = 0.0,
    hra_exemption: float = 0.0,
    home_loan_interest_24b: float = 0.0,
    employer_nps_80ccd_2: float = 0.0,
) -> dict[str, Any]:
    """Compare Old vs New Tax Regime for Indian salaried/individual taxpayers."""
    total_gross = gross_salary + other_income

    # --- OLD REGIME ---
    old_std_deduction = min(50_000.0, gross_salary) if gross_salary > 0 else 0.0
    capped_80c = min(deduction_80c, 150_000.0)
    capped_80d = min(deduction_80d, 100_000.0)
    capped_80ccd_1b = min(deduction_80ccd_1b, 50_000.0)
    capped_24b = min(home_loan_interest_24b, 200_000.0)

    old_total_deductions = (
        old_std_deduction
        + hra_exemption
        + capped_80c
        + capped_80d
        + capped_80ccd_1b
        + capped_24b
        + employer_nps_80ccd_2
    )
    old_taxable = max(0.0, total_gross - old_total_deductions)

    if age_category == "super_senior_80_plus":
        old_slabs = [(500_000, 0.0), (1_000_000, 0.20), (float("inf"), 0.30)]
    elif age_category == "senior_60_80":
        old_slabs = [(300_000, 0.0), (500_000, 0.05), (1_000_000, 0.20), (float("inf"), 0.30)]
    else:
        old_slabs = [(250_000, 0.0), (500_000, 0.05), (1_000_000, 0.20), (float("inf"), 0.30)]

    old_slab_tax, old_breakdown = _compute_slab_tax(old_taxable, old_slabs)
    old_rebate = min(old_slab_tax, 12_500.0) if old_taxable <= 500_000 else 0.0
    old_after_rebate = max(0.0, old_slab_tax - old_rebate)
    old_surcharge = _compute_surcharge(old_taxable, old_after_rebate, is_new_regime=False)
    old_cess = round((old_after_rebate + old_surcharge) * 0.04, 2)
    old_total_tax = round(old_after_rebate + old_surcharge + old_cess, 2)

    # --- NEW REGIME (Sec 115BAC) ---
    new_std_deduction = min(75_000.0, gross_salary) if gross_salary > 0 else 0.0
    new_total_deductions = new_std_deduction + employer_nps_80ccd_2
    new_taxable = max(0.0, total_gross - new_total_deductions)

    if tax_year == "AY 2025-26":
        new_slabs = [
            (300_000, 0.0),
            (700_000, 0.05),
            (1_000_000, 0.10),
            (1_200_000, 0.15),
            (1_500_000, 0.20),
            (float("inf"), 0.30),
        ]
        rebate_limit = 700_000.0
        max_rebate = 25_000.0
    else:
        # AY 2026-27 / Tax Year 2026-27 (Finance Act 2025 slabs)
        new_slabs = [
            (400_000, 0.0),
            (800_000, 0.05),
            (1_200_000, 0.10),
            (1_600_000, 0.15),
            (2_000_000, 0.20),
            (2_400_000, 0.25),
            (float("inf"), 0.30),
        ]
        rebate_limit = 1_200_000.0
        max_rebate = 60_000.0

    new_slab_tax, new_breakdown = _compute_slab_tax(new_taxable, new_slabs)
    if new_taxable <= rebate_limit:
        new_rebate = min(new_slab_tax, max_rebate)
        new_after_rebate = max(0.0, new_slab_tax - new_rebate)
    else:
        # Marginal relief u/s 87A just above threshold
        excess_over_limit = new_taxable - rebate_limit
        if new_slab_tax > excess_over_limit:
            new_rebate = round(new_slab_tax - excess_over_limit, 2)
            new_after_rebate = round(excess_over_limit, 2)
        else:
            new_rebate = 0.0
            new_after_rebate = new_slab_tax

    new_surcharge = _compute_surcharge(new_taxable, new_after_rebate, is_new_regime=True)
    new_cess = round((new_after_rebate + new_surcharge) * 0.04, 2)
    new_total_tax = round(new_after_rebate + new_surcharge + new_cess, 2)

    recommended = "New Tax Regime" if new_total_tax <= old_total_tax else "Old Tax Regime"
    savings = round(abs(old_total_tax - new_total_tax), 2)

    tips: list[str] = []
    if employer_nps_80ccd_2 == 0 and gross_salary > 1_000_000:
        tips.append("Consider Employer NPS contribution u/s 80CCD(2) (up to 14% of Basic+DA in New Regime) to lower taxable income in both regimes.")
    if recommended == "New Tax Regime" and (deduction_80c + deduction_80d + hra_exemption) > 0:
        tips.append("Even with your deductions, the New Tax Regime yields lower tax due to wider slabs and Rs. 75,000 standard deduction.")
    if recommended == "Old Tax Regime" and capped_80ccd_1b < 50_000:
        tips.append("You can still invest up to Rs. 50,000 in NPS Tier-I u/s 80CCD(1B) to save additional tax under the Old Regime.")

    return {
        "tax_year": tax_year,
        "gross_income": round(total_gross, 2),
        "recommended_regime": recommended,
        "tax_savings": savings,
        "old_regime": {
            "total_deductions": round(old_total_deductions, 2),
            "taxable_income": round(old_taxable, 2),
            "slab_tax": old_slab_tax,
            "rebate_87a": round(old_rebate, 2),
            "surcharge": old_surcharge,
            "cess_4pct": old_cess,
            "total_tax": old_total_tax,
            "effective_rate_pct": round((old_total_tax / total_gross * 100) if total_gross else 0.0, 2),
            "breakdown": old_breakdown,
        },
        "new_regime": {
            "total_deductions": round(new_total_deductions, 2),
            "taxable_income": round(new_taxable, 2),
            "slab_tax": new_slab_tax,
            "rebate_87a": round(new_rebate, 2),
            "surcharge": new_surcharge,
            "cess_4pct": new_cess,
            "total_tax": new_total_tax,
            "effective_rate_pct": round((new_total_tax / total_gross * 100) if total_gross else 0.0, 2),
            "breakdown": new_breakdown,
        },
        "ca_planning_tips": tips,
    }


def calculate_hra_exemption(
    basic_salary_annual: float,
    hra_received_annual: float,
    rent_paid_annual: float,
    da_annual: float = 0.0,
    is_metro: bool = True,
) -> dict[str, Any]:
    """Calculate HRA exemption under Section 10(13A) & Rule 2A."""
    salary_base = basic_salary_annual + da_annual
    cond_1_actual_hra = hra_received_annual
    cond_2_rent_minus_10pct = max(0.0, rent_paid_annual - 0.10 * salary_base)
    metro_pct = 0.50 if is_metro else 0.40
    cond_3_salary_pct = metro_pct * salary_base

    exempt_hra = round(min(cond_1_actual_hra, cond_2_rent_minus_10pct, cond_3_salary_pct), 2)
    taxable_hra = round(max(0.0, hra_received_annual - exempt_hra), 2)

    return {
        "section": "Section 10(13A) & Rule 2A (Old Regime Only)",
        "salary_base": round(salary_base, 2),
        "city_category": "Metro (50%)" if is_metro else "Non-Metro (40%)",
        "components": {
            "actual_hra_received": round(cond_1_actual_hra, 2),
            "rent_minus_10pct_salary": round(cond_2_rent_minus_10pct, 2),
            "salary_percentage_cap": round(cond_3_salary_pct, 2),
        },
        "exempt_hra": exempt_hra,
        "taxable_hra": taxable_hra,
        "landlord_pan_required": rent_paid_annual > 100_000,
    }


def calculate_capital_gains(
    asset_type: str,
    purchase_price: float,
    sale_price: float,
    holding_months: int,
    transfer_expenses: float = 0.0,
    other_ltcg_equity_this_year: float = 0.0,
) -> dict[str, Any]:
    """Estimate Indian Capital Gains classification and base tax (post Finance Act 2024)."""
    net_gain = round(sale_price - purchase_price - transfer_expenses, 2)

    ltcg_threshold_months = 12 if asset_type == "listed_equity" else 24
    is_debt_mf = asset_type == "debt_mf"
    is_long_term = (not is_debt_mf) and (holding_months > ltcg_threshold_months)

    if net_gain <= 0:
        return {
            "asset_type": asset_type,
            "classification": "Long-Term Capital Loss" if is_long_term else "Short-Term Capital Loss",
            "net_capital_gain": net_gain,
            "taxable_gain": 0.0,
            "base_tax": 0.0,
            "cess_4pct": 0.0,
            "total_tax": 0.0,
            "note": "Capital losses can be carried forward for up to 8 assessment years if ITR is filed on time u/s 139(1).",
        }

    tax_rate_label = "Slab Rate"
    taxable_gain = net_gain
    base_tax = 0.0

    if asset_type == "listed_equity":
        if is_long_term:
            remaining_exemption = max(0.0, 125_000.0 - other_ltcg_equity_this_year)
            taxable_gain = max(0.0, net_gain - remaining_exemption)
            base_tax = taxable_gain * 0.125
            tax_rate_label = "12.5% u/s 112A (after Rs. 1.25L annual exemption)"
        else:
            base_tax = net_gain * 0.20
            tax_rate_label = "20% u/s 111A"
    elif is_debt_mf:
        tax_rate_label = "Slab Rate u/s 50AA (Deemed STCG; assume 30% illustration)"
        base_tax = net_gain * 0.30
    else:
        if is_long_term:
            base_tax = net_gain * 0.125
            tax_rate_label = "12.5% u/s 112 (without indexation)"
        else:
            tax_rate_label = "Slab Rate (assume 30% illustration)"
            base_tax = net_gain * 0.30

    cess = round(base_tax * 0.04, 2)
    return {
        "asset_type": asset_type,
        "classification": "Long-Term Capital Gain (LTCG)" if is_long_term else "Short-Term Capital Gain (STCG)",
        "holding_months": holding_months,
        "net_capital_gain": net_gain,
        "taxable_gain": round(taxable_gain, 2),
        "applicable_rate": tax_rate_label,
        "base_tax": round(base_tax, 2),
        "cess_4pct": cess,
        "total_tax": round(base_tax + cess, 2),
        "exemption_options": (
            ["Section 54 (reinvest in residential house)", "Section 54EC (5-year NHAI/REC bonds up to Rs. 50L)"]
            if asset_type == "real_estate" and is_long_term
            else []
        ),
    }


def calculate_presumptive_tax(
    scheme: str,
    gross_receipts: float,
    digital_receipts_ratio: float = 1.0,
    declared_profit_rate: float | None = None,
) -> dict[str, Any]:
    """Compute presumptive taxable income under Section 44AD or Section 44ADA."""
    cash_ratio = 1.0 - digital_receipts_ratio

    if scheme == "44ADA":
        max_limit = 7_500_000.0 if cash_ratio <= 0.05 else 5_000_000.0
        eligible = gross_receipts <= max_limit
        min_rate = 0.50
        effective_rate = max(min_rate, declared_profit_rate) if declared_profit_rate is not None else min_rate
        presumptive_income = round(gross_receipts * effective_rate, 2)
        section_note = "Section 44ADA (Specified Professionals: 50% minimum deemed profit)"
    else:
        max_limit = 30_000_000.0 if cash_ratio <= 0.05 else 20_000_000.0
        eligible = gross_receipts <= max_limit
        digital_part = gross_receipts * digital_receipts_ratio
        cash_part = gross_receipts * cash_ratio
        if declared_profit_rate is not None:
            min_blended = 0.06 * digital_receipts_ratio + 0.08 * cash_ratio
            effective_rate = max(min_blended, declared_profit_rate)
            presumptive_income = round(gross_receipts * effective_rate, 2)
        else:
            presumptive_income = round(digital_part * 0.06 + cash_part * 0.08, 2)
            effective_rate = (presumptive_income / gross_receipts) if gross_receipts else 0.06
        section_note = "Section 44AD (Eligible Businesses: 6% digital / 8% cash)"

    return {
        "scheme": scheme,
        "section": section_note,
        "gross_receipts": round(gross_receipts, 2),
        "turnover_limit": max_limit,
        "eligible": eligible,
        "effective_profit_rate_pct": round(effective_rate * 100, 2),
        "presumptive_taxable_income": presumptive_income,
        "advance_tax_rule": "100% of advance tax payable in a single installment by 15th March of the financial year.",
    }
