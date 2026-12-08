// The savings estimate behind the ROI calculator. Self-contained; every assumption is stated here and on the page.

export const WEEKS_PER_MONTH = 52 / 12;
export const WORKING_HOURS_PER_MONTH = 176; // 22 days of 8 hours

export interface RoiInput {
  employees: number;
  hoursPerWeekEach: number;
  monthlyCostPerEmployee: number;
  monthlyTransactions: number;
  automatablePercent: number;
  implementationCost: number;
  monthlyRunningCost: number;
}

export interface RoiResult {
  hoursSavedPerMonth: number;
  monthlySavings: number;
  annualSavings: number;
  netMonthlyBenefit: number;
  firstYearRoiPercent: number | null; // null when nothing is spent
  paybackMonths: number | null; // null when it never pays back
  savingPerTransaction: number | null;
}

const atLeastZero = (n: number) => (Number.isFinite(n) && n > 0 ? n : 0);

export function estimateRoi(input: RoiInput): RoiResult {
  const employees = atLeastZero(input.employees);
  // nobody can save more hours than they work
  const hoursEach = Math.min(atLeastZero(input.hoursPerWeekEach) * WEEKS_PER_MONTH, WORKING_HOURS_PER_MONTH);
  const share = Math.min(atLeastZero(input.automatablePercent), 100) / 100;
  const hourlyCost = atLeastZero(input.monthlyCostPerEmployee) / WORKING_HOURS_PER_MONTH;

  const hoursSavedPerMonth = employees * hoursEach * share;
  const monthlySavings = hoursSavedPerMonth * hourlyCost;
  const annualSavings = monthlySavings * 12;
  const implementation = atLeastZero(input.implementationCost);
  const running = atLeastZero(input.monthlyRunningCost);
  const netMonthlyBenefit = monthlySavings - running;
  const firstYearSpend = implementation + running * 12;
  const transactions = atLeastZero(input.monthlyTransactions);

  return {
    hoursSavedPerMonth,
    monthlySavings,
    annualSavings,
    netMonthlyBenefit,
    firstYearRoiPercent: firstYearSpend ? ((annualSavings - firstYearSpend) / firstYearSpend) * 100 : null,
    paybackMonths: netMonthlyBenefit > 0 ? implementation / netMonthlyBenefit : null,
    savingPerTransaction: transactions ? monthlySavings / transactions : null,
  };
}
