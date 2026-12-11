// 言語層の入口での参照解決検証（改訂補遺 改訂3 §3.3、R461-4）。
//
// NarrativePlan の章の template_args に含まれる型付き参照（ref_kind を持つ値）は、
// 鑑定書の生成に先立って計画全体について解決可能性を検証する。
// 未解決の参照が1件でも存在する計画からは、鑑定書を生成しない（fail-closed）。
// 参照の種類ごとの解決先:
// - integration_result: 統合結果の result_id と一致し、field がその項目を指すこと。
// - interpretation_evidence: 根拠 ID が文脈の根拠集合に存在し、field がその項目を指すこと。
// - calculation_result: ref_id が「命術 ID:要素 ID」の組と一致する計算結果が存在し、
//   field がその項目を指すこと。
// - language_resource: ref_id が言語リソース内のパスとして解決でき、field がその項目を指すこと。

function resolveField(root, field) {
  let cur = root;
  for (const part of String(field).split(".")) {
    if (cur === null || typeof cur !== "object" || !(part in cur)) return false;
    cur = cur[part];
  }
  return true;
}

// 言語リソースの解決器を作る。roots は探索するリソースの根（複数可）の配列。
// ref_id はドット区切りのパスとして解釈し、いずれかの根で解決できればよい。
export function makeResourceResolver(roots) {
  return (refId, field) => {
    for (const root of roots) {
      let cur = root;
      let ok = true;
      for (const part of String(refId).split(".")) {
        if (cur === null || typeof cur !== "object" || !(part in cur)) {
          ok = false;
          break;
        }
        cur = cur[part];
      }
      if (ok && cur !== null && typeof cur === "object" && field in cur) return true;
    }
    return false;
  };
}

/**
 * 計画全体の型付き参照の解決可能性を検証する。未解決があれば例外を投げる。
 *
 * @param plan NarrativePlan
 * @param context {integration_result, evidences, calculation_results}
 * @param resolveLanguageResource (refId, field) => boolean
 */
export function assertPlanReferencesResolvable(plan, context, resolveLanguageResource) {
  const ir = context.integration_result;
  const evidenceById = new Map((context.evidences ?? []).map((e) => [e.evidence_id, e]));
  const calcByPair = new Map(
    (context.calculation_results ?? []).map((cr) => [`${cr.source_system_id}:${cr.source_feature_id}`, cr]),
  );
  const problems = [];
  plan.chapters.forEach((ch, chapterIndex) => {
    for (const [key, val] of Object.entries(ch.template_args ?? {})) {
      if (!val || typeof val !== "object" || !("ref_kind" in val)) continue;
      const where = `chapters[${chapterIndex}].template_args.${key}`;
      if (val.ref_kind === "integration_result") {
        if (!ir || val.ref_id !== ir.result_id || !resolveField(ir, val.field)) {
          problems.push(`${where}: integration_result 参照が解決できない (${val.ref_id}.${val.field})`);
        }
      } else if (val.ref_kind === "interpretation_evidence") {
        const ev = evidenceById.get(val.ref_id);
        if (!ev || !resolveField(ev, val.field)) {
          problems.push(`${where}: interpretation_evidence 参照が解決できない (${val.ref_id}.${val.field})`);
        }
      } else if (val.ref_kind === "calculation_result") {
        const cr = calcByPair.get(val.ref_id);
        if (!cr || !resolveField(cr, val.field)) {
          problems.push(`${where}: calculation_result 参照が解決できない (${val.ref_id}.${val.field})`);
        }
      } else if (val.ref_kind === "language_resource") {
        if (!resolveLanguageResource(val.ref_id, val.field)) {
          problems.push(`${where}: language_resource 参照が解決できない (${val.ref_id}.${val.field})`);
        }
      } else {
        problems.push(`${where}: 未知の ref_kind (${val.ref_kind})`);
      }
    }
  });
  if (problems.length > 0) {
    throw new Error(
      `未解決の参照が ${problems.length} 件あるため鑑定書を生成しない: ${problems.join("; ")}`,
    );
  }
}
