"use strict";
const S = { lang: localStorage.getItem("lang") || "es", tab: "profile", step: 0, profile: null, onb: null, i18n: {}, result: null, posting: "", cvLang: "", health: {}, busy: false, premium: {} };
const TERM = {
  es: { foot: "Tu perfil se guarda localmente. Las exportaciones PDF/DOCX usan el formato Harvard, texto real compatible con ATS.", off: "Sin IA · modo determinista",
        q: "Paso", diag: "Informe de brechas", panel_prof: "Perfil", panel_post: "Oferta de trabajo", panel_out: "Descargar", panel_reg: "Avisos", panel_step: "Paso", panel_prog: "Progreso", pct: "Compatibilidad",
        ok: "Cubierto", warn: "Parcial", fail: "Brecha", preview: "Vista previa · formato Harvard", draft: "Borrador desde tu perfil", tailored: "CV adaptado a la oferta", tel: "Tel", ready: "" },
  en: { foot: "Your profile is stored locally. PDF/DOCX exports use the Harvard format, real ATS-friendly text.", off: "No AI · deterministic mode",
        q: "Step", diag: "Gap report", panel_prof: "Profile", panel_post: "Job posting", panel_out: "Download", panel_reg: "Notices", panel_step: "Step", panel_prog: "Progress", pct: "Match",
        ok: "Covered", warn: "Partial", fail: "Gap", preview: "Preview · Harvard format", draft: "Draft from your profile", tailored: "CV tailored to the posting", tel: "P", ready: "" },
};
const T = k => TERM[S.lang][k];
const STEPS = ["basics", "experience", "skills", "projects", "education"];
const t = (k, v = {}) => (S.i18n[k] || k).replace(/\{(\w+)\}/g, (_, n) => v[n] ?? "");
const api = async (path, opts) => { const r = await fetch(path, opts); if (!r.ok) { const e = new Error(r.status); e.status = r.status; throw e; } return r; };
const json = (m, b) => ({ method: m, headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (v !== false && v != null) el[k] = v;
  }
  for (const c of kids.flat(Infinity)) if (c != null && c !== false) el.append(c.nodeType ? c : document.createTextNode(c));
  return el;
}
// text input bound to obj[key]; conv for list<->string fields
let FID = 0;
function field(label, obj, key, o = {}) {
  const get = () => (o.toStr ? o.toStr(obj[key]) : obj[key] ?? "");
  const id = "f" + (++FID);
  const ctl = h(o.area ? "textarea" : "input", { id, value: get(), oninput: e => { obj[key] = o.fromStr ? o.fromStr(e.target.value) : e.target.value; o.after && o.after(); } });
  return h("div", {}, h("label", { for: id }, label), ctl);
}
const csv = { toStr: a => (a || []).join(", "), fromStr: s => s.split(",").map(x => x.trim()).filter(Boolean) };
const lines = { toStr: a => (a || []).join("\n"), fromStr: s => s.split("\n").map(x => x.trim()).filter(Boolean), area: true };

function ring(pct, label) {
  const R = 44, C = 2 * Math.PI * R, ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg"); svg.setAttribute("viewBox", "0 0 100 100"); svg.setAttribute("class", "ring"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", `${label}: ${pct}%`);
  const mk = (cls, extra) => { const c = document.createElementNS(ns, "circle"); c.setAttribute("cx", 50); c.setAttribute("cy", 50); c.setAttribute("r", R); c.setAttribute("class", cls); for (const k in extra) c.setAttribute(k, extra[k]); return c; };
  svg.append(mk("rt", {}), mk("rv", { "stroke-dasharray": C, "stroke-dashoffset": C * (1 - Math.max(0, Math.min(100, pct)) / 100), transform: "rotate(-90 50 50)" }));
  const tx = document.createElementNS(ns, "text"); tx.setAttribute("x", 50); tx.setAttribute("y", 57); tx.setAttribute("text-anchor", "middle"); tx.setAttribute("class", "rn"); tx.textContent = pct; svg.append(tx);
  return svg;
}
function gauge(pct, label) {
  return h("div", { class: "meter", role: "img", "aria-label": `${label}: ${pct}%` }, h("i", { style: `width:${Math.max(0, Math.min(100, pct))}%` }));
}
function segbar(pct) {
  return h("div", { class: "meter thin", role: "progressbar", "aria-valuenow": pct, "aria-valuemin": 0, "aria-valuemax": 100 }, h("i", { style: `width:${pct}%` }));
}
async function loadAll() {
  S.i18n = await (await api(`/api/i18n/${S.lang}`)).json();
  S.profile = await (await api("/api/profile")).json();
  S.onb = await (await api(`/api/onboarding?lang=${S.lang}`)).json();
  S.health = await (await api("/api/health")).json();
  document.documentElement.lang = S.lang;
  render();
}
async function save() {
  S.profile = await (await api("/api/profile", json("PUT", S.profile))).json();
  S.onb = await (await api(`/api/onboarding?lang=${S.lang}`)).json();
}

