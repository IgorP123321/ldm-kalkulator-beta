import re
import streamlit as st
import matplotlib.pyplot as plt
import matplotlib.patches as patches

st.set_page_config(page_title="Kalkulator LDM — Planowanie Załadunku", layout="wide")
st.title("Kalkulator LDM — Planowanie Załadunku i Piętrowania")

# --- PANEL BOCZNY: NACZEPA I LIMIT LDM ---
with st.sidebar:
    st.header("Parametry naczepy")
    trailer_len = st.number_input("Długość naczepy [cm]", value=1360, step=10)
    trailer_wid = st.number_input("Szerokość naczepy [cm]", value=245, step=5)
    trailer_h = st.number_input("Wysokość wewnętrzna [cm]", value=270, step=5, help="270 cm standard, 300 cm mega")
    max_weight_kg = st.number_input("Maksymalna ładowność [kg]", value=24000, step=500)

    st.divider()
    st.header("Limit / dostępny LDM")
    use_ldm_limit = st.checkbox("Weryfikuj limit LDM", value=True)
    target_ldm = st.number_input(
        "Dostępny / maksymalny LDM [m]",
        min_value=0.1,
        max_value=30.0,
        value=6.0,
        step=0.1,
        disabled=not use_ldm_limit,
        help="Dostępna przestrzeń ładunkowa w metrach bieżących (np. u klienta lub na doładunku)",
    )

    st.divider()
    st.header("Gotowe pozycje")
    if st.button("+ 4× EPAL (120×80, wys. 140, 400 kg, piętrowanie)", use_container_width=True):
        st.session_state.cargo.append({"name": "EPAL", "l": 120, "w": 80, "h": 140, "kg": 400, "qty": 4, "rot": True, "stack": True})
        st.rerun()
    if st.button("+ 2× Przemysłowa (120×100, wys. 130, 600 kg, piętrowanie)", use_container_width=True):
        st.session_state.cargo.append({"name": "Przemysłowa", "l": 120, "w": 100, "h": 130, "kg": 600, "qty": 2, "rot": True, "stack": True})
        st.rerun()
    if st.button("+ 2× Długa (240×80, wys. 100, 800 kg, bez piętrowania)", use_container_width=True):
        st.session_state.cargo.append({"name": "Długa", "l": 240, "w": 80, "h": 100, "kg": 800, "qty": 2, "rot": True, "stack": False})
        st.rerun()

# --- STAN APLIKACJI ---
if "cargo" not in st.session_state:
    st.session_state.cargo = [
        {"name": "EPAL", "l": 120, "w": 80, "h": 120, "kg": 450, "qty": 6, "rot": True, "stack": True},
        {"name": "EPAL lekki", "l": 120, "w": 80, "h": 110, "kg": 250, "qty": 4, "rot": True, "stack": True},
        {"name": "Skrzynia", "l": 200, "w": 100, "h": 150, "kg": 900, "qty": 2, "rot": False, "stack": False},
    ]


# --- PARSER TEKSTOWY ---
def parse_cargo_text(raw_text: str):
    parsed = []
    errors = []

    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        lower = line.lower()
        stack = False if ("no-stack" in lower or "niepiętrow" in lower or "nie pietrow" in lower or "bez piętrow" in lower) else True
        rot = False if ("no-rot" in lower or "bez obr" in lower) else True

        qty = 1
        qty_match = re.match(r"^\s*(\d+)\s*(?:x|×|szt\.?)\b(.*)$", line, flags=re.IGNORECASE)
        rest = line
        if qty_match:
            qty = max(1, int(qty_match.group(1)))
            rest = qty_match.group(2).strip()

        dims_match = re.search(
            r"(\d+(?:[.,]\d+)?)\s*[x×*]\s*(\d+(?:[.,]\d+)?)(?:\s*[x×*]\s*(\d+(?:[.,]\d+)?))?(?:\s*[x×*]\s*(\d+(?:[.,]\d+)?))?",
            rest,
            flags=re.IGNORECASE,
        )
        if not dims_match:
            errors.append(f"Wiersz {line_no}: nie wykryto wymiarów (np. 120x80x140) -> `{line}`")
            continue

        l_val = int(round(float(dims_match.group(1).replace(",", "."))))
        w_val = int(round(float(dims_match.group(2).replace(",", "."))))
        h_val = int(round(float(dims_match.group(3).replace(",", ".")))) if dims_match.group(3) else 120

        kg_val = 300
        kg_match = re.search(r"(\d+(?:[.,]\d+)?)\s*kg\b", rest, flags=re.IGNORECASE)
        if kg_match:
            kg_val = max(1, int(round(float(kg_match.group(1).replace(",", ".")))))
        elif dims_match.group(4):
            kg_val = max(1, int(round(float(dims_match.group(4).replace(",", ".")))))

        prefix = rest[: dims_match.start()].strip(" -–—:,;")
        prefix = re.sub(r"\b(no-stack|no-rot|stack|bez piętrowania|niepiętrowalne)\b", "", prefix, flags=re.IGNORECASE).strip()
        name = prefix if prefix else f"Pozycja {l_val}×{w_val}"

        parsed.append({
            "name": name,
            "l": l_val,
            "w": w_val,
            "h": h_val,
            "kg": kg_val,
            "qty": qty,
            "rot": rot,
            "stack": stack,
        })

    return parsed, errors


