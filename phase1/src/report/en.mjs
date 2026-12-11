// P1-10 言語層・英語：NarrativePlan から英語の LocalizedReport を生成する。
//
// 正本：基本式独立仕様書 M12（章構成）、data/resources/en.json（文型と英語コンテンツの正本）と data/resources/glossary.json（用語辞書）、
// data/content/content_data.json（属性・要素・年齢区分の本文の正本）。
// 生成規則は日本語言語層と同じ材料選定と分岐を用い、文型とコンテンツは
// 英語リソースから引く（日本語文を作ってから翻訳する方式は取らない）。計画に無い材料は使わず、
// 参照が解決できない計画からは生成しない（fail-closed）。
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateLocalizedReport, validateNarrativePlan } from "../contracts/index.mjs";
import { loadContentData, loadSiteDefinitions } from "../data_sources.mjs";
import { assertPlanReferencesResolvable, makeResourceResolver } from "./plan_references.mjs";

const enPath = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "..",
  "..",
  "data",
  "resources",
  "en.json",
);
const en = JSON.parse(readFileSync(enPath, "utf8"));

export const EN_RESOURCE_VERSIONS = {
  text_resource_version: en.meta.text_resource_version,
  template_version: en.meta.template_version,
};
const EN_CONTENT = en.content;

const content = loadContentData();
const defs = loadSiteDefinitions();
const ATTRIBUTES = Object.fromEntries(
  Object.entries(content.attributes).map(([code, a]) => {
    const e = EN_CONTENT.attributes[code];
    if (!e) throw new Error(`English attribute resource is missing: ${code}`);
    return [code, { ...a, name_ja: e.name, axis: e.axis, strength: e.strength, concern: e.concern, remedy: e.remedy }];
  }),
);
const ROLE_ORDER = defs.role_order;
const ROLE_LABEL = EN_CONTENT.site_definitions.role_label;
const JUDGE_SET = new Set(defs.judge_set);
const EXEC_SET = new Set(defs.exec_set);
const CONDITION_AXES = new Set(defs.condition_axes);
const CONDITION_TEXT = EN_CONTENT.site_definitions.condition_text;

function fill(template, values) {
  let out = template;
  for (const [k, v] of Object.entries(values)) {
    out = out.split(`{${k}}`).join(v === null || v === undefined ? "" : String(v));
  }
  return out;
}

// 年齢区分の枠文への適用（現行 fillFrame と同じ規則）。
function fillFrame(tpl, phrase, stageName) {
  return tpl.split("{attr_phrase}").join(phrase).split("{stage_name}").join(stageName);
}

function tpl(templateId, name) {
  const t = en.templates[templateId]?.[name];
  if (typeof t !== "string") throw new Error(`English template is missing: ${templateId}.${name}`);
  return t;
}

function stageById(stageId) {
  const stages = content.age_stages.stages;
  const idx = stages.findIndex((s) => s.id === stageId);
  if (idx === -1) throw new Error(`Age stage is missing from canonical data: ${stageId}`);
  const translatedStages = stages.map((st) => {
    const e = EN_CONTENT.age_stages.stages[st.id];
    if (!e) throw new Error(`English age-stage resource is missing: ${st.id}`);
    return { ...st, name: e.name, scene: e.scene, challenge: e.challenge, concern_theme: e.concern_theme };
  });
  return { stage: translatedStages[idx], idx, stages: translatedStages };
}

function minRole(sources) {
  let m = 99;
  for (const r of sources) if (ROLE_ORDER[r] < m) m = ROLE_ORDER[r];
  return m;
}

function stripPeriod(s) {
  return s.replace(/\.$/, "");
}

