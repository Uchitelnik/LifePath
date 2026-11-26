/* LifePath dashboard logic (Day 4).
 *
 * Layout rule from the spec: block positions NEVER move — the AI only fills
 * in numbers and labels. All recalculations go through POST /api/simulate
 * (deterministic Python calculator) with a 100 ms debounce, and the chart
 * redraws instantly without animation.
 */

"use strict";

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

const DEFAULT_STATE = {
    goal_name: "My dream purchase",
    goal_price: 100,
    currency: "USD",
    exchange_rate: 1.0,
    start_balance: 0,
    weekly_income: 25,
    income_source: "example",
    expenses: [
        { name: "Snacks", amount: 5, source: "example" },
    ],
    sliders: [
        { label: "Fewer snacks", description: "Cheaper or fewer snacks.", max_weekly_saving: 3, position: 0 },
        { label: "Cancel a subscription", description: "One app you barely use.", max_weekly_saving: 8, position: 0 },
        { label: "Small side job", description: "Dog walking or tutoring.", max_weekly_saving: 10, position: 0 },
    ],
    stress: { enabled: false, week: 3, amount: 40 },
    notes: "",
    model: null,
};

let state = structuredClone(DEFAULT_STATE);
let chartInstance = null;
let lastSim = null; // last /api/simulate response

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------

const $ = (id) => document.getElementById(id);

function money(x) {
    return "$" + Number(x || 0).toFixed(2);
}

function showBanner(el, text, kind) {
    el.innerHTML = text ? `<div class="banner banner-${kind}">${text}</div>` : "";
}

function debounce(fn, ms) {
    let timer = null;
    return (...args) => {
        clearTimeout(timer);
        timer = setTimeout(() => fn(...args), ms);
    };
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
}

// ---------------------------------------------------------------------------
// Rendering
// ---------------------------------------------------------------------------

function renderGoalInputs() {
    $("goalName").value = state.goal_name;
    $("goalPrice").value = state.goal_price;
    $("startBalance").value = state.start_balance;
    // Keep the stress toggle in sync with the loaded state too,
    // otherwise a saved "force majeure" plan shows an unchecked box.
    $("stressEnabled").checked = !!state.stress.enabled;
    $("stressAmount").value = state.stress.amount;
    $("stressWeek").value = state.stress.week;
}

function renderTable() {
    const body = $("numbersBody");
    const rows = [];

    // Income row (always first, editable amount).
    rows.push(`
        <tr class="income-row">
            <td>Weekly income</td>
            <td><input type="number" min="0" step="1" class="cell-input" data-field="income" value="${state.weekly_income}"></td>
            <td><span class="badge badge-source">${escapeHtml(state.income_source || "manual")}</span></td>
            <td></td>
        </tr>`);

    state.expenses.forEach((exp, idx) => {
        rows.push(`
            <tr>
                <td><input type="text" class="cell-input cell-name" data-idx="${idx}" data-field="name" value="${escapeHtml(exp.name)}"></td>
                <td><input type="number" min="0" step="1" class="cell-input" data-idx="${idx}" data-field="amount" value="${exp.amount}"></td>
                <td><span class="badge badge-source">${escapeHtml(exp.source || "manual")}</span></td>
                <td><button class="btn-del" data-idx="${idx}" title="Delete row">&times;</button></td>
            </tr>`);
    });

    body.innerHTML = rows.join("");

    body.querySelectorAll("input[data-field='income']").forEach((el) =>
        el.addEventListener("input", (e) => {
            state.weekly_income = Math.max(0, Number(e.target.value) || 0);
            scheduleSim();
        })
    );
    body.querySelectorAll("input[data-idx]").forEach((el) =>
        el.addEventListener("input", (e) => {
            const idx = Number(e.target.dataset.idx);
            const field = e.target.dataset.field;
            if (field === "amount") {
                state.expenses[idx].amount = Math.max(0, Number(e.target.value) || 0);
            } else {
                state.expenses[idx].name = e.target.value;
            }
            scheduleSim();
        })
    );
    body.querySelectorAll(".btn-del").forEach((el) =>
        el.addEventListener("click", (e) => {
            const idx = Number(e.target.dataset.idx);
            state.expenses.splice(idx, 1);
            renderTable();
            scheduleSim();
        })
    );
}