st.subheader("Wprowadzanie pozycji ładunkowych")

tab_paste, tab_form = st.tabs(["Import z tekstu", "Formularz pozycji"])

with tab_paste:
    sample_txt = "6x EPAL 120x80x130 450kg stack\n2x Skrzynia 200x100x150 900kg no-stack"
    pasted_txt = st.text_area(
        "Lista pozycji (po jednej w wierszu)",
        value=sample_txt,
        height=95,
        help="Przykładowy format: [ilość x] [nazwa] [dł×szer×wys w cm] [waga kg] [stack / no-stack]",
    )
    p_col1, p_col2, p_col3 = st.columns([2, 2, 4])
    if p_col1.button("Dopisz do listy", type="primary", use_container_width=True):
        new_items, parse_errs = parse_cargo_text(pasted_txt)
        for err in parse_errs:
            st.warning(err)
        if new_items:
            st.session_state.cargo.extend(new_items)
            st.rerun()
    if p_col2.button("Zastąp listę", use_container_width=True):
        new_items, parse_errs = parse_cargo_text(pasted_txt)
        for err in parse_errs:
            st.warning(err)
        if new_items:
            st.session_state.cargo = new_items
            st.rerun()

with tab_form:
    with st.form("add_cargo_form", clear_on_submit=False):
        c1, c2, c3, c4, c5, c6 = st.columns([2, 1, 1, 1, 1, 1])
        name = c1.text_input("Nazwa", value="Towar")
        l = c2.number_input("Długość [cm]", min_value=10, max_value=1360, value=120, step=10)
        w = c3.number_input("Szerokość [cm]", min_value=10, max_value=245, value=80, step=5)
        h = c4.number_input("Wysokość [cm]", min_value=10, max_value=320, value=130, step=10)
        kg = c5.number_input("Waga / szt. [kg]", min_value=1, max_value=25000, value=400, step=50)
        qty = c6.number_input("Liczba szt.", min_value=1, max_value=100, value=2, step=1)

        f1, f2, f3 = st.columns([1, 1, 2])
        rot = f1.checkbox("Obrót o 90°", value=True)
        stack = f2.checkbox("Dopuszczenie do piętrowania", value=True)
        submitted = f3.form_submit_button("Dodaj pozycję", type="primary", use_container_width=True)

    if submitted:
        st.session_state.cargo.append({
            "name": name, "l": l, "w": w, "h": h, "kg": kg, "qty": qty, "rot": rot, "stack": stack
        })
        st.rerun()

# --- LISTA ŁADUNKU ---
if st.session_state.cargo:
    st.markdown("**Zestawienie pozycji ładunkowych:**")
    for i, item in enumerate(st.session_state.cargo):
        col_txt, col_del = st.columns([9, 1])
        st_txt = "piętrowanie: tak" if item["stack"] else "piętrowanie: nie"
        rt_txt = "obrót 90°: tak" if item["rot"] else "obrót 90°: nie"
        col_txt.write(
            f"`{i+1}.` **{item['name']}** — {item['l']}×{item['w']}×{item['h']} cm | "
            f"**{item['kg']} kg/szt.** | **{item['qty']} szt.** | *{st_txt}, {rt_txt}*"
        )
        if col_del.button("Usuń", key=f"del_{i}"):
            st.session_state.cargo.pop(i)
            st.rerun()
    if st.button("Wyczyść listę"):
        st.session_state.cargo = []
        st.rerun()