function render() {
  document.getElementById("title").textContent = t("app.title");
  document.getElementById("tagline").textContent = t("app.tagline");
  const mb = document.getElementById("mode"); mb.textContent = S.health.mode === "llm" ? `AI · ${S.health.provider}` : T("off"); mb.title = S.health.model || ""; mb.className = "badge" + (S.health.mode === "llm" ? "" : " off");
  document.getElementById("foot").textContent = T("foot");
  const sel = document.getElementById("ui-lang"); sel.value = S.lang;
  const tabs = document.getElementById("tabs"); tabs.replaceChildren(...["profile", "job", "result"].map(id =>
    h("button", { class: S.tab === id ? "on" : "", "aria-current": S.tab === id ? "page" : false, onclick: () => { S.tab = id; render(); } }, h("span", { class: "fk" }, String(["profile", "job", "result"].indexOf(id) + 1)), t("nav." + id))));
  const v = document.getElementById("view");
  const main = S.tab === "profile" ? viewProfile() : S.tab === "job" ? viewJob() : viewResult();
  v.replaceChildren(h("div", { class: "split" }, h("div", { class: "col" }, main),
    h("aside", { class: "preview", "aria-label": T("preview") }, h("div", { class: "ptitle" }, h("span", {}, T("preview")), h("span", { class: "pmode", id: "pmode" })), h("div", { class: "paper", id: "paper" }))));
  updatePreview();
}
let _pv = 0;
function schedulePreview() { clearTimeout(_pv); _pv = setTimeout(updatePreview, 60); }
function draftCV() {
  const p = S.profile, L = S.lang;
  return { lang: L, basics: p.basics, summary: p.basics.summary || p.basics.headline || "", education: p.education,
    experience: p.experience.map(e => ({ company: e.company, role: e.role, location: e.location || "", start: e.start, end: e.end,
      bullets: e.achievements.filter(a => a.text.trim()).map(a => ({ text: a.metric && !a.text.includes(a.metric) ? `${a.text} (${a.metric})` : a.text })) })),
    skills: p.skills.map(s => s.name).filter(Boolean),
    projects: p.projects.map(x => ({ name: x.name, url: x.url, description: x.description, bullets: (x.achievements || []).map(a => ({ text: a.text })) })) };
}
const period = (a, b, cv) => (!a && !b) ? "" : `${a} - ${b || t("cv.present")}`;
// Mirrors app/harvard.py layout() so the preview matches the PDF/DOCX exports.
function harvardBlocks(cv) {
  const b = cv.basics || {}, out = [["name", b.name || ""]];
  out.push(["contact", [b.location, b.phone ? `${T("tel")}: ${b.phone}` : "", b.email, ...(b.links || [])].filter(Boolean).join(" | ")]);
  if (cv.summary) out.push(["heading", t("cv.summary")], ["para", cv.summary]);
  if ((cv.education || []).length) { out.push(["heading", t("cv.education")]); cv.education.forEach((e, i) => { if (i) out.push(["gap"]); out.push(["entry", e.institution, "", ""], ["sub", e.degree, period(e.start, e.end)]); }); }
  if ((cv.experience || []).length) { out.push(["heading", t("cv.experience")]); cv.experience.forEach((r, i) => { if (i) out.push(["gap"]); out.push(["entry", r.company, "", r.location], ["sub", r.role, period(r.start, r.end)]); r.bullets.forEach(x => out.push(["bullet", x.text])); }); }
  if ((cv.projects || []).length) { out.push(["heading", t("cv.projects")]); cv.projects.forEach((p, i) => { if (i) out.push(["gap"]); out.push(["entry", p.name, p.url ? ` (${p.url})` : "", ""]); if (p.description) out.push(["para", p.description]); p.bullets.forEach(x => out.push(["bullet", x.text])); }); }
  const langs = (b.languages || []).map(x => x.name + (x.level ? ` (${x.level})` : "")).join(", ");
  if ((cv.skills || []).length || langs) { out.push(["heading", t("cv.additional")]); if (cv.skills.length) out.push(["kv", t("cv.skills"), cv.skills.join(", ")]); if (langs) out.push(["kv", t("cv.languages"), langs]); }
  return out;
}
function paperEl(cv) {
  return harvardBlocks(cv).map(([k, a, b, c]) => {
    if (k === "name") return h("div", { class: "p-name" }, a || "…");
    if (k === "contact") return h("div", { class: "p-contact" }, a);
    if (k === "heading") return h("div", { class: "p-head" }, a.toUpperCase());
    if (k === "entry") return h("div", { class: "p-row" }, h("span", {}, h("b", {}, (a || "").toUpperCase()), b), h("span", {}, c));
    if (k === "sub") return h("div", { class: "p-row" }, h("span", {}, a), h("span", {}, b));
    if (k === "bullet") return h("div", { class: "p-bullet" }, a);
    if (k === "gap") return h("div", { class: "p-gap" });
    if (k === "kv") return h("div", {}, h("b", {}, a), ": " + b);
    return h("div", {}, a);
  });
}
function updatePreview() {
  const el = document.getElementById("paper"); if (!el || !S.profile) return;
  const tailored = S.tab === "result" && S.result;
  el.replaceChildren(...paperEl(tailored ? S.result.cv : draftCV()));
  const m = document.getElementById("pmode"); if (m) m.textContent = tailored ? T("tailored") : T("draft");
}

