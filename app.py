import streamlit as st
import psycopg2
import pandas as pd
import plotly.express as px
import json
import time
from datetime import date, timedelta

st.set_page_config(page_title="VickyFit | CafeCal + Hevy", page_icon="🏋️", layout="wide")

# --- DATABASE CONNECTION ---
def get_connection():
    return psycopg2.connect(st.secrets["DB_URL"])

# --- SIDEBAR: DAILY TARGETS & REST TIMER ---
with st.sidebar:
    st.header("🎯 Daily Goals")
    cal_goal = st.number_input("Calorie Goal (kcal)", min_value=1000, max_value=6000, value=2200, step=50)
    pro_goal = st.number_input("Protein Goal (g)", min_value=50, max_value=400, value=140, step=5)
    
    st.divider()
    st.header("⏱️ Hevy Rest Timer")
    rest_sec = st.selectbox("Rest Duration", [60, 90, 120, 180], index=1)
    if st.button("▶️ Start Rest Countdown", use_container_width=True):
        timer_placeholder = st.empty()
        for remaining in range(rest_sec, -1, -1):
            mins, secs = divmod(remaining, 60)
            timer_placeholder.metric("Rest Remaining", f"{mins:02d}:{secs:02d}")
            time.sleep(1)
        timer_placeholder.success("🔥 Time's up! Next set!")

st.title("🏋️ VickyFit — CafeCal + Hevy All-in-One")

tab_dash, tab_food, tab_gym, tab_weight, tab_analytics = st.tabs([
    "📊 Dashboard",
    "🍽️ CafeCal (Nutrition & Uploads)",
    "💪 Hevy (Workout Logger)",
    "⚖️ Weight Tracker",
    "📈 Progress & PRs"
])

# ==========================================
# TAB 1: UNIFIED DASHBOARD
# ==========================================
with tab_dash:
    selected_day = st.date_input("Viewing Date", value=date.today())
    conn = get_connection()
    
    cal_df = pd.read_sql("SELECT * FROM calorie_logs WHERE log_date = %s", conn, params=(selected_day,))
    wk_df = pd.read_sql("SELECT * FROM workout_logs WHERE log_date = %s ORDER BY id ASC", conn, params=(selected_day,))
    wt_df = pd.read_sql("SELECT weight_kg FROM weight_logs ORDER BY log_date DESC, id DESC LIMIT 1", conn)
    conn.close()

    total_cal = int(cal_df["calories"].sum()) if not cal_df.empty else 0
    total_pro = round(float(cal_df["protein_g"].sum()), 1) if not cal_df.empty else 0
    total_carbs = round(float(cal_df["carbs_g"].sum()), 1) if not cal_df.empty else 0
    total_fats = round(float(cal_df["fats_g"].sum()), 1) if not cal_df.empty else 0
    total_volume = round(float((wk_df["sets"] * wk_df["reps"] * wk_df["weight_kg"]).sum()), 1) if not wk_df.empty else 0
    latest_wt = f"{wt_df['weight_kg'].iloc[0]} kg" if not wt_df.empty else "Not logged"

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Calories", f"{total_cal} / {cal_goal}", f"{cal_goal - total_cal} left")
    c2.metric("Protein", f"{total_pro}g / {pro_goal}g")
    c3.metric("Carbs / Fats", f"{total_carbs}g / {total_fats}g")
    c4.metric("Gym Volume", f"{total_volume} kg", f"{len(wk_df)} sets")
    c5.metric("Body Weight", latest_wt)

    st.progress(min(total_cal / cal_goal, 1.0))

    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("🍽️ Meals Logged")
        if not cal_df.empty:
            st.dataframe(cal_df[["meal_type", "cuisine", "food_name", "calories", "protein_g"]], use_container_width=True, hide_index=True)
        else:
            st.info("No meals logged for this date.")

    with col_right:
        st.subheader("💪 Workout Logged")
        if not wk_df.empty:
            st.dataframe(wk_df[["target_muscle", "equipment", "exercise_name", "set_number", "reps", "weight_kg"]], use_container_width=True, hide_index=True)
        else:
            st.info("No gym sets logged for this date.")