function renderSliders() {
    const box = $("slidersBox");
    box.innerHTML = state.sliders
        .map(
            (s, i) => `
        <div class="slider-row">
            <div class="slider-head">
                <span class="slider-label">${escapeHtml(s.label)}</span>
                <span class="slider-value" id="sliderVal${i}">saves ${money((s.position / 100) * s.max_weekly_saving)}/wk</span>
            </div>
            ${s.description ? `<div class="slider-desc">${escapeHtml(s.description)}</div>` : ""}
            <input type="range" min="0" max="100" step="5" value="${s.position}" data-idx="${i}">
            <div class="slider-max-row">
                <span class="muted">Max saving/wk&nbsp;$</span>
                <input type="number" class="slider-max-input" data-idx="${i}" min="0" step="1" value="${s.max_weekly_saving}">
            </div>
        </div>`
        )
        .join("");

    box.querySelectorAll("input[type='range']").forEach((el) => {
        paintSlider(el);
        el.addEventListener("input", (e) => {
            const idx = Number(e.target.dataset.idx);
            const pos = Number(e.target.value);
            state.sliders[idx].position = pos;
            updateSliderChip(idx);
            paintSlider(e.target);
            scheduleSim();
        });
    });

    // The slider cap is a free-form number: the user can type any amount.
    box.querySelectorAll(".slider-max-input").forEach((el) =>
        el.addEventListener("input", (e) => {
            const idx = Number(e.target.dataset.idx);
            state.sliders[idx].max_weekly_saving = Math.max(0, Number(e.target.value) || 0);
            updateSliderChip(idx);
            scheduleSim();
        })
    );
}

/** Refresh the "saves $X/wk" chip after a slider or its cap changed. */
function updateSliderChip(idx) {
    const s = state.sliders[idx];
    $("sliderVal" + idx).textContent = `saves ${money((s.position / 100) * s.max_weekly_saving)}/wk`;
}

/** Fill the slider track up to its current position (pure CSS gradient). */
function paintSlider(el) {
    const max = Number(el.max) || 100;
    const percent = (Number(el.value) / max) * 100;
    el.style.background = `linear-gradient(90deg, var(--primary) ${percent}%, #dbe2ea ${percent}%)`;
}

// ---------------------------------------------------------------------------
// Simulation (Plan A vs Plan B) + chart
// ---------------------------------------------------------------------------

const scheduleSim = debounce(runSimulate, 100);

function simPayload() {
    return {
        goal_price: Number(state.goal_price) || 0,
        start_balance: Number(state.start_balance) || 0,
        weekly_income: Number(state.weekly_income) || 0,
        exchange_rate: state.exchange_rate || 1.0,
        expenses: state.expenses.map((e) => ({ name: e.name, amount: Number(e.amount) || 0 })),
        sliders: state.sliders.map((s) => ({
            position: Number(s.position) || 0,
            max_weekly_saving: Number(s.max_weekly_saving) || 0,
        })),
        stress: {
            enabled: !!state.stress.enabled,
            week: Number(state.stress.week) || 1,
            amount: Number(state.stress.amount) || 0,
        },
    };
}

async function runSimulate() {
    try {
        const resp = await fetch("/api/simulate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(simPayload()),
        });
        const data = await resp.json();
        if (!data.ok) {
            $("subline").textContent = data.error || "Could not recalculate.";
            return;
        }
        lastSim = data;
        renderChart(data);
        renderHeadline(data);
    } catch (err) {
        $("subline").textContent = "Connection problem — check that the server is running.";
    }
}