// ---------- Profile wizard ----------
function viewProfile() {
  const p = S.profile, id = STEPS[S.step];
  const stepsBar = h("div", { class: "steps" }, STEPS.map((s, i) => h("button", { class: "ghost" + (i === S.step ? " on" : ""), onclick: () => { S.step = i; render(); } }, `${i + 1}. ${t("step." + s)}`)));
  const body = h("div", { class: "card", "data-t": `${T("q")} ${S.step + 1}/${STEPS.length}` }, ({ basics: stepBasics, experience: stepExperience, skills: stepSkills, projects: stepProjects, education: stepEducation })[id](p));
  const nav = h("div", {}, 
    S.step > 0 && h("button", { class: "ghost", onclick: async () => { await save(); S.step--; render(); } }, t("profile.back")), " ",
    h("button", { class: "btn", onclick: async e => { await save(); if (S.step < STEPS.length - 1) S.step++; else S.tab = "job"; render(); } }, S.step < STEPS.length - 1 ? t("profile.next") : t("profile.save")));
  const lint = (S.onb.lint || []).map(l => h("div", { class: "warn" }, l));
    return h("div", {}, h("div", { class: "card prog" }, h("div", { class: "hint" }, t("profile.progress", { pct: S.onb.percent, min: S.onb.minutes_left })), segbar(S.onb.percent), stepsBar),
    body, nav, lint);
}
function stepBasics(p) {
  const b = p.basics;
  return [h("div", { class: "row" }, field(t("f.name"), b, "name"), field(t("f.email"), b, "email"), field(t("f.phone"), b, "phone"), field(t("f.location"), b, "location")),
    field(t("f.headline"), b, "headline"), field(t("f.summary"), b, "summary", { area: true }),
    field(t("f.links"), b, "links", lines),
    field(t("f.languages"), b, "languages", { area: true, toStr: a => a.map(x => x.level ? `${x.name}: ${x.level}` : x.name).join("\n"), fromStr: s => s.split("\n").map(x => x.trim()).filter(Boolean).map(x => { const [n, ...l] = x.split(":"); return { name: n.trim(), level: l.join(":").trim() }; }) })];
}
function stepExperience(p) {
  const list = h("div");
  const draw = () => list.replaceChildren(...p.experience.map((e, i) => h("div", { class: "card" },
    h("div", { class: "row" }, field(t("f.company"), e, "company"), field(t("f.role"), e, "role"), field(t("f.start"), e, "start"), field(t("f.end"), e, "end")),
    field(t("f.skills_csv"), e, "skills", csv),
    h("p", { class: "hint" }, t("hint.achievement")),
    ...e.achievements.map((a, j) => h("div", { class: "row" },
      field(t("f.achievement"), a, "text", { area: true }), field(t("f.metric"), a, "metric"),
      h("button", { class: "ghost", onclick: () => { e.achievements.splice(j, 1); draw(); } }, t("btn.remove")))),
    h("button", { class: "ghost", onclick: () => { e.achievements.push({ text: "", metric: "", skills: [] }); draw(); } }, t("btn.add_achievement")), " ",
    h("button", { class: "ghost", onclick: () => { p.experience.splice(i, 1); draw(); } }, t("btn.remove")))));
  draw();
  return [list, h("button", { class: "ghost", onclick: () => { p.experience.push({ company: "", role: "", start: "", end: "", skills: [], achievements: [{ text: "", metric: "", skills: [] }] }); draw(); } }, t("btn.add_role"))];
}
function stepSkills(p) {
  const list = h("div");
  const draw = () => list.replaceChildren(...p.skills.map((s, i) => h("div", { class: "row" },
    field(t("f.skill_name"), s, "name"),
    h("div", {}, h("label", {}, t("f.skill_level")), h("select", { onchange: e => s.level = e.target.value }, ["beginner", "intermediate", "advanced", "expert"].map(l => h("option", { value: l, selected: s.level === l }, t("level." + l))))),
    h("button", { class: "ghost", onclick: () => { p.skills.splice(i, 1); draw(); } }, t("btn.remove")))));
  draw();
  return [list, h("button", { class: "ghost", onclick: () => { p.skills.push({ name: "", level: "intermediate", category: "" }); draw(); } }, t("btn.add_skill"))];
}
function stepProjects(p) {
  const list = h("div");
  const draw = () => list.replaceChildren(...p.projects.map((x, i) => h("div", { class: "card" },
    h("div", { class: "row" }, field(t("f.project_name"), x, "name"), field(t("f.url"), x, "url")),
    field(t("f.description"), x, "description", { area: true }), field(t("f.skills_csv"), x, "skills", csv),
    h("button", { class: "ghost", onclick: () => { p.projects.splice(i, 1); draw(); } }, t("btn.remove")))));
  draw();
  return [list, h("button", { class: "ghost", onclick: () => { p.projects.push({ name: "", description: "", url: "", skills: [], achievements: [] }); draw(); } }, t("btn.add_project"))];
}
function stepEducation(p) {
  const list = h("div");
  const draw = () => list.replaceChildren(...p.education.map((x, i) => h("div", { class: "row" },
    field(t("f.institution"), x, "institution"), field(t("f.degree"), x, "degree"), field(t("f.start"), x, "start"), field(t("f.end"), x, "end"),
    h("button", { class: "ghost", onclick: () => { p.education.splice(i, 1); draw(); } }, t("btn.remove")))));
  draw();
  return [list, h("button", { class: "ghost", onclick: () => { p.education.push({ institution: "", degree: "", start: "", end: "" }); draw(); } }, t("btn.add_education"))];
}

