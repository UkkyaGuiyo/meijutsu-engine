// 6データ契約の入口。契約ごとのスキーマ版の記録を含む。
// スキーマ版は契約ごとに独立に版管理する（設計補遺（初版）補遺4 §4.1）。
import { validateBirthInput, validateBirthInputPhase1 } from "./birth_input.mjs";
import { validateCalculationResult } from "./calculation_result.mjs";
import { validateInterpretationEvidence } from "./interpretation_evidence.mjs";
import { validateIntegrationResult } from "./integration_result.mjs";
import { validateNarrativePlan } from "./narrative_plan.mjs";
import { validateLocalizedReport } from "./localized_report.mjs";

export const SCHEMA_VERSIONS = {
  BirthInput: "1.0",
  CalculationResult: "1.0",
  InterpretationEvidence: "1.0",
  IntegrationResult: "1.0",
  NarrativePlan: "1.0",
  LocalizedReport: "1.0",
};

export const CONTRACT_VALIDATORS = {
  BirthInput: validateBirthInput,
  CalculationResult: validateCalculationResult,
  InterpretationEvidence: validateInterpretationEvidence,
  IntegrationResult: validateIntegrationResult,
  NarrativePlan: validateNarrativePlan,
  LocalizedReport: validateLocalizedReport,
};

export function validateContract(name, value, options = {}) {
  const validator = CONTRACT_VALIDATORS[name];
  if (!validator) {
    return { ok: false, errors: [{ path: "", code: "unknown_contract", message: `未知の契約: ${name}` }] };
  }
  if (name === "BirthInput" && options.phase1) {
    return validateBirthInputPhase1(value, options);
  }
  return validator(value);
}

export {
  validateBirthInput,
  validateBirthInputPhase1,
  validateCalculationResult,
  validateInterpretationEvidence,
  validateIntegrationResult,
  validateNarrativePlan,
  validateLocalizedReport,
};
export * from "./common.mjs";