function renderHeadline(data) {
    const b = data.plan_b;
    const a = data.plan_a;
    const headline = $("headline");
    const subline = $("subline");
    headline.classList.remove("headline-danger");

    if (b.reachable) {
        const weeks = b.weeks_to_goal;
        const goalName = escapeHtml(state.goal_name || "your goal");
        headline.innerHTML = `You'll reach <b>${goalName}</b> in <span class="big-accent">${weeks}</span> week${weeks === 1 ? "" : "s"}!`;
        let extra = `Extra saved with sliders: ${money(data.savings_per_week)}/wk.`;
        if (a.reachable && a.weeks_to_goal > weeks) {
            extra = `🎉 ${a.weeks_to_goal - weeks} week(s) faster than your current plan!`;
        } else if (a.reachable && a.weeks_to_goal < weeks) {
            extra = `⚠ ${weeks - a.weeks_to_goal} week(s) slower than your current plan (stress test).`;
        } else if (a.reachable) {
            extra += " Same as your current plan.";
        }
        subline.textContent = extra;
    } else if (b.deficit_per_week != null && b.deficit_per_week > 0) {
        headline.innerHTML = `Not reachable — you lack <span class="big-accent">${money(b.deficit_per_week)}</span> per week.`;
        headline.classList.add("headline-danger");
        subline.textContent = "Reduce expenses or earn more, then try again.";
    } else {
        headline.innerHTML = `Not reachable within 3 years at this pace.`;
        headline.classList.add("headline-danger");
        subline.textContent = "Move the sliders up or increase your weekly income.";
    }

    if (b.cash_gap) {
        subline.innerHTML += ` <span class="cash-gap-note">Cash gap at week ${b.cash_gap_week} — the balance goes negative!</span>`;
    }
}

function renderChart(data) {
    const a = data.plan_a.weekly_balance;
    const b = data.plan_b.weekly_balance;
    const goal = data.plan_b.goal_price_local;
    const maxWeek = Math.max(a.length - 1, b.length - 1);

    const toPoints = (arr) => arr.map((y, i) => ({ x: i, y: y }));
    const datasets = [
        {
            label: "Plan A (as-is)",
            data: toPoints(a),
            borderColor: "#9ca3af",
            borderWidth: 2,
            borderDash: [6, 6],
            pointRadius: 0,
            tension: 0,
        },
        {
            label: "Plan B (with sliders)",
            data: toPoints(b),
            borderColor: "#2563eb",
            borderWidth: 3,
            pointRadius: 0,
            tension: 0,
        },
        {
            label: "Goal price",
            data: [
                { x: 0, y: goal },
                { x: maxWeek, y: goal },
            ],
            borderColor: "#16a34a",
            borderWidth: 2,
            pointRadius: 0,
        },
    ];

    // Force-majeure marker: a single red dot on the Plan B line.
    if (state.stress.enabled && data.plan_b.weekly_balance.length > state.stress.week) {
        datasets.push({
            label: "Force majeure",
            data: [
                {
                    x: state.stress.week,
                    y: data.plan_b.weekly_balance[state.stress.week],
                },
            ],
            borderColor: "#dc2626",
            backgroundColor: "#dc2626",
            pointRadius: 6,
            pointHoverRadius: 8,
            showLine: false,
        });
    }

    if (chartInstance) {
        chartInstance.destroy();
    }
    chartInstance = new Chart($("chart"), {
        type: "line",
        data: { datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false, // instant redraw when sliders move
            interaction: { mode: "nearest", intersect: false },
            scales: {
                x: {
                    type: "linear",
                    min: 0,
                    max: maxWeek,
                    title: { display: true, text: "Weeks" },
                    grid: { color: "#eef0f3" },
                },
                y: {
                    title: { display: true, text: "Balance ($)" },
                    grid: { color: "#eef0f3" },
                },
            },
            plugins: {
                legend: { labels: { boxWidth: 24, usePointStyle: false } },
                tooltip: {
                    callbacks: {
                        title: (items) => "Week " + items[0].parsed.x,
                        label: (item) => `${item.dataset.label}: ${money(item.parsed.y)}`,
                    },
                },
            },
        },
    });
}

// ---------------------------------------------------------------------------
// AI analysis (block 1)
// ---------------------------------------------------------------------------