// ---------- Job ----------
function viewJob() {
  const ta = h("textarea", { id: "posting", style: "min-height:260px", value: S.posting, oninput: e => S.posting = e.target.value });
  const sel = h("select", { onchange: e => S.cvLang = e.target.value }, [["", "Auto"], ["es", "Español"], ["en", "English"]].map(([v, n]) => h("option", { value: v, selected: S.cvLang === v }, n)));
  const btn = h("button", { class: "btn", disabled: S.busy, onclick: analyze }, S.busy ? t("job.working") : t("job.analyze"));
  return h("div", { class: "card", "data-t": T("panel_post") }, h("label", { for: "posting" }, t("job.paste")), ta, h("label", {}, t("job.cv_lang")), sel, h("p", { class: "hint" }, S.health.mode === "llm" ? t("job.mode_llm") : t("job.mode_mock")), btn);
}
async function analyze() {
  S.busy = true; render();
  try {
    S.result = await (await api("/api/analyze", json("POST", { posting_text: S.posting, lang: S.cvLang || null }))).json();
    S.premium = {}; S.tab = "result";
  } catch (e) { alert(e.message); }
  S.busy = false; render();
}

// ---------- Result ----------
function viewResult() {
  const r = S.result; if (!r) return h("p", { class: "muted" }, t("job.paste"));
  const m = r.match, cv = r.cv;
  const kp = h("div", { class: "card kpis", "data-t": T("pct") },
    h("div", { class: "kpi-ring" }, ring(m.score, t("res.score")), h("div", {}, h("div", { class: "muted" }, t("res.score")), h("div", { class: "hint" }, `${r.posting.title} · ${r.posting.seniority.level}`), h("div", { class: "hint" }, m.seniority_note))),
    h("div", {}, h("div", { class: "muted" }, t("res.coverage")), h("div", { class: "big" }, m.keyword_coverage, h("small", {}, "%")), gauge(m.keyword_coverage, t("res.coverage"))));
  const lvl = { covered: T("ok"), partial: T("warn"), missing: T("fail") }, mark = { covered: "✓", partial: "◐", missing: "✕" };
  const reqs = h("div", { class: "card", "data-t": T("diag") }, m.requirements.map(q => h("div", { class: "diag st-" + q.status },
    h("div", { class: "dh" }, h("span", { class: "pill st-" + q.status }, h("span", { "aria-hidden": "true" }, mark[q.status] + " "), lvl[q.status] || q.status), h("span", { class: "tag" }, t("res." + q.kind)), h("span", { class: "dt" }, q.text)),
    q.evidence.length ? h("div", { class: "ev" }, h("b", {}, t("res.evidence") + ": "), q.evidence.map(e => e.text).join(" · ")) : null,
    q.related.length ? h("div", { class: "ev" }, h("b", {}, t("res.related") + ": "), q.related.map(e => e.text).join(" · ")) : null,
    q.how_to_close ? h("div", { class: "fix" }, h("b", {}, t("res.how") + ": "), q.how_to_close) : null)));
  const dl = h("div", { class: "card", "data-t": T("panel_out") },
    h("button", { class: "btn", onclick: () => download("pdf") }, t("res.download_pdf")), " ",
    h("button", { class: "btn", onclick: () => download("docx") }, t("res.download_docx")), " ",
    h("button", { class: "ghost", onclick: () => premium("cover-letter") }, t("res.cover_letter")), " ",
    h("button", { class: "ghost", onclick: () => premium("interview-prep") }, t("res.interview")),
    S.premium.msg ? h("pre", {}, S.premium.msg) : null);
  const warn = cv.warnings.length ? h("div", { class: "card", "data-t": T("panel_reg") }, h("b", {}, t("res.warnings")), cv.warnings.map(w => h("div", { class: "warn" }, w))) : null;
  return h("div", {}, kp, reqs, warn, dl);
}
function cvPreview(cv) {
  const b = cv.basics;
  return h("div", { class: "card cv", "data-t": T("panel_cv") }, h("h3", {}, t("res.cv")), h("b", {}, b.name), h("div", { class: "muted" }, [b.email, b.phone, b.location].filter(Boolean).join(" | ")),
    h("h3", {}, t("cv.summary")), h("p", {}, cv.summary),
    h("h3", {}, t("cv.experience")), cv.experience.map(r => [h("b", {}, `${r.role} - ${r.company}`), h("div", { class: "muted" }, `${r.start} - ${r.end || t("cv.present")}`), h("ul", {}, r.bullets.map(x => h("li", {}, x.text, x.rewritten ? " ✎" : "")))]),
    h("h3", {}, t("cv.skills")), cv.skills.map(s => h("span", { class: "tag" }, s)),
    cv.projects.length ? [h("h3", {}, t("cv.projects")), cv.projects.map(p => h("div", {}, h("b", {}, p.name), " ", p.description))] : null,
    cv.education.length ? [h("h3", {}, t("cv.education")), cv.education.map(e => h("div", {}, `${e.degree} - ${e.institution}`))] : null);
}
async function download(fmt) {
  const r = await api(`/api/export/${fmt}`, json("POST", { cv: S.result.cv }));
  const url = URL.createObjectURL(await r.blob());
  h("a", { href: url, download: `cv.${fmt}` }).click();
}
async function premium(kind) {
  try {
    const r = await (await api(`/api/premium/${kind}`, json("POST", { posting_text: S.posting, lang: S.result.cv.lang }))).json();
    S.premium.msg = r.text || JSON.stringify(r, null, 2);
  } catch (e) { S.premium.msg = e.status === 402 ? t("paid.locked") : e.message; }
  render();
}

document.getElementById("view").addEventListener("input", schedulePreview);
document.getElementById("view").addEventListener("click", schedulePreview);
document.getElementById("ui-lang").addEventListener("change", e => { S.lang = e.target.value; localStorage.setItem("lang", S.lang); loadAll(); });
loadAll();