// 競合解決文の生成（現行 resolveConflict の移植）。
// 入力は IntegrationResult の集計（属性ごとの件数・出現元）と競合であり、
// recomputedした解決類型が統合結果のrecordedと一致しない場合は生成を中止する。
function resolveConflictSentence(conf, counts) {
  const A = ATTRIBUTES[conf.attribute_ids[0]];
  const B = ATTRIBUTES[conf.attribute_ids[1]];
  const a = conf.attribute_ids[0];
  const b = conf.attribute_ids[1];
  const srcA = counts[a].sources;
  const srcB = counts[b].sources;
  const onlyStage = (src) => src.length === 1 && src[0] === "twelve_stage";
  const noStage = (src) => !src.includes("twelve_stage");
  const T = en.templates["monpu.basic.narrative.persona"];

  let judge = null;
  let exec = null;
  if (JUDGE_SET.has(a) && EXEC_SET.has(b) && noStage(srcA) && onlyStage(srcB)) {
    judge = a;
    exec = b;
  } else if (JUDGE_SET.has(b) && EXEC_SET.has(a) && noStage(srcB) && onlyStage(srcA)) {
    judge = b;
    exec = a;
  }
  if (judge) {
    assertType(conf, "D_stage_separation");
    const J = ATTRIBUTES[judge];
    const E = ATTRIBUTES[exec];
    return fill(T.conflict_d, {
      judge_name: J.name_ja,
      judge_strength: J.strength,
      exec_name: E.name_ja,
      exec_strength: E.strength,
    });
  }

  if (CONDITION_AXES.has(conf.axis_code)) {
    assertType(conf, "C_condition_switch");
    const main = minRole(srcA) <= minRole(srcB) ? a : b;
    const sub = main === a ? b : a;
    return fill(T.conflict_c, {
      main_name: ATTRIBUTES[main].name_ja,
      condition_text: CONDITION_TEXT[conf.axis_code] || "when the situation changes",
      sub_name: ATTRIBUTES[sub].name_ja,
      sub_strength: ATTRIBUTES[sub].strength,
    });
  }

  let win = null;
  if (minRole(srcA) !== minRole(srcB)) win = minRole(srcA) < minRole(srcB) ? a : b;
  else if (counts[a].count !== counts[b].count) win = counts[a].count > counts[b].count ? a : b;
  if (win) {
    assertType(conf, "F_priority");
    const W = ATTRIBUTES[win];
    const L = ATTRIBUTES[win === a ? b : a];
    return fill(T.conflict_f, {
      a_name: A.name_ja,
      b_name: B.name_ja,
      winner_name: W.name_ja,
      winner_strength: W.strength,
      loser_name: L.name_ja,
      loser_strength_no_period: stripPeriod(L.strength),
    });
  }

  assertType(conf, "G_undefined");
  return null;
}

function assertType(conf, recomputed) {
  if (conf.resolution_type !== recomputed) {
    throw new Error(
      `The recomputed conflict resolution type does not match the integration result: ${conf.axis_code} recorded=${conf.resolution_type} recomputed=${recomputed}`,
    );
  }
}

/**
 * 英語の LocalizedReport を生成する。
 *
 * @param plan NarrativePlan（P1-08 の生成物）
 * @param context {integration_result, evidences, calculation_results, birth_input}
 * @returns LocalizedReport（契約検証済み）
 */