def _calc_weight_balance(placed_slots, trailer_len_cm, total_kg):
    """Orientacyjny środek ciężkości ładunku wzdłuż osi X (od przodu naczepy)."""
    if not placed_slots or total_kg <= 0 or trailer_len_cm <= 0:
        return None

    weighted_x_sum = 0.0
    front_kg = 0.0
    mid_kg = 0.0
    rear_kg = 0.0

    for s in placed_slots:
        slot_kg = s["bottom"]["kg"] + (s["top"]["kg"] if s["top"] is not None else 0)
        center_x = s["x"] + s["ol"] / 2.0
        weighted_x_sum += slot_kg * center_x

        ratio = center_x / trailer_len_cm
        if ratio < 0.35:
            front_kg += slot_kg
        elif ratio <= 0.68:
            mid_kg += slot_kg
        else:
            rear_kg += slot_kg

    cog_x_cm = weighted_x_sum / total_kg
    cog_pct = (cog_x_cm / trailer_len_cm) * 100.0

    return {
        "cog_x_cm": cog_x_cm,
        "cog_pct": cog_pct,
        "front_kg": front_kg,
        "mid_kg": mid_kg,
        "rear_kg": rear_kg,
    }


def _run_single_pass(units_sorted, max_l, max_w, max_h):
    oriented = []
    unfit_dims = []
    for u in units_sorted:
        opts = [(u["l"], u["w"])]
        if u["rot"] and u["l"] != u["w"]:
            opts.append((u["w"], u["l"]))
        valid = [(ol, ow) for (ol, ow) in opts if ol <= max_l and ow <= max_w]
        if not valid or u["h"] > max_h:
            unfit_dims.append(u)
            continue
        oriented.append({**u, "valid_opts": valid})

    base_slots = []
    overflow_items = list(unfit_dims)

    for item in oriented:
        ol_base, ow_base = min(item["valid_opts"], key=lambda o: (o[1], o[0]))
        placed_on_top = False
        if item["stack"]:
            for slot in base_slots:
                bottom = slot["bottom"]
                if (
                    slot["top"] is None
                    and bottom["stack"]
                    and slot["ol"] == ol_base
                    and slot["ow"] == ow_base
                    and bottom["h"] + item["h"] <= max_h
                ):
                    if item["kg"] > bottom["kg"]:
                        slot["top"] = bottom
                        slot["bottom"] = item
                    else:
                        slot["top"] = item
                    placed_on_top = True
                    break
        if not placed_on_top:
            base_slots.append({
                "bottom": item,
                "top": None,
                "ol": ol_base,
                "ow": ow_base,
                "valid_opts": item["valid_opts"],
            })

    rows = []
    placed_slots = []

    def try_place_in_existing_rows(valid_opts):
        best = None
        for r_idx, r in enumerate(rows):
            for (ol, ow) in valid_opts:
                if r["used_y"] + ow <= max_w and ol <= r["len"]:
                    rem_y = max_w - (r["used_y"] + ow)
                    rem_l = r["len"] - ol
                    score = (rem_y + rem_l, rem_y, r_idx)
                    cand = (score, r_idx, r["x"], r["used_y"], ol, ow)
                    if best is None or cand[0] < best[0]:
                        best = cand
        if best is not None:
            _, r_idx, px, py, pol, pow_w = best
            rows[r_idx]["used_y"] += pow_w
            slot_obj = {"x": px, "y": py, "ol": pol, "ow": pow_w}
            rows[r_idx]["slots"].append(slot_obj)
            return slot_obj
        return None

    for slot in base_slots:
        existing_match = try_place_in_existing_rows(slot["valid_opts"])
        if existing_match is not None:
            placed_slots.append({**slot, **existing_match})
            continue

        cur_x = rows[-1]["x"] if rows else 0
        row_len = rows[-1]["len"] if rows else 0
        cur_y = rows[-1]["used_y"] if rows else 0
        has_rows = len(rows) > 0

        best_choice = None
        cur_max_x = max((s["x"] + s["ol"] for s in placed_slots), default=0)

        for (ol, ow) in slot["valid_opts"]:
            if has_rows and cur_y + ow <= max_w and cur_x + ol <= max_l and ol <= row_len:
                new_max_x = max(cur_max_x, cur_x + ol)
                waste_y = max_w - (cur_y + ow)
                waste_l = row_len - ol
                score = (new_max_x, waste_y, waste_l, ol)
                cand = (score, "append", cur_x, cur_y, ol, ow, row_len, cur_y + ow)
                if best_choice is None or cand[0] < best_choice[0]:
                    best_choice = cand

            next_x = (rows[-1]["x"] + rows[-1]["len"]) if has_rows else 0
            if ow <= max_w and next_x + ol <= max_l:
                new_max_x = max(cur_max_x, next_x + ol)
                waste_y = max_w - ow
                score = (new_max_x + 2, waste_y, ol, ow)
                cand = (score, "new_row", next_x, 0, ol, ow, ol, ow)
                if best_choice is None or cand[0] < best_choice[0]:
                    best_choice = cand

        if best_choice is not None:
            _, mode, px, py, pol, pow_w, n_row_len, n_used_y = best_choice
            if mode == "append":
                rows[-1]["used_y"] = n_used_y
                rows[-1]["slots"].append({"x": px, "y": py, "ol": pol, "ow": pow_w})
            else:
                rows.append({"x": px, "len": n_row_len, "used_y": n_used_y, "slots": [{"x": px, "y": py, "ol": pol, "ow": pow_w}]})
            placed_slots.append({**slot, "x": px, "y": py, "ol": pol, "ow": pow_w})
        else:
            overflow_items.append(slot["bottom"])
            if slot["top"] is not None:
                overflow_items.append(slot["top"])

    used_len_cm = max((s["x"] + s["ol"] for s in placed_slots), default=0)
    used_area_m2 = sum(
        (s["ol"] / 100.0) * (s["ow"] / 100.0) * (2 if s["top"] is not None else 1)
        for s in placed_slots
    )
    total_kg = sum(
        s["bottom"]["kg"] + (s["top"]["kg"] if s["top"] is not None else 0)
        for s in placed_slots
    )
    stacked_pairs = sum(1 for s in placed_slots if s["top"] is not None)
    loaded_units = sum(1 + (1 if s["top"] is not None else 0) for s in placed_slots)

    last_row_pocket = None
    if rows:
        last_r = rows[-1]
        free_w_cm = max(0, max_w - last_r["used_y"])
        if free_w_cm >= 20:
            last_row_pocket = {
                "x": last_r["x"],
                "y": last_r["used_y"],
                "l": last_r["len"],
                "w": free_w_cm,
            }

    box_area_m2 = (used_len_cm / 100.0) * (max_w / 100.0)
    floor_used_m2 = sum((s["ol"] / 100.0) * (s["ow"] / 100.0) for s in placed_slots)
    wasted_floor_m2 = max(0.0, box_area_m2 - floor_used_m2)
    objective = (len(overflow_items), used_len_cm, round(wasted_floor_m2, 4))

    return {
        "objective": objective,
        "slots": placed_slots,
        "overflow": overflow_items,
        "used_len_cm": used_len_cm,
        "used_area_m2": used_area_m2,
        "total_kg": total_kg,
        "stacked_pairs": stacked_pairs,
        "loaded_units": loaded_units,
        "last_row_pocket": last_row_pocket,
        "wasted_floor_m2": wasted_floor_m2,
    }


