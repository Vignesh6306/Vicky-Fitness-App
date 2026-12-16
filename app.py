import streamlit as st
import psycopg2
import pandas as pd
from datetime import date

st.set_page_config(page_title="My Fitness Tracker", page_icon="💪", layout="centered")

def get_connection():
    return psycopg2.connect(st.secrets["DB_URL"])

st.title("💪 My Daily Fitness & Diet")

tab1, tab2, tab3, tab4 = st.tabs(["📊 Dashboard", "🍛 Food", "🏋️ Gym", "⚖️ Weight"])

# --- TAB 1: DASHBOARD ---
with tab1:
    st.subheader(f"Today's Summary ({date.today()})")
    conn = get_connection()
    
    cal_df = pd.read_sql(f"SELECT * FROM calorie_logs WHERE log_date = '{date.today()}'", conn)
    total_cal = cal_df["calories"].sum() if not cal_df.empty else 0
    total_pro = cal_df["protein_g"].sum() if not cal_df.empty else 0
    
    wt_df = pd.read_sql("SELECT weight_kg FROM weight_logs ORDER BY log_date DESC, id DESC LIMIT 1", conn)
    latest_wt = f"{wt_df['weight_kg'].iloc[0]} kg" if not wt_df.empty else "Not logged"

    col1, col2, col3 = st.columns(3)
    col1.metric("Calories Today", f"{total_cal} kcal")
    col2.metric("Protein Today", f"{total_pro} g")
    col3.metric("Current Weight", latest_wt)

    st.divider()
    st.write("**Today's Meals:**")
    if not cal_df.empty:
        st.dataframe(cal_df[["food_name", "calories", "protein_g"]], use_container_width=True, hide_index=True)
    else:
        st.info("No meals logged yet today.")
    conn.close()

# --- TAB 2: FOOD & CALORIES ---
with tab2:
    st.subheader("Log Your Meal")
    foods_df = pd.read_csv("foods.csv")
    food_choice = st.selectbox("Pick from your food list (or choose Custom):", ["Custom Entry"] + list(foods_df["food_name"]))

    if food_choice == "Custom Entry":
        f_name = st.text_input("Food Name")
        f_cal = st.number_input("Calories (kcal)", min_value=0, step=10)
        f_pro = st.number_input("Protein (g)", min_value=0, step=1)
    else:
        row = foods_df[foods_df["food_name"] == food_choice].iloc[0]
        qty = st.number_input("Servings / Multiplier", min_value=0.5, value=1.0, step=0.5)
        f_name = f"{food_choice} (x{qty})"
        f_cal = int(row["calories"] * qty)
        f_pro = int(row["protein_g"] * qty)
        st.caption(f"Calculated: **{f_cal} kcal** | **{f_pro}g protein**")

    if st.button("Save Meal", type="primary"):
        if f_name:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("INSERT INTO calorie_logs (log_date, food_name, calories, protein_g) VALUES (%s, %s, %s, %s)",
                        (date.today(), f_name, f_cal, f_pro))
            conn.commit()
            cur.close()
            conn.close()
            st.success(f"Saved: {f_name} ({f_cal} kcal)")
            st.rerun()

# --- TAB 3: GYM WORKOUT ---
with tab3:
    st.subheader("Log Gym Set")
    muscle = st.selectbox("Today's Target Muscle", ["Chest", "Back", "Shoulders", "Biceps", "Triceps", "Legs", "Abs / Core"])
    exercise = st.text_input("Exercise Name (e.g., Bench Press, Lat Pulldown)")
    
    c1, c2, c3 = st.columns(3)
    sets = c1.number_input("Sets", min_value=1, value=3)
    reps = c2.number_input("Reps", min_value=1, value=10)
    w_lifted = c3.number_input("Weight (kg)", min_value=0.0, value=10.0, step=2.5)

    if st.button("Save Workout", type="primary"):
        if exercise:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("INSERT INTO workout_logs (log_date, target_muscle, exercise_name, sets, reps, weight_kg) VALUES (%s, %s, %s, %s, %s, %s)",
                        (date.today(), muscle, exercise, sets, reps, w_lifted))
            conn.commit()
            cur.close()
            conn.close()
            st.success(f"Saved {exercise} for {muscle}!")

    st.divider()
    st.write(f"**Past {muscle} Workouts:**")
    conn = get_connection()
    wk_df = pd.read_sql(f"SELECT log_date, exercise_name, sets, reps, weight_kg FROM workout_logs WHERE target_muscle = '{muscle}' ORDER BY log_date DESC LIMIT 10", conn)
    conn.close()
    if not wk_df.empty:
        st.dataframe(wk_df, use_container_width=True, hide_index=True)
    else:
        st.info(f"No past logs for {muscle} yet.")

# --- TAB 4: BODY WEIGHT ---
with tab4:
    st.subheader("Log Morning Weight")
    new_weight = st.number_input("Weight (kg)", min_value=30.0, max_value=200.0, value=70.0, step=0.1)
    if st.button("Save Weight", type="primary"):
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO weight_logs (log_date, weight_kg) VALUES (%s, %s)", (date.today(), new_weight))
        conn.commit()
        cur.close()
        conn.close()
        st.success(f"Logged {new_weight} kg!")

    st.divider()
    st.write("**Weight Progress Chart:**")
    conn = get_connection()
    chart_df = pd.read_sql("SELECT log_date, weight_kg FROM weight_logs ORDER BY log_date ASC", conn)
    conn.close()
    if not chart_df.empty:
        st.line_chart(chart_df.set_index("log_date")["weight_kg"])