# ==========================================
# TAB 2: CAFECAL (MULTI-CUISINE + ANY FORMAT UPLOAD)
# ==========================================
with tab_food:
    st.subheader("🍽️ CafeCal Multi-Cuisine Nutrition Tracker")
    foods_df = pd.read_csv("foods.csv")

    mode = st.radio("Choose Logging Mode:", [
        "1️⃣ Multi-Cuisine Database Picker",
        "2️⃣ Quick Text Meal Parser (e.g. '2 idli, 1 scoop whey')",
        "3️⃣ Upload Any File (CSV / Excel / JSON)"
    ], horizontal=True)

    # --- MODE 1: MULTI-CUISINE PICKER ---
    if mode == "1️⃣ Multi-Cuisine Database Picker":
        col_a, col_b, col_c = st.columns([1, 2, 1])
        with col_a:
            meal_type = st.selectbox("Meal Slot", ["Breakfast", "Lunch", "Pre-Workout", "Post-Workout", "Dinner", "Snack"])
            cuisines = ["All Cuisines"] + sorted(list(foods_df["cuisine"].unique()))
            selected_cuisine = st.selectbox("Filter Cuisine", cuisines)
        
        filtered_foods = foods_df if selected_cuisine == "All Cuisines" else foods_df[foods_df["cuisine"] == selected_cuisine]
        
        with col_b:
            food_choice = st.selectbox("Select Food Item", ["Custom Food"] + list(filtered_foods["food_name"]))
            if food_choice == "Custom Food":
                f_name = st.text_input("Custom Food Name")
                f_cuisine = st.selectbox("Cuisine Tag", ["South Indian", "North Indian", "Continental", "Asian", "Mediterranean", "Fitness & Supplements"])
                m1, m2, m3, m4 = st.columns(4)
                f_cal = m1.number_input("Calories", min_value=0, step=10)
                f_pro = m2.number_input("Protein (g)", min_value=0.0, step=0.5)
                f_carb = m3.number_input("Carbs (g)", min_value=0.0, step=0.5)
                f_fat = m4.number_input("Fats (g)", min_value=0.0, step=0.5)
            else:
                row = filtered_foods[filtered_foods["food_name"] == food_choice].iloc[0]
                qty = st.number_input("Servings / Multiplier", min_value=0.25, value=1.0, step=0.25)
                f_name = f"{food_choice} (x{qty})"
                f_cuisine = row["cuisine"]
                f_cal = int(row["calories"] * qty)
                f_pro = round(float(row["protein_g"] * qty), 1)
                f_carb = round(float(row["carbs_g"] * qty), 1)
                f_fat = round(float(row["fats_g"] * qty), 1)
                st.info(f"**{f_cal} kcal** | Protein: **{f_pro}g** | Carbs: **{f_carb}g** | Fats: **{f_fat}g**")

        with col_c:
            log_d = st.date_input("Meal Date", value=date.today(), key="food_date")
            if st.button("✅ Log Meal", type="primary", use_container_width=True):
                if f_name:
                    conn = get_connection()
                    cur = conn.cursor()
                    cur.execute("""
                        INSERT INTO calorie_logs (log_date, meal_type, cuisine, food_name, calories, protein_g, carbs_g, fats_g)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, (log_d, meal_type, f_cuisine, f_name, f_cal, f_pro, f_carb, f_fat))
                    conn.commit()
                    cur.close()
                    conn.close()
                    st.success(f"Logged {f_name}!")
                    st.rerun()

    # --- MODE 2: SMART TEXT PARSER ---
    elif mode == "2️⃣ Quick Text Meal Parser (e.g. '2 idli, 1 scoop whey')":
        st.caption("Type items separated by commas with quantity in front (example: `2 idli, 1 sambar, 1 whey protein`)")
        meal_slot_txt = st.selectbox("Meal Slot", ["Breakfast", "Lunch", "Dinner", "Snack"], key="txt_slot")
        raw_text = st.text_area("Describe your meal:", placeholder="2 chapati, 1 chicken curry, 1 banana")
        
        if raw_text:
            items = [x.strip() for x in raw_text.split(",") if x.strip()]
            matched_rows = []
            for item in items:
                parts = item.split(" ", 1)
                try:
                    qty = float(parts[0])
                    query = parts[1].lower()
                except ValueError:
                    qty = 1.0
                    query = item.lower()
                
                matches = foods_df[foods_df["food_name"].str.lower().str.contains(query, regex=False)]
                if not matches.empty:
                    m = matches.iloc[0]
                    matched_rows.append({
                        "cuisine": m["cuisine"],
                        "food_name": f"{m['food_name']} (x{qty})",
                        "calories": int(m["calories"] * qty),
                        "protein_g": round(float(m["protein_g"] * qty), 1),
                        "carbs_g": round(float(m["carbs_g"] * qty), 1),
                        "fats_g": round(float(m["fats_g"] * qty), 1)
                    })
            if matched_rows:
                preview_df = pd.DataFrame(matched_rows)
                st.dataframe(preview_df, use_container_width=True, hide_index=True)
                if st.button("🚀 Save All Parsed Items", type="primary"):
                    conn = get_connection()
                    cur = conn.cursor()
                    for r in matched_rows:
                        cur.execute("""
                            INSERT INTO calorie_logs (log_date, meal_type, cuisine, food_name, calories, protein_g, carbs_g, fats_g)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """, (date.today(), meal_slot_txt, r["cuisine"], r["food_name"], r["calories"], r["protein_g"], r["carbs_g"], r["fats_g"]))
                    conn.commit()
                    cur.close()
                    conn.close()
                    st.success("All items saved!")
                    st.rerun()
            else:
                st.warning("No matching foods found in foods.csv yet. Try simpler keywords like 'idli', 'rice', 'chicken', 'eggs'.")

    # --- MODE 3: UPLOAD ANY FORMAT (CSV, XLSX, JSON) ---
    elif mode == "3️⃣ Upload Any File (CSV / Excel / JSON)":
        st.write("Upload a `.csv`, `.xlsx` (Excel), or `.json` file containing columns: `food_name`, `calories`, `protein_g` (optional: `cuisine`, `carbs_g`, `fats_g`, `meal_type`).")
        uploaded_file = st.file_uploader("Choose your food file", type=["csv", "xlsx", "json"])
        if uploaded_file is not None:
            try:
                if uploaded_file.name.endswith(".csv"):
                    up_df = pd.read_csv(uploaded_file)
                elif uploaded_file.name.endswith(".xlsx"):
                    up_df = pd.read_excel(uploaded_file)
                elif uploaded_file.name.endswith(".json"):
                    up_df = pd.read_json(uploaded_file)
                
                st.write("**File Preview:**")
                st.dataframe(up_df, use_container_width=True)
                
                if st.button("📥 Import All Rows to My Log", type="primary"):
                    conn = get_connection()
                    cur = conn.cursor()
                    for _, r in up_df.iterrows():
                        cur.execute("""
                            INSERT INTO calorie_logs (log_date, meal_type, cuisine, food_name, calories, protein_g, carbs_g, fats_g)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """, (
                            date.today(),
                            str(r.get("meal_type", "Uploaded")),
                            str(r.get("cuisine", "Multi-Cuisine")),
                            str(r["food_name"]),
                            int(r["calories"]),
                            float(r.get("protein_g", 0)),
                            float(r.get("carbs_g", 0)),
                            float(r.get("fats_g", 0))
                        ))
                    conn.commit()
                    cur.close()
                    conn.close()
                    st.success(f"Imported {len(up_df)} items into your database!")
                    st.rerun()
            except Exception as e:
                st.error(f"Could not read file: {e}")

# ==========================================
# TAB 3: HEVY-STYLE WORKOUT LOGGER
# ==========================================
with tab_gym:
    st.subheader("💪 Hevy-Style Workout & Set Tracker")
    ex_df = pd.read_csv("exercises.csv")

    f1, f2, f3 = st.columns(3)
    with f1:
        muscle = st.selectbox("1. Target Muscle", sorted(list(ex_df["target_muscle"].unique())))
    with f2:
        avail_equip = ["All Equipment"] + sorted(list(ex_df[ex_df["target_muscle"] == muscle]["equipment"].unique()))
        equip_filter = st.selectbox("2. Equipment Type", avail_equip)
    
    filtered_ex = ex_df[ex_df["target_muscle"] == muscle]
    if equip_filter != "All Equipment":
        filtered_ex = filtered_ex[filtered_ex["equipment"] == equip_filter]

    with f3:
        ex_choice = st.selectbox("3. Exercise", list(filtered_ex["exercise_name"]) + ["+ Custom Exercise"])
        if ex_choice == "+ Custom Exercise":
            final_ex = st.text_input("Enter Custom Exercise Name")
            final_equip = st.selectbox("Equipment Used", ["Barbell", "Dumbbell", "Cable", "Machine", "Bodyweight", "Kettlebell", "Smith Machine"])
        else:
            final_ex = ex_choice
            final_equip = filtered_ex[filtered_ex["exercise_name"] == ex_choice]["equipment"].iloc[0]

    # Show Previous Session Performance (Just like Hevy!)
    if final_ex:
        conn = get_connection()
        prev_df = pd.read_sql("""
            SELECT log_date, set_number, set_type, weight_kg, reps, rpe 
            FROM workout_logs 
            WHERE exercise_name = %s 
            ORDER BY log_date DESC, set_number ASC LIMIT 6
        """, conn, params=(final_ex,))
        conn.close()
        
        if not prev_df.empty:
            best_wt = prev_df["weight_kg"].max()
            st.info(f"🏆 **Previous Best for {final_ex}:** {best_wt} kg | Last session sets shown below:")
            st.dataframe(prev_df, use_container_width=True, hide_index=True)

    st.markdown("### Log Current Set")
    s1, s2, s3, s4, s5 = st.columns(5)
    set_num = s1.number_input("Set #", min_value=1, max_value=20, value=1)
    set_type = s2.selectbox("Set Type", ["Working", "Warmup", "Drop Set", "Failure"])
    weight_kg = s3.number_input("Weight (kg)", min_value=0.0, max_value=500.0, value=20.0, step=2.5)
    reps = s4.number_input("Reps", min_value=1, max_value=100, value=10)
    rpe = s5.number_input("RPE (1-10)", min_value=1.0, max_value=10.0, value=8.0, step=0.5)

    est_1rm = round(weight_kg * (1 + reps / 30), 1)
    st.caption(f"Set Volume: **{round(weight_kg * reps, 1)} kg** | Estimated 1-Rep Max (1RM): **{est_1rm} kg**")

    if st.button("💾 Save Set", type="primary"):
        if final_ex:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO workout_logs (log_date, target_muscle, equipment, exercise_name, sets, set_number, set_type, reps, weight_kg, rpe)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (date.today(), muscle, final_equip, final_ex, 1, set_num, set_type, reps, weight_kg, rpe))
            conn.commit()
            cur.close()
            conn.close()
            st.success(f"✅ Saved Set {set_num}: {final_ex} ({final_equip}) — {weight_kg} kg x {reps} reps!")
            st.rerun()

# ==========================================
# TAB 4: BODY WEIGHT TRACKER
# ==========================================
with tab_weight:
    st.subheader("⚖️ Daily Body Weight Log")
    w_col1, w_col2 = st.columns([1, 2])
    with w_col1:
        w_date = st.date_input("Date", value=date.today(), key="wt_date")
        new_wt = st.number_input("Morning Weight (kg)", min_value=30.0, max_value=250.0, value=70.0, step=0.1)
        if st.button("Save Body Weight", type="primary", use_container_width=True):
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("INSERT INTO weight_logs (log_date, weight_kg) VALUES (%s, %s)", (w_date, new_wt))
            conn.commit()
            cur.close()
            conn.close()
            st.success(f"Logged {new_wt} kg!")
            st.rerun()

    with w_col2:
        conn = get_connection()
        wt_hist = pd.read_sql("SELECT log_date, weight_kg FROM weight_logs ORDER BY log_date ASC", conn)
        conn.close()
        if not wt_hist.empty:
            fig_wt = px.line(wt_hist, x="log_date", y="weight_kg", markers=True, title="Body Weight Trend (kg)")
            st.plotly_chart(fig_wt, use_container_width=True)
        else:
            st.info("Log your first weight entry to see your trend line.")

# ==========================================
# TAB 5: ANALYTICS & PERSONAL RECORDS
# ==========================================
with tab_analytics:
    st.subheader("📈 Strength PRs & Cuisine Breakdown")
    conn = get_connection()
    all_wk = pd.read_sql("SELECT * FROM workout_logs", conn)
    all_cal = pd.read_sql("SELECT * FROM calorie_logs", conn)
    conn.close()

    a1, a2 = st.columns(2)
    with a1:
        st.write("**🏆 All-Time Heaviest Lift (PR) per Exercise**")
        if not all_wk.empty:
            prs = all_wk.groupby(["target_muscle", "equipment", "exercise_name"])["weight_kg"].max().reset_index()
            prs.columns = ["Muscle", "Equipment", "Exercise", "Max Weight (kg)"]
            st.dataframe(prs.sort_values(by="Max Weight (kg)", ascending=False), use_container_width=True, hide_index=True)
        else:
            st.info("Log workouts to unlock your PR leaderboard.")

    with a2:
        st.write("**🍽️ Calories by Cuisine**")
        if not all_cal.empty:
            fig_cui = px.pie(all_cal, names="cuisine", values="calories", title="Calorie Distribution by Cuisine")
            st.plotly_chart(fig_cui, use_container_width=True)
        else:
            st.info("Log meals to see your cuisine breakdown.")