def plan_loading_multi_pass(items, max_l, max_w, max_h):
    raw_units = []
    palette = ["#2563EB", "#D97706", "#059669", "#DC2626", "#7C3AED", "#0891B2"]
    for idx, it in enumerate(items):
        for _ in range(it["qty"]):
            raw_units.append({
                "name": it["name"],
                "l": it["l"],
                "w": it["w"],
                "h": it["h"],
                "kg": it["kg"],
                "rot": it["rot"],
                "stack": it["stack"],
                "color": palette[idx % len(palette)],
            })

    strategies = [
        lambda u: (u["l"] * u["w"], u["h"], u["kg"]),
        lambda u: (max(u["l"], u["w"]), u["l"] * u["w"], u["kg"]),
        lambda u: (u["kg"], u["l"] * u["w"], u["h"]),
        lambda u: (min(u["l"], u["w"]), u["l"] * u["w"], u["h"]),
    ]

    best_plan = None
    for key_fn in strategies:
        ordered = sorted(raw_units, key=key_fn, reverse=True)
        res = _run_single_pass(ordered, max_l, max_w, max_h)
        if best_plan is None or res["objective"] < best_plan["objective"]:
            best_plan = res

    return best_plan


plan = plan_loading_multi_pass(st.session_state.cargo, trailer_len, trailer_wid, trailer_h)
slots = plan["slots"]
overflow = plan["overflow"]
used_cm = plan["used_len_cm"]
used_area_m2 = plan["used_area_m2"]
total_kg = plan["total_kg"]
stacked_pairs = plan["stacked_pairs"]
loaded_units = plan["loaded_units"]
pocket = plan["last_row_pocket"]
balance = _calc_weight_balance(slots, trailer_len, total_kg)