async function analyze() {
    const btn = $("analyzeBtn");
    const text = $("userText").value.trim();
    const files = $("fileInput").files;

    if (!text && files.length === 0) {
        showBanner($("analyzeBanner"), "Add a short text or at least one image first.", "error");
        return;
    }
    if (files.length > 3) {
        showBanner($("analyzeBanner"), "Too many images — the limit is 3.", "error");
        return;
    }

    const formData = new FormData();
    formData.append("text", text);
    for (const file of files) formData.append("images", file);

    btn.disabled = true;
    btn.textContent = "Analyzing…";
    showBanner($("analyzeBanner"), "The AI is reading your data…", "notice");

    try {
        const resp = await fetch("/api/parse", { method: "POST", body: formData });
        const data = await resp.json();
        if (!data.ok) {
            // Day 5: categorize failures. AI availability problems are a
            // calm yellow notice; bad user input is a clear red hint.
            // In BOTH cases the currently open plan stays untouched.
            const kind = data.kind || "bad_input";
            const detail = escapeHtml(data.error || "Something went wrong.");
            if (kind === "ai_unavailable") {
                showBanner(
                    $("analyzeBanner"),
                    `The AI service is unavailable right now, but you can edit the numbers manually below. Your current plan stays untouched. <span class="banner-detail">(${detail})</span>`,
                    "notice"
                );
            } else if (kind === "rate_limited") {
                showBanner($("analyzeBanner"), detail, "notice");
            } else if (kind === "refusal") {
                showBanner($("analyzeBanner"), detail, "notice");
            } else {
                // "not_found", "bad_input", anything else — red hint.
                showBanner($("analyzeBanner"), detail, "error");
            }
            return;
        }
        applyParsedPlan(data.plan);
        // Show the AI's own recommendation note together with the success text.
        const note = (data.plan.notes || "").trim();
        showBanner(
            $("analyzeBanner"),
            "Extracted! Check and edit the numbers below — the chart is already updated."
            + (note ? `<span class="banner-detail">AI advice: ${escapeHtml(note)}</span>` : ""),
            "success"
        );
    } catch (err) {
        showBanner($("analyzeBanner"), "Connection problem — the AI service was not reached.", "error");
    } finally {
        btn.disabled = false;
        btn.textContent = "Analyze with AI";
    }
}

function applyParsedPlan(plan) {
    state.goal_name = plan.goal_name || state.goal_name;
    state.goal_price = plan.goal_price || state.goal_price;
    state.currency = plan.currency || "USD";
    // Money the user says they already have ("I already have $1000").
    state.start_balance = Number(plan.start_balance) || 0;
    state.weekly_income = plan.weekly_income || 0;
    state.income_source = plan.income_source || "AI";
    state.expenses = (plan.expenses || []).map((e) => ({
        name: e.name,
        amount: e.amount,
        source: e.source || "AI",
    }));
    state.sliders = (plan.sliders || []).map((s) => ({
        label: s.label,
        description: s.description || "",
        max_weekly_saving: s.max_weekly_saving,
        position: 0,
    }));
    while (state.sliders.length < 3) {
        const fallback = [
            { label: "Fewer takeout snacks", max_weekly_saving: 4 },
            { label: "Cancel one unused subscription", max_weekly_saving: 8 },
            { label: "Small legal side job", max_weekly_saving: 10 },
        ][state.sliders.length];
        state.sliders.push({ ...fallback, description: "", position: 0 });
    }
    state.notes = plan.notes || "";
    state.model = plan.model || null;
    $("planTitle").value = state.goal_name;
    renderAll();
}

function renderAll() {
    renderGoalInputs();
    renderTable();
    renderSliders();
    runSimulate();
}

// ---------------------------------------------------------------------------
// Saved plans (side list)
// ---------------------------------------------------------------------------

async function loadPlanList() {
    try {
        const resp = await fetch("/api/plans");
        const data = await resp.json();
        if (!data.ok) return;
        renderPlanList(data.plans);
    } catch (err) {
        /* side list is non-critical; leave the previous state */
    }
}

function renderPlanList(plans) {
    const list = $("planList");
    if (!plans.length) {
        list.innerHTML = `
            <li class="plan-empty">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                    <path d="M4 6h16v13H4z"/><path d="M4 10h16"/><path d="M9 15h6"/>
                </svg>
                <span class="plan-empty-title">No saved plans yet</span>
                <span class="muted small">Set a goal and press "Save plan"</span>
            </li>`;
        return;
    }
    list.innerHTML = plans
        .map(
            (p) => `
        <li class="plan-item">
            <button class="plan-load" data-id="${p.id}" title="Open this plan">
                <span class="plan-title">${escapeHtml(p.title)}</span>
                <span class="plan-date muted">${escapeHtml((p.created_at || "").slice(0, 10))}</span>
            </button>
            <button class="btn-del" data-del="${p.id}" title="Delete plan">&times;</button>
        </li>`
        )
        .join("");

    list.querySelectorAll(".plan-load").forEach((el) =>
        el.addEventListener("click", () => loadPlan(Number(el.dataset.id)))
    );
    list.querySelectorAll(".btn-del").forEach((el) =>
        el.addEventListener("click", async () => {
            await fetch(`/api/plans/${el.dataset.del}`, { method: "DELETE" });
            loadPlanList();
        })
    );
}

