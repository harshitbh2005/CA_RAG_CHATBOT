from app.tools.tax_calculators import (
    calculate_capital_gains,
    calculate_hra_exemption,
    calculate_presumptive_tax,
    compare_tax_regimes,
)


def test_new_regime_ay_2026_27_rebate_up_to_12_75_lakhs():
    # Salary 12,75,000 - 75,000 std deduction = 12,00,000 taxable -> Zero tax u/s 87A
    res = compare_tax_regimes(tax_year="AY 2026-27", gross_salary=1_275_000)
    assert res["new_regime"]["taxable_income"] == 1_200_000
    assert res["new_regime"]["total_tax"] == 0.0
    assert res["recommended_regime"] == "New Tax Regime"


def test_old_regime_wins_with_heavy_deductions():
    res = compare_tax_regimes(
        tax_year="AY 2025-26",
        gross_salary=1_500_000,
        deduction_80c=150_000,
        deduction_80d=50_000,
        deduction_80ccd_1b=50_000,
        hra_exemption=240_000,
        home_loan_interest_24b=200_000,
    )
    assert res["old_regime"]["total_tax"] < res["new_regime"]["total_tax"]
    assert res["recommended_regime"] == "Old Tax Regime"
    assert res["tax_savings"] > 0


def test_hra_exemption_metro_vs_non_metro():
    metro = calculate_hra_exemption(
        basic_salary_annual=1_000_000,
        hra_received_annual=400_000,
        rent_paid_annual=360_000,
        is_metro=True,
    )
    # Min of: 400k, (360k - 100k = 260k), 500k -> 260k
    assert metro["exempt_hra"] == 260_000
    assert metro["taxable_hra"] == 140_000

    non_metro = calculate_hra_exemption(
        basic_salary_annual=1_000_000,
        hra_received_annual=450_000,
        rent_paid_annual=600_000,
        is_metro=False,
    )
    # Min of: 450k, (600k - 100k = 500k), 400k -> 400k
    assert non_metro["exempt_hra"] == 400_000


def test_capital_gains_equity_ltcg_and_stcg():
    ltcg = calculate_capital_gains(
        asset_type="listed_equity",
        purchase_price=500_000,
        sale_price=825_000,
        holding_months=18,
    )
    # Net gain = 325k; 125k exempt -> 200k @ 12.5% = 25,000 + 4% cess = 26,000
    assert ltcg["net_capital_gain"] == 325_000
    assert ltcg["taxable_gain"] == 200_000
    assert ltcg["total_tax"] == 26_000

    stcg = calculate_capital_gains(
        asset_type="listed_equity",
        purchase_price=200_000,
        sale_price=300_000,
        holding_months=6,
    )
    # 100k @ 20% = 20,000 + 4% cess = 20,800
    assert stcg["total_tax"] == 20_800


def test_presumptive_44ada_and_44ad():
    prof = calculate_presumptive_tax(scheme="44ADA", gross_receipts=4_000_000, digital_receipts_ratio=1.0)
    assert prof["eligible"] is True
    assert prof["presumptive_taxable_income"] == 2_000_000

    biz = calculate_presumptive_tax(scheme="44AD", gross_receipts=10_000_000, digital_receipts_ratio=1.0)
    assert biz["eligible"] is True
    assert biz["presumptive_taxable_income"] == 600_000