ldm_line = round(used_cm / 100.0, 2)
ldm_free_tail = round(max(0.0, (trailer_len - used_cm) / 100.0), 2)
ldm_area_equiv = round(used_area_m2 / 2.4, 2)

# --- PODSUMOWANIE OPERACYJNE ---
st.divider()
st.subheader("Podsumowanie załadunku, limitu LDM i masy")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Zajęty LDM (oś)", f"{ldm_line:.2f} m", f"wolny odcinek: {ldm_free_tail:.2f} m")
k2.metric("LDM (ekwiwalent pow.)", f"{ldm_area_equiv:.2f} m", f"luki w pasie: {plan['wasted_floor_m2']:.2f} m²")
k3.metric("Masa łączna", f"{total_kg:,} kg".replace(",", " "), f"limit: {max_weight_kg:,} kg".replace(",", " "))
k4.metric("Jednostki / Piętra", f"{loaded_units} szt.", f"spiętrowane: {stacked_pairs} par")

if balance:
    cog_m = balance["cog_x_cm"] / 100.0
    st.caption(
        f"Szacowany środek ciężkości ładunku: **{cog_m:.2f} m** od ściany przedniej ({balance['cog_pct']:.0f}% długości naczepy) | "
        f"Rozkład masy: przód **{balance['front_kg']:.0f} kg**, środek **{balance['mid_kg']:.0f} kg**, tył **{balance['rear_kg']:.0f} kg** "
        f"(szacunek planistyczny; naciski na osie podlegają weryfikacji na wadze i przez kierowcę)."
    )
    if total_kg > 8000 and balance["cog_pct"] < 22:
        st.warning("Znaczna część masy znajduje się w przedniej strefie naczepy — przy ciężkim ładunku należy zwrócić uwagę na obciążenie osi napędowej ciągnika.")
    elif total_kg > 8000 and balance["cog_pct"] > 72:
        st.warning("Znaczna część masy znajduje się w tylnej strefie naczepy — należy zweryfikować obciążenie osi naczepy oraz wyważenie zestawu.")

if use_ldm_limit and not overflow:
    diff_ldm = round(target_ldm - ldm_line, 2)
    if diff_ldm >= 0:
        st.success(f"Ładunek mieści się w limicie {target_ldm:.2f} LDM — zapas wynosi **{diff_ldm:.2f} LDM**.")
    else:
        st.error(f"Przekroczono limit {target_ldm:.2f} LDM o **{abs(diff_ldm):.2f} LDM** (wymagane minimum: {ldm_line:.2f} LDM).")

free_tail_cm = max(0, trailer_len - used_cm)
if pocket:
    st.info(
        f"**Wolna przestrzeń:** na końcu naczepy pozostaje **{ldm_free_tail:.2f} m** ({free_tail_cm} cm), "
        f"a w ostatnim rzędzie dostępna jest wolna przestrzeń **{pocket['l']} cm (dł.) × {pocket['w']} cm (szer.)**."
    )
else:
    st.info(f"**Wolna przestrzeń:** na końcu naczepy pozostaje **{ldm_free_tail:.2f} m** ({free_tail_cm} cm).")

if overflow:
    st.error(f"Poza planem załadunku: {len(overflow)} szt. (należy zweryfikować wymiary pozycji, wysokość wewnętrzną lub długość naczepy).")
if total_kg > max_weight_kg:
    st.error(f"Przekroczono maksymalną ładowność o {total_kg - max_weight_kg} kg.")