export function generateEnglishReport(plan, context) {
  const planCheck = validateNarrativePlan(plan);
  if (!planCheck.ok) {
    throw new Error(`NarrativePlan does not pass contract validation: ${JSON.stringify(planCheck.errors)}`);
  }
  const ir = context.integration_result;
  if (!ir || ir.completion_status !== "completed") {
    throw new Error("No established integration result; the report is not generated");
  }
  const evidenceById = new Map((context.evidences ?? []).map((e) => [e.evidence_id, e]));
  for (const ch of plan.chapters) {
    for (const id of ch.evidence_ids) {
      if (!evidenceById.has(id)) throw new Error(`Unresolved evidence reference: ${id}`);
    }
  }
  // Full typed-reference resolution check for the whole plan (revised addendum §3.3).
  // If even one reference is unresolved, no report is generated.
  assertPlanReferencesResolvable(plan, context, makeResourceResolver([en]));

  const counts = {};
  for (const t of ir.attribute_tallies) {
    counts[t.attribute_id] = { count: t.count, sources: t.source_feature_ids.slice() };
  }
  const core = ir.core_attribute_id;
  const coreAttr = ATTRIBUTES[core];
  const phrase = EN_CONTENT.site_definitions.attr_phrase[core] || coreAttr.name_ja;
  const byFeature = new Map(context.calculation_results.map((cr) => [cr.source_feature_id, cr]));
  const elementOf = (featureId, key) => {
    const e = EN_CONTENT.element_texts[featureId]?.[key];
    if (!e) throw new Error(`English element resource is missing: ${featureId}.${key}`);
    return { headline: e.headline, name_ja: e.name };
  };
  const signNameOf = (key) => {
    const name = en.sign_names[key];
    if (!name) throw new Error(`Sun-sign name is missing from English resources: ${key}`);
    return name;
  };
  const resolveCore = (args) => {
    const ref = args.core_ref;
    if (!ref || ref.ref_kind !== "integration_result" || ref.ref_id !== ir.result_id || ref.field !== "core_attribute_id") {
      throw new Error("core_ref cannot be resolved to the integration result");
    }
    return core;
  };

  const renderers = {
    intro(ch) {
      const a = ch.template_args;
      const { stage } = stageById(a.age_stage_id);
      const signName = signNameOf(a.sun_sign_key);
      const stageName = elementOf("twelve_stage", a.twelve_stage_key).name_ja;
      return {
        title: en.chapter_titles.intro,
        paragraphs: [
          fill(tpl(ch.template_id, "frame"), {
            birth_month: a.birth_month,
            birth_day: a.birth_day,
            sign_name: signName,
            life_path_result: a.life_path_result,
            stage_name: stageName,
            age_years: a.age_years,
            age_stage_name: stage.name,
            age_min: stage.age_min,
            age_max: stage.age_max === null ? "" : stage.age_max,
          }),
        ],
      };
    },

    persona(ch) {
      const a = ch.template_args;
      resolveCore(a);
      const lp = elementOf("life_path", a.life_path_key);
      const sun = elementOf("sun_sign", a.sun_sign_key);
      const stg = elementOf("twelve_stage", a.twelve_stage_key);
      const paragraphs = [
        fill(tpl(ch.template_id, "core"), { core_name: coreAttr.name_ja, core_strength: coreAttr.strength }),
        fill(tpl(ch.template_id, "headlines"), {
          life_path_headline: lp.headline,
          sun_sign_headline: sun.headline,
          twelve_stage_headline: stg.headline,
        }),
      ];
      if (a.complement_attribute_id) {
        const comp = ATTRIBUTES[a.complement_attribute_id];
        paragraphs.push(
          fill(tpl(ch.template_id, "complement"), {
            complement_name: comp.name_ja,
            complement_strength: comp.strength,
          }),
        );
      }
      const conflictsRef = a.conflicts_ref;
      if (!conflictsRef || conflictsRef.ref_id !== ir.result_id || conflictsRef.field !== "conflicts") {
        throw new Error("conflicts_ref cannot be resolved to the integration result");
      }
      for (const conf of ir.conflicts.slice(0, 2)) {
        const sentence = resolveConflictSentence(conf, counts);
        if (sentence) paragraphs.push(sentence);
      }
      paragraphs.push(
        fill(tpl(ch.template_id, "core_concern"), {
          core_name: coreAttr.name_ja,
          core_concern: coreAttr.concern,
        }),
        fill(tpl(ch.template_id, "core_remedy"), {
          core_name: coreAttr.name_ja,
          core_remedy: coreAttr.remedy,
        }),
      );
      return { title: en.chapter_titles.persona, paragraphs };
    },

    past(ch) {
      const a = ch.template_args;
      resolveCore(a);
      const { stage, idx, stages } = stageById(a.age_stage_id);
      if (idx !== a.age_stage_index) throw new Error("age_stage_index does not match the age stage");
      const pastStages = stages.slice(0, idx);
      if (pastStages.length !== a.past_stage_count) {
        throw new Error("past_stage_count does not match the age-stage position");
      }
      const narratives = EN_CONTENT.age_stages.stage_narratives;
      const pastPara = (st) => {
        const n = narratives[st.id];
        return n && n.past_frame
          ? fillFrame(n.past_frame, phrase, st.name)
          : fill(tpl(ch.template_id, "stage_fallback"), {
              age_min: st.age_min,
              age_max: st.age_max,
              stage_name: st.name,
              scene: st.scene,
            });
      };
      const paragraphs = [
        fill(tpl(ch.template_id, "intro"), {
          past_stage_count: pastStages.length,
          age_stage_name: stage.name,
        }),
      ];
      if (pastStages.length <= 4) {
        for (const st of pastStages) paragraphs.push(pastPara(st));
      } else {
        paragraphs.push(pastPara(pastStages[0]));
        const mid = pastStages.slice(1, pastStages.length - 3);
        paragraphs.push(
          fill(tpl(ch.template_id, "compressed_mid"), {
            stage_names: mid.map((s) => s.name).join(", "),
            scenes: mid.map((s) => s.scene).join(", "),
            attr_phrase: phrase,
          }),
        );
        for (const st of pastStages.slice(pastStages.length - 3)) paragraphs.push(pastPara(st));
      }
      paragraphs.push(
        fill(tpl(ch.template_id, "closing"), {
          sign_name: signNameOf(a.sun_sign_key),
          sun_sign_headline: elementOf("sun_sign", a.sun_sign_key).headline,
          stage_name: elementOf("twelve_stage", a.twelve_stage_key).name_ja,
          twelve_stage_headline: elementOf("twelve_stage", a.twelve_stage_key).headline,
        }),
      );
      return { title: en.chapter_titles.past, paragraphs };
    },

    present(ch) {
      const a = ch.template_args;
      resolveCore(a);
      const { stage } = stageById(a.age_stage_id);
      const narr = EN_CONTENT.age_stages.stage_narratives[stage.id] || {};
      const secondAttr = ATTRIBUTES[a.second_attribute_id];
      const paragraphs = [
        fill(tpl(ch.template_id, "status"), {
          age_years: a.age_years,
          age_stage_name: stage.name,
          age_min: stage.age_min,
          age_max: stage.age_max === null ? "" : stage.age_max,
          scene: stage.scene,
          challenge: stage.challenge,
        }),
      ];
      if (narr.current_frame) paragraphs.push(fillFrame(narr.current_frame, phrase, stage.name));
      paragraphs.push(
        fill(tpl(ch.template_id, "core"), { core_name: coreAttr.name_ja, core_strength: coreAttr.strength }),
        fill(tpl(ch.template_id, "combined"), {
          sign_name: signNameOf(a.sun_sign_key),
          sun_sign_headline: elementOf("sun_sign", a.sun_sign_key).headline,
          stage_name: elementOf("twelve_stage", a.twelve_stage_key).name_ja,
          twelve_stage_headline: elementOf("twelve_stage", a.twelve_stage_key).headline,
          life_path_headline: elementOf("life_path", a.life_path_key).headline,
          second_name: secondAttr.name_ja,
          second_strength: secondAttr.strength,
        }),
      );
      return {
        title: fill(en.chapter_titles.present, { age_stage_name: stage.name }),
        paragraphs,
      };
    },

    future(ch) {
      const a = ch.template_args;
      resolveCore(a);
      const { stage, idx, stages } = stageById(a.age_stage_id);
      const narr = EN_CONTENT.age_stages.stage_narratives[stage.id] || {};
      const nextStage = idx + 1 < stages.length ? stages[idx + 1] : null;
      if ((nextStage !== null) !== a.has_next_stage) {
        throw new Error("has_next_stage does not match the age-stage position");
      }
      const paragraphs = [];
      let title;
      if (stage.id === "S9") {
        title = en.chapter_titles.future_continuing;
        if (narr.continuing_frame) paragraphs.push(fillFrame(narr.continuing_frame, phrase, stage.name));
        paragraphs.push(
          fill(tpl(ch.template_id, "remedy_continuing"), {
            core_name: coreAttr.name_ja,
            core_remedy: coreAttr.remedy,
          }),
        );
      } else {
        title = en.chapter_titles.future;
        if (narr.next_frame) paragraphs.push(fillFrame(narr.next_frame, phrase, stage.name));
        if (nextStage) {
          paragraphs.push(
            fill(tpl(ch.template_id, "next_stage"), {
              next_stage_name: nextStage.name,
              next_age_min: nextStage.age_min,
              next_age_max: nextStage.age_max === null ? "" : nextStage.age_max,
              next_scene: nextStage.scene,
              next_challenge: nextStage.challenge,
            }),
          );
        }
        paragraphs.push(
          fill(tpl(ch.template_id, "remedy_next"), {
            core_name: coreAttr.name_ja,
            core_remedy: coreAttr.remedy,
          }),
        );
      }
      paragraphs.push(
        fill(tpl(ch.template_id, "closing"), {
          twelve_stage_headline: elementOf("twelve_stage", a.twelve_stage_key).headline,
        }),
      );
      return { title, paragraphs };
    },

    concern(ch) {
      const a = ch.template_args;
      const { stage } = stageById(a.age_stage_id);
      const title = a.is_minor ? en.chapter_titles.concern_minor : en.chapter_titles.concern_adult;
      if (a.variant === "attribute") {
        const concernAttr = ATTRIBUTES[a.concern_attribute_id];
        const ageConcern = EN_CONTENT.age_stages.attribute_concerns[a.concern_attribute_id];
        if (!ageConcern) throw new Error(`Concern data is missing: ${a.concern_attribute_id}`);
        const paragraphs = [
          fill(tpl(ch.template_id, a.is_minor ? "intro_minor" : "intro_adult"), {
            age_stage_name: stage.name,
            concern_theme: stage.concern_theme,
          }),
          fill(tpl(ch.template_id, "theme"), {
            concern_name: concernAttr.name_ja,
            direction: ageConcern.direction,
            concern_text: ageConcern.concern_text,
          }),
        ];
        if (a.concern_is_conflict_driven) {
          paragraphs.push(
            fill(tpl(ch.template_id, "branch_conflict"), { axis_name: concernAttr.axis }),
          );
        } else if (a.concern_count >= 3) {
          paragraphs.push(tpl(ch.template_id, "branch_three"));
        } else {
          const tally = counts[a.concern_attribute_id];
          if (!tally) throw new Error(`No tally for the concern attribute: ${a.concern_attribute_id}`);
          paragraphs.push(
            fill(tpl(ch.template_id, "branch_sources"), {
              source_labels: tally.sources.map((r) => ROLE_LABEL[r]).join(" and "),
            }),
          );
        }
        return { title, paragraphs };
      }
      resolveCore(a);
      return {
        title,
        paragraphs: [
          tpl(ch.template_id, "fallback_1"),
          fill(tpl(ch.template_id, "fallback_2"), {
            age_stage_name: stage.name,
            concern_theme: stage.concern_theme,
            challenge: stage.challenge,
            attr_phrase: phrase,
          }),
        ],
      };
    },

    remedy(ch) {
      const a = ch.template_args;
      const { stage } = stageById(a.age_stage_id);
      const title = a.is_minor ? en.chapter_titles.remedy_minor : en.chapter_titles.remedy_adult;
      if (a.variant === "attribute") {
        const concernAttr = ATTRIBUTES[a.concern_attribute_id];
        const ageConcern = EN_CONTENT.age_stages.attribute_concerns[a.concern_attribute_id];
        if (!ageConcern) throw new Error(`Concern data is missing: ${a.concern_attribute_id}`);
        return {
          title,
          paragraphs: [
            fill(tpl(ch.template_id, "intro"), { concern_name: concernAttr.name_ja }),
            ageConcern.remedy_text,
            fill(tpl(ch.template_id, "closing"), {
              concern_name: concernAttr.name_ja,
              concern_strength: concernAttr.strength,
              age_stage_name: stage.name,
              scene: stage.scene,
            }),
          ],
        };
      }
      resolveCore(a);
      return {
        title,
        paragraphs: [
          tpl(ch.template_id, "fallback_1"),
          fill(tpl(ch.template_id, "fallback_2"), {
            scene: stage.scene,
            attr_phrase: phrase,
            challenge: stage.challenge,
            core_name: coreAttr.name_ja,
            core_remedy: coreAttr.remedy,
          }),
        ],
      };
    },

    closing(ch) {
      const a = ch.template_args;
      resolveCore(a);
      const { stage } = stageById(a.age_stage_id);
      return {
        title: en.chapter_titles.closing,
        paragraphs: [
          fill(tpl(ch.template_id, "frame"), {
            age_stage_name: stage.name,
            core_name: coreAttr.name_ja,
          }),
        ],
      };
    },
  };

  const chapters = plan.chapters.map((ch) => {
    const renderer = renderers[ch.role];
    if (!renderer) throw new Error(`Unknown chapter role: ${ch.role}`);
    const rendered = renderer(ch);
    return { chapter_no: ch.order, title: rendered.title, paragraphs: rendered.paragraphs };
  });

  const body =
    chapters.map((ch) => `${ch.title}\n${ch.paragraphs.join("\n\n")}`).join("\n\n") + "\n";
  const totalChars = chapters.reduce(
    (sum, ch) => sum + ch.paragraphs.reduce((s, p) => s + p.length, 0),
    0,
  );

  const report = {
    schema_version: "1.0",
    language: "en",
    plan_id: plan.plan_id,
    pair_id: `pair:${ir.result_id}`,
    chapters,
    body,
    resource_versions: { ...EN_RESOURCE_VERSIONS },
    total_chars_body: totalChars,
  };
  const v = validateLocalizedReport(report);
  if (!v.ok) {
    throw new Error(`LocalizedReport self-validation failed: ${JSON.stringify(v.errors)}`);
  }
  return report;
}
