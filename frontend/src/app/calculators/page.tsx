"use client";

import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Calculator, CheckCircle2, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";

type TabId = "regime" | "hra" | "capgains" | "presumptive";

const formatINR = (val: number) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(val);

export default function CalculatorsPage() {
  const [tab, setTab] = useState<TabId>("regime");

  // Regime Compare state
  const [taxYear, setTaxYear] = useState("AY 2026-27");
  const [grossSalary, setGrossSalary] = useState(1800000);
  const [otherIncome, setOtherIncome] = useState(50000);
  const [ded80c, setDed80c] = useState(150000);
  const [ded80d, setDed80d] = useState(25000);
  const [dedNps1b, setDedNps1b] = useState(50000);
  const [hraExempt, setHraExempt] = useState(180000);
  const [homeLoan24b, setHomeLoan24b] = useState(0);
  const [empNps2, setEmpNps2] = useState(0);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [regimeResult, setRegimeResult] = useState<any>(null);

  // HRA state
  const [basicSal, setBasicSal] = useState(900000);
  const [hraRec, setHraRec] = useState(360000);
  const [rentPaid, setRentPaid] = useState(300000);
  const [isMetro, setIsMetro] = useState(true);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [hraResult, setHraResult] = useState<any>(null);

  // Capital Gains state
  const [assetType, setAssetType] = useState("listed_equity");
  const [purchasePrice, setPurchasePrice] = useState(500000);
  const [salePrice, setSalePrice] = useState(950000);
  const [holdingMonths, setHoldingMonths] = useState(18);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [cgResult, setCgResult] = useState<any>(null);

  // Presumptive Tax state
  const [scheme, setScheme] = useState<"44ADA" | "44AD">("44ADA");
  const [receipts, setReceipts] = useState(4500000);
  const [digitalRatio, setDigitalRatio] = useState(1.0);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [presResult, setPresResult] = useState<any>(null);

  const runRegimeCompare = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch("/api/calculators/regime-compare", {
      method: "POST",
      body: JSON.stringify({
        tax_year: taxYear,
        gross_salary: grossSalary,
        other_income: otherIncome,
        deduction_80c: ded80c,
        deduction_80d: ded80d,
        deduction_80ccd_1b: dedNps1b,
        hra_exemption: hraExempt,
        home_loan_interest_24b: homeLoan24b,
        employer_nps_80ccd_2: empNps2,
      }),
    });
    setRegimeResult(res);
  };

  const runHra = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch("/api/calculators/hra", {
      method: "POST",
      body: JSON.stringify({
        basic_salary_annual: basicSal,
        hra_received_annual: hraRec,
        rent_paid_annual: rentPaid,
        is_metro: isMetro,
      }),
    });
    setHraResult(res);
  };

  const runCapGains = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch("/api/calculators/capital-gains", {
      method: "POST",
      body: JSON.stringify({
        asset_type: assetType,
        purchase_price: purchasePrice,
        sale_price: salePrice,
        holding_months: holdingMonths,
      }),
    });
    setCgResult(res);
  };

  const runPresumptive = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch("/api/calculators/presumptive", {
      method: "POST",
      body: JSON.stringify({
        scheme,
        gross_receipts: receipts,
        digital_receipts_ratio: digitalRatio,
      }),
    });
    setPresResult(res);
  };

  const chartData = regimeResult
    ? [
        {
          name: "Old Regime",
          TaxableIncome: regimeResult.old_regime.taxable_income,
          TotalTax: regimeResult.old_regime.total_tax,
        },
        {
          name: "New Regime",
          TaxableIncome: regimeResult.new_regime.taxable_income,
          TotalTax: regimeResult.new_regime.total_tax,
        },
      ]
    : [];

  return (
    <div className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Calculator className="h-6 w-6 text-indigo-800" />
          <span>Deterministic CA Tax Calculators</span>
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          The exact Python calculation tools invoked by the LangGraph CA agent—zero LLM math hallucinations.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { id: "regime", label: "Old vs New Regime" },
          { id: "hra", label: "HRA Exemption (Sec 10(13A))" },
          { id: "capgains", label: "Capital Gains (111A/112A)" },
          { id: "presumptive", label: "Presumptive Tax (44AD/44ADA)" },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as TabId)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              tab === t.id
                ? "bg-indigo-900 text-white"
                : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-100"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "regime" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <form onSubmit={runRegimeCompare} className="lg:col-span-5 bg-white border border-slate-200 rounded-2xl p-5 space-y-3.5 shadow-2xs">
            <h2 className="font-semibold text-slate-900">Income & Deduction Inputs</h2>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Tax Year</label>
              <select
                value={taxYear}
                onChange={(e) => setTaxYear(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="AY 2026-27">AY 2026-27 (Budget 2025 Slabs)</option>
                <option value="AY 2025-26">AY 2025-26</option>
                <option value="Tax Year 2026-27">Tax Year 2026-27 (Income-tax Act 2025)</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <NumberInput label="Gross Salary (₹)" value={grossSalary} onChange={setGrossSalary} />
              <NumberInput label="Other Income (₹)" value={otherIncome} onChange={setOtherIncome} />
              <NumberInput label="Sec 80C (max 1.5L)" value={ded80c} onChange={setDed80c} />
              <NumberInput label="Sec 80D Health" value={ded80d} onChange={setDed80d} />
              <NumberInput label="Sec 80CCD(1B) NPS" value={dedNps1b} onChange={setDedNps1b} />
              <NumberInput label="HRA Exemption" value={hraExempt} onChange={setHraExempt} />
              <NumberInput label="Sec 24(b) Home Loan" value={homeLoan24b} onChange={setHomeLoan24b} />
              <NumberInput label="Employer NPS 80CCD(2)" value={empNps2} onChange={setEmpNps2} />
            </div>
            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-indigo-900 hover:bg-indigo-800 text-white text-sm font-medium"
            >
              Compare Old vs New Regime
            </button>
          </form>

          <div className="lg:col-span-7 space-y-4">
            {regimeResult ? (
              <>
                <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <CheckCircle2 className="h-6 w-6 text-emerald-700 shrink-0" />
                    <div>
                      <p className="text-xs font-semibold uppercase text-emerald-800">Recommended Option</p>
                      <p className="text-lg font-bold text-emerald-950">{regimeResult.recommended_regime}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-xs text-emerald-800">Annual Tax Savings</p>
                    <p className="text-xl font-bold text-emerald-900">{formatINR(regimeResult.tax_savings)}</p>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <RegimeCard title="Old Tax Regime" data={regimeResult.old_regime} />
                  <RegimeCard title="New Tax Regime (115BAC)" data={regimeResult.new_regime} />
                </div>

                <div className="bg-white border border-slate-200 rounded-2xl p-4">
                  <h3 className="text-sm font-semibold text-slate-800 mb-3">Visual Tax Comparison (₹)</h3>
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="name" />
                        <YAxis />
                        <Tooltip formatter={(v) => formatINR(Number(v))} />
                        <Bar dataKey="TotalTax" name="Total Tax Payable" fill="#1e3a8a" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {regimeResult.ca_planning_tips?.length > 0 && (
                  <div className="bg-indigo-50/70 border border-indigo-200 rounded-2xl p-4 space-y-1.5">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-indigo-900">
                      <Sparkles className="h-4 w-4" />
                      <span>CA Tax Planning Tips</span>
                    </div>
                    {regimeResult.ca_planning_tips.map((tip: string) => (
                      <p key={tip} className="text-xs text-indigo-950 leading-relaxed">• {tip}</p>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <div className="bg-white border border-dashed border-slate-300 rounded-2xl p-10 text-center text-sm text-slate-500">
                Enter salary & deduction inputs and click <strong>Compare Old vs New Regime</strong>.
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "hra" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <form onSubmit={runHra} className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3.5">
            <h2 className="font-semibold text-slate-900">HRA Exemption (Section 10(13A))</h2>
            <NumberInput label="Annual Basic + DA (₹)" value={basicSal} onChange={setBasicSal} />
            <NumberInput label="Annual HRA Received (₹)" value={hraRec} onChange={setHraRec} />
            <NumberInput label="Annual Rent Paid (₹)" value={rentPaid} onChange={setRentPaid} />
            <label className="flex items-center gap-2 text-sm text-slate-700 pt-1">
              <input type="checkbox" checked={isMetro} onChange={(e) => setIsMetro(e.target.checked)} />
              <span>Metro City (Delhi, Mumbai, Kolkata, Chennai — 50%)</span>
            </label>
            <button type="submit" className="w-full py-2.5 rounded-xl bg-indigo-900 text-white text-sm font-medium">
              Calculate HRA Exemption
            </button>
          </form>
          <JsonResultCard title="HRA Calculation Result" data={hraResult} />
        </div>
      )}

      {tab === "capgains" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <form onSubmit={runCapGains} className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3.5">
            <h2 className="font-semibold text-slate-900">Capital Gains Estimator</h2>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Asset Class</label>
              <select
                value={assetType}
                onChange={(e) => setAssetType(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="listed_equity">Listed Equity / Equity Mutual Funds</option>
                <option value="real_estate">Real Estate (Land / Building)</option>
                <option value="unlisted_shares">Unlisted Shares</option>
                <option value="gold">Gold / Physical Gold</option>
                <option value="debt_mf">Debt Mutual Funds (Sec 50AA)</option>
              </select>
            </div>
            <NumberInput label="Purchase Price (₹)" value={purchasePrice} onChange={setPurchasePrice} />
            <NumberInput label="Sale Price (₹)" value={salePrice} onChange={setSalePrice} />
            <NumberInput label="Holding Period (Months)" value={holdingMonths} onChange={setHoldingMonths} />
            <button type="submit" className="w-full py-2.5 rounded-xl bg-indigo-900 text-white text-sm font-medium">
              Estimate Capital Gains Tax
            </button>
          </form>
          <JsonResultCard title="Capital Gains Breakdown" data={cgResult} />
        </div>
      )}

      {tab === "presumptive" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <form onSubmit={runPresumptive} className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3.5">
            <h2 className="font-semibold text-slate-900">Presumptive Taxation (44AD / 44ADA)</h2>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Section</label>
              <select
                value={scheme}
                onChange={(e) => setScheme(e.target.value as "44ADA" | "44AD")}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="44ADA">Section 44ADA — Professionals / Freelancers (50%)</option>
                <option value="44AD">Section 44AD — Small Businesses (6% Digital / 8% Cash)</option>
              </select>
            </div>
            <NumberInput label="Annual Gross Receipts (₹)" value={receipts} onChange={setReceipts} />
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Digital Receipts Ratio ({Math.round(digitalRatio * 100)}%)
              </label>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={digitalRatio}
                onChange={(e) => setDigitalRatio(parseFloat(e.target.value))}
                className="w-full"
              />
            </div>
            <button type="submit" className="w-full py-2.5 rounded-xl bg-indigo-900 text-white text-sm font-medium">
              Compute Presumptive Income
            </button>
          </form>
          <JsonResultCard title="Presumptive Taxation Result" data={presResult} />
        </div>
      )}
    </div>
  );
}

function NumberInput({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number;
  onChange: (n: number) => void;
}) {
  return (
    <div>
      <label className="block text-xs font-medium text-slate-600 mb-1">{label}</label>
      <input
        type="number"
        min={0}
        value={value}
        onChange={(e) => onChange(Number(e.target.value) || 0)}
        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
      />
    </div>
  );
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function RegimeCard({ title, data }: { title: string; data: any }) {
  return (
    <div className="bg-white border border-slate-200 rounded-2xl p-4 space-y-2 text-sm">
      <h3 className="font-semibold text-slate-900">{title}</h3>
      <div className="flex justify-between text-slate-600">
        <span>Deductions</span>
        <span className="font-medium text-slate-900">{formatINR(data.total_deductions)}</span>
      </div>
      <div className="flex justify-between text-slate-600">
        <span>Taxable Income</span>
        <span className="font-medium text-slate-900">{formatINR(data.taxable_income)}</span>
      </div>
      <div className="flex justify-between text-slate-600">
        <span>Base Slab Tax</span>
        <span className="font-medium text-slate-900">{formatINR(data.slab_tax)}</span>
      </div>
      <div className="flex justify-between text-slate-600">
        <span>Rebate u/s 87A</span>
        <span className="font-medium text-emerald-700">-{formatINR(data.rebate_87a)}</span>
      </div>
      <div className="flex justify-between text-slate-600">
        <span>4% Cess + Surcharge</span>
        <span className="font-medium text-slate-900">{formatINR(data.cess_4pct + data.surcharge)}</span>
      </div>
      <div className="pt-2 border-t border-slate-100 flex justify-between font-bold text-indigo-900 text-base">
        <span>Total Tax</span>
        <span>{formatINR(data.total_tax)}</span>
      </div>
    </div>
  );
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function JsonResultCard({ title, data }: { title: string; data: any }) {
  return (
    <div className="bg-white border border-slate-200 rounded-2xl p-5">
      <h3 className="font-semibold text-slate-900 mb-3">{title}</h3>
      {data ? (
        <pre className="text-xs font-mono bg-slate-50 border border-slate-200 rounded-xl p-4 overflow-x-auto whitespace-pre-wrap text-slate-800">
          {JSON.stringify(data, null, 2)}
        </pre>
      ) : (
        <p className="text-sm text-slate-500">Submit the form to see the deterministic calculation.</p>
      )}
    </div>
  );
}