elif total_kg > max_weight_kg * 0.9:
    st.warning("Ładunek zbliża się do maksymalnej ładowności (>90% limitu) — należy kontrolować rozkład masy.")

# --- SCHEMAT ZAŁADUNKU ---
fig, ax = plt.subplots(figsize=(12, 3.2))
ax.add_patch(patches.Rectangle((0, 0), trailer_len, trailer_wid, fill=False, edgecolor="#111827", linewidth=2.2))

if use_ldm_limit:
    limit_cm = target_ldm * 100.0
    if 0 <= limit_cm <= trailer_len:
        ax.axvline(limit_cm, color="#DC2626", linestyle="--", linewidth=1.6)
        ax.text(limit_cm, trailer_wid + 4, f"Limit {target_ldm:.2f} LDM", color="#DC2626", fontsize=7.5, fontweight="bold", ha="center")

if pocket:
    ax.add_patch(
        patches.Rectangle(
            (pocket["x"], pocket["y"]), pocket["l"], pocket["w"],
            facecolor="#10B981", edgecolor="#047857", linestyle=":", linewidth=1.2, alpha=0.22
        )
    )
    ax.text(
        pocket["x"] + pocket["l"] / 2, pocket["y"] + pocket["w"] / 2,
        f"WOLNE {pocket['l']}×{pocket['w']}", color="#065F46", ha="center", va="center", fontsize=6.5, fontweight="bold"
    )

if free_tail_cm > 0:
    ax.add_patch(
        patches.Rectangle(
            (used_cm, 0), free_tail_cm, trailer_wid,
            facecolor="#E5E7EB", edgecolor="#9CA3AF", linestyle="--", linewidth=1.0, alpha=0.35
        )
    )
    if free_tail_cm >= 45:
        ax.text(
            used_cm + free_tail_cm / 2, trailer_wid / 2,
            f"WOLNE\n{ldm_free_tail:.2f} m", color="#374151", ha="center", va="center", fontsize=7.5, fontweight="bold"
        )

for s in slots:
    has_top = s["top"] is not None
    label = f"{s['ol']}×{s['ow']}\n" + ("2x STACK" if has_top else f"{s['bottom']['h']}cm")
    ax.add_patch(
        patches.Rectangle(
            (s["x"], s["y"]), s["ol"], s["ow"],
            facecolor=s["bottom"]["color"], edgecolor="white", linewidth=1.4, alpha=0.88
        )
    )
    if has_top:
        ax.plot(
            [s["x"], s["x"] + s["ol"]], [s["y"], s["y"] + s["ow"]],
            color="white", linestyle="--", linewidth=0.9, alpha=0.75
        )
    ax.text(
        s["x"] + s["ol"] / 2, s["y"] + s["ow"] / 2,
        label, color="white", ha="center", va="center", fontsize=7.5, fontweight="bold"
    )

if balance:
    ax.scatter(
        [balance["cog_x_cm"]], [trailer_wid / 2.0],
        color="#FACC15", edgecolor="#111827", s=70, zorder=5, marker="o"
    )
    ax.text(
        balance["cog_x_cm"], -8,
        f"ŚC: {balance['cog_x_cm']/100:.2f}m", color="#111827", ha="center", va="top", fontsize=7, fontweight="bold"
    )

ax.set_xlim(-20, trailer_len + 20)
ax.set_ylim(-22, trailer_wid + 20)
ax.set_aspect("equal")
ax.set_xlabel("Długość naczepy [cm]")
ax.set_ylabel("Szerokość naczepy [cm]")
ax.set_title(f"Schemat załadunku — {ldm_line:.2f} LDM zajęte | {ldm_free_tail:.2f} LDM wolne | {total_kg} kg")
st.pyplot(fig)

# --- PODSUMOWANIE DO SKOPIOWANIA ---
with st.expander("Zestawienie do skopiowania"):
    cog_info = f" | ŚC: {balance['cog_x_cm']/100:.2f} m" if balance else ""
    summary_txt = (
        f"Pozycje: {loaded_units} szt. (piętrowane: {stacked_pairs} par) | "
        f"LDM: {ldm_line:.2f} m (wolne na końcu: {ldm_free_tail:.2f} m) | "
        f"Masa: {total_kg} kg{cog_info}"
    )
    st.code(summary_txt, language="text")