async function loadPlan(id) {
    try {
        const resp = await fetch(`/api/plans/${id}`);
        const data = await resp.json();
        if (!data.ok) {
            showBanner($("planBanner"), escapeHtml(data.error), "error");
            return;
        }
        state = mergeState(data.plan);
        $("planTitle").value = data.title;
        renderAll();
        showBanner($("planBanner"), `Opened "${escapeHtml(data.title)}".`, "success");
    } catch (err) {
        showBanner($("planBanner"), "Connection problem while loading the plan.", "error");
    }
}

function mergeState(saved) {
    const merged = structuredClone(DEFAULT_STATE);
    Object.assign(merged, saved || {});
    merged.expenses = (saved && saved.expenses) || [];
    merged.sliders = ((saved && saved.sliders) || []).map((s) => ({ ...s }));
    while (merged.sliders.length < 3) {
        merged.sliders.push({ ...DEFAULT_STATE.sliders[merged.sliders.length] });
    }
    merged.sliders = merged.sliders.slice(0, 3);
    merged.stress = Object.assign(
        { enabled: false, week: 3, amount: 40 },
        (saved && saved.stress) || {}
    );
    merged.sliders.forEach((s) => {
        s.position = Number(s.position) || 0;
        s.max_weekly_saving = Number(s.max_weekly_saving) || 0;
    });
    merged.expenses.forEach((e) => {
        e.amount = Number(e.amount) || 0;
    });
    return merged;
}

async function saveCurrentPlan() {
    const title = $("planTitle").value.trim() || state.goal_name;
    if (!title) {
        showBanner($("planBanner"), "Give your plan a title first.", "error");
        return;
    }
    try {
        const resp = await fetch("/api/plans", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title, plan: state }),
        });
        const data = await resp.json();
        if (!data.ok) {
            showBanner($("planBanner"), escapeHtml(data.error), "error");
            return;
        }
        showBanner($("planBanner"), `Saved "${escapeHtml(title)}" — refresh the page, it stays.`, "success");
        loadPlanList();
    } catch (err) {
        showBanner($("planBanner"), "Connection problem while saving.", "error");
    }
}

// ---------------------------------------------------------------------------
// Wiring
// ---------------------------------------------------------------------------

function renderFilePreview() {
    const files = Array.from($("fileInput").files);
    $("filePreview").innerHTML = files
        .map((f) => `<span class="badge badge-file">${escapeHtml(f.name)}</span>`)
        .join("");
}

function init() {
    $("analyzeBtn").addEventListener("click", analyze);
    $("fileInput").addEventListener("change", renderFilePreview);
    $("addExpenseBtn").addEventListener("click", () => {
        state.expenses.push({ name: "New expense", amount: 5, source: "manual" });
        renderTable();
        scheduleSim();
    });
    $("savePlanBtn").addEventListener("click", saveCurrentPlan);

    // Goal / balance / stress inputs: every change recalculates the chart.
    const bindNumber = (id, setter) => {
        $(id).addEventListener("input", (e) => {
            setter(Math.max(0, Number(e.target.value) || 0));
            scheduleSim();
        });
    };
    $("goalName").addEventListener("input", (e) => {
        state.goal_name = e.target.value;
        scheduleSim();
    });
    bindNumber("goalPrice", (v) => (state.goal_price = v));
    bindNumber("startBalance", (v) => (state.start_balance = v));

    $("stressEnabled").addEventListener("change", (e) => {
        state.stress.enabled = e.target.checked;
        scheduleSim();
    });
    bindNumber("stressAmount", (v) => (state.stress.amount = v));
    $("stressWeek").addEventListener("input", (e) => {
        state.stress.week = Math.max(1, Number(e.target.value) || 1);
        scheduleSim();
    });

    renderAll();
    loadPlanList();
}

document.addEventListener("DOMContentLoaded", init);
