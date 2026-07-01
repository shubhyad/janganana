"""
India Census Dashboard & Population Forecast Application.

This Streamlit application provides an interactive dashboard for visualizing historical
India Census data (from 2001 and 2011) and projecting population growth up to 2026.
It displays dynamic KPI metrics, population growth timelines, and key demographic indicators
such as gender distribution, age groups, literacy, employment, and caste composition.

Data Source: PostgreSQL database or local 'final_population_dataset.csv' fallback.
Author: Antigravity
"""

import os
import pandas as pd
import plotly.express as px
import streamlit as st

# -------------------------------------------------------------
# 1. Page Configuration & Custom Theme
# -------------------------------------------------------------
# Set up Streamlit page options: title, sidebar state, and responsive wide layout
st.set_page_config(
    page_title="India Census Dashboard & Forecast",
    page_icon="🇮🇳",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium CSS styling (Dark Glassmorphic UI)
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
    
    html, body, [data-testid="stAppViewContainer"] {
        font-family: 'Outfit', sans-serif;
        background-color: #0A0A10;
        color: #E2E2E9;
    }
    
    [data-testid="stHeader"] {
        background-color: rgba(10, 10, 16, 0.8);
    }
    
    [data-testid="stSidebar"] {
        background-color: #0F0F1A;
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    /* Title Stylings */
    .title-text {
        font-weight: 700;
        font-size: 2.8rem;
        background: linear-gradient(135deg, #FF9933 0%, #FFFFFF 50%, #138808 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    
    .subtitle-text {
        color: #8C8C9A;
        font-size: 1.1rem;
        margin-bottom: 2rem;
    }
    
    /* Card design */
    .metric-card {
        background: rgba(20, 20, 35, 0.6);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.05);
        border-radius: 16px;
        padding: 24px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.2);
        margin-bottom: 20px;
        transition: all 0.3s ease;
    }
    
    .metric-card:hover {
        transform: translateY(-3px);
        border: 1px solid rgba(0, 242, 254, 0.3);
        box-shadow: 0 12px 40px 0 rgba(0, 242, 254, 0.1);
    }
    
    .metric-title {
        font-size: 0.85rem;
        color: #8C8C9A;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        margin-bottom: 8px;
    }
    
    .metric-value {
        font-size: 2.2rem;
        font-weight: 700;
        background: linear-gradient(135deg, #00F2FE 0%, #4FACFE 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    
    .metric-delta {
        font-size: 0.9rem;
        font-weight: 600;
        color: #00FF87;
        margin-top: 6px;
    }
    
    /* Custom tabs styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
        background-color: transparent;
        border-bottom: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    .stTabs [data-baseweb="tab"] {
        background-color: transparent;
        color: #8C8C9A;
        border: none;
        padding: 10px 20px;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .stTabs [data-baseweb="tab"]:hover {
        color: #00F2FE;
    }
    
    .stTabs [aria-selected="true"] {
        color: #00F2FE !important;
        border-bottom: 2px solid #00F2FE !important;
    }
</style>
""", unsafe_allow_html=True)


# -------------------------------------------------------------
# 2. Caching and Loading Census Data (With Fail-safe Fallback)
# -------------------------------------------------------------
@st.cache_data
def load_and_prepare_data():
    """Loads India Census Data from a PostgreSQL database, falling back to a local CSV file 
    if the connection fails or DB packages are missing. Standardizes and cleans columns.
    
    Returns:
        pd.DataFrame: Preprocessed census dataset with population forecasts.
    """
    # Connection configuration for the local PostgreSQL database
    db_url = "postgresql+psycopg2://postgres:9415151278@localhost:5432/population_forecast"
    csv_filename = "final_population_dataset.csv"
    
    # 2.1 Load raw data from Postgres or CSV
    try:
        # Attempt to read from PostgreSQL database
        from sqlalchemy import create_engine
        engine = create_engine(db_url)
        merged = pd.read_sql("SELECT * FROM population_data", engine)
    except Exception as db_error:
        # Fall back to reading from local CSV dataset if DB connection fails
        if os.path.exists(csv_filename):
            merged = pd.read_csv(csv_filename)
        else:
            raise FileNotFoundError(
                f"Failed to connect to database ({db_error}) and local file '{csv_filename}' was not found."
            )
            
    # 2.2 Standardize geographical names (uppercase and whitespace-stripped for robust matching)
    merged["State"] = merged["State"].astype(str).str.strip().str.upper()
    merged["District"] = merged["District"].astype(str).str.strip().str.upper()
    
    # 2.3 Clean and convert only the numeric columns needed for visualization/summaries
    # This handles comma separators in large numeric formatting and invalid strings
    required_numeric_cols = [
        "Persons", "Males", "Females", 
        "Scheduled.Caste.population", "Scheduled.Tribe.population", 
        "Persons..literate", "X0...4.years", "X5...14.years", "X15...59.years", 
        "Population", "Male", "Female", 
        "Cultivator_Workers", "Agricultural_Workers", "Household_Workers", 
        "Age_Group_0_29", "Age_Group_30_49", "Age_Group_50", 
        "Literacy_Rate"
    ]
    
    for col in required_numeric_cols:
        if col in merged.columns:
            # Cast column values to string to apply regex replacements securely
            merged[col] = (
                merged[col]
                .astype(str)
                .str.replace(",", "", regex=False)
                .str.strip()
            )
            # Coerce non-numeric entities to NaN and default them to 0
            merged[col] = pd.to_numeric(merged[col], errors="coerce").fillna(0)
            
    # 2.4 Filter out invalid observations (populations must be greater than zero)
    # This filters out records where population counts are zero or negative
    merged = merged[(merged["Persons"] > 0) & (merged["Population"] > 0)]
    
    # 2.5 Recalculate/Verify CAGR and Projections
    # Calculate Compound Annual Growth Rate (CAGR) from 2001 (Persons) to 2011 (Population) over 10 years
    merged["Annual_Growth_Rate"] = ((merged["Population"] / merged["Persons"]) ** (1/10)) - 1
    
    # Linearly project future years (2012 to 2026) using the calculated annual growth rate
    for year in range(2012, 2027):
        merged[f"Population_{year}"] = (
            merged["Population"] * ((1 + merged["Annual_Growth_Rate"]) ** (year - 2011))
        ).round().astype(int)
        
    return merged

# Load and cache the dataset on application startup
merged_df = load_and_prepare_data()


# -------------------------------------------------------------
# 3. Helper Functions for Chart Styling
# -------------------------------------------------------------
def apply_plotly_theme(fig, height=320):
    """Applies a consistent dark/transparent layout styling to Plotly figures.
    
    This matches the dashboard's glassmorphic visual aesthetic.
    """
    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",  # Transparent plot canvas
        paper_bgcolor="rgba(0,0,0,0)", # Transparent figure wrapper
        font_color="#E2E2E9",          # Off-white font color to match standard body text
        height=height,
        margin=dict(l=20, r=20, t=20, b=20) # Compact margins for grid alignment
    )
    return fig


# -------------------------------------------------------------
# 4. Sidebar Selection and Filtering
# -------------------------------------------------------------
st.sidebar.markdown("<h2 style='text-align: center; color: #00F2FE;'>Dashboard Options</h2>", unsafe_allow_html=True)
st.sidebar.markdown("---")

# Choose geographic scope for filtering the data
level = st.sidebar.radio(
    "Select Scope Level",
    options=["Total (All India)", "State", "District"],
    index=0
)

# Initialize variables for the selected region
selected_state = None
selected_district = None

# Apply context-based filters depending on the chosen level of geography
if level == "State":
    # User selected State level: list all unique states sorted alphabetically
    states = sorted(merged_df["State"].unique())
    selected_state = st.sidebar.selectbox("Select State", options=states)
    filtered_df = merged_df[merged_df["State"] == selected_state]
    
elif level == "District":
    # User selected District level: first select the parent state
    states = sorted(merged_df["State"].unique())
    selected_state = st.sidebar.selectbox("Select State", options=states)
    
    # Filter districts dynamically based on the selected state
    districts = sorted(merged_df[merged_df["State"] == selected_state]["District"].unique())
    selected_district = st.sidebar.selectbox("Select District", options=districts)
    
    # Filter dataset for the specific state and district
    filtered_df = merged_df[
        (merged_df["State"] == selected_state) & 
        (merged_df["District"] == selected_district)
    ]
else:
    # Default to all records (no geographic filtering)
    filtered_df = merged_df

# Multi-select dropdown to select visible demographic charts in the Detail tab
st.sidebar.markdown("---")
st.sidebar.markdown("### Display Options")
show_indicators = st.sidebar.multiselect(
    "Choose Indicators to Display",
    options=[
        "Gender Analysis", 
        "Age Gaps Distribution", 
        "Literacy & Education", 
        "Employment & Workers", 
        "Caste Composition"
    ],
    default=["Gender Analysis", "Age Gaps Distribution", "Literacy & Education"]
)


# -------------------------------------------------------------
# 5. Main Dashboard Header & KPIs
# -------------------------------------------------------------
# Determine dynamic dashboard titles
if level == "Total (All India)":
    title_label = "India (All India Summary)"
elif level == "State":
    title_label = f"{selected_state} State"
else:
    title_label = f"{selected_district} District, {selected_state}"

st.markdown(f"<h1 class='title-text'>{title_label}</h1>", unsafe_allow_html=True)
st.markdown("<p class='subtitle-text'>Census Demographic Analysis, Growth Model, and Projections (2001 - 2026)</p>", unsafe_allow_html=True)

# Compute high level aggregated KPI metrics for the filtered subset of data
# p_2001 maps to 'Persons' column, p_2011 maps to 'Population' column
p_2001 = int(filtered_df["Persons"].sum())
p_2011 = int(filtered_df["Population"].sum())

# Compute regional CAGR (Compound Annual Growth Rate) between 2001 and 2011 (10 years)
cagr = ((p_2011 / p_2001) ** (1/10)) - 1 if p_2001 > 0 else 0
# Compute the projected population for year 2026 based on the growth model
p_2026 = int(filtered_df["Population_2026"].sum())

# Display KPI Cards side by side using custom styled container DIVs
col1, col2, col3, col4 = st.columns(4)

with col1:
    # Display the historical 2001 population
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">2001 Population</div>
        <div class="metric-value">{p_2001:,}</div>
        <div class="metric-delta" style="color: #8C8C9A;">Census Observation</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    # Display the historical 2011 population along with decadal growth percentage
    growth_10y = ((p_2011 - p_2001) / p_2001 * 100) if p_2001 > 0 else 0
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">2011 Population</div>
        <div class="metric-value">{p_2011:,}</div>
        <div class="metric-delta">+{growth_10y:.2f}% (10-Yr Growth)</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    # Display the calculated Compound Annual Growth Rate (CAGR)
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Annual Growth Rate</div>
        <div class="metric-value">{cagr * 100:.2f}%</div>
        <div class="metric-delta" style="color: #00F2FE;">Compound Annual CAGR</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    # Display the projected 2026 population from the geometric growth forecast model
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Projected 2026 Pop</div>
        <div class="metric-value">{p_2026:,}</div>
        <div class="metric-delta" style="color: #FF9933;">Growth Model Forecast</div>
    </div>
    """, unsafe_allow_html=True)


# -------------------------------------------------------------
# 6. Tab Content & Visualizations
# -------------------------------------------------------------
tab_trend, tab_details, tab_data = st.tabs([
    "📉 Population Trend & Forecasts", 
    "📊 Demographic Indicators", 
    "💾 Data & Export"
])

# 6.1 Tab: Population Trend & Forecasts
with tab_trend:
    st.subheader("Population History and Growth Projections (2001 - 2026)")
    
    # Construct years and population aggregates from the data
    years_list = [2001, 2011] + list(range(2012, 2027))
    population_list = [p_2001, p_2011] + [int(filtered_df[f"Population_{yr}"].sum()) for yr in range(2012, 2027)]
    
    df_timeline = pd.DataFrame({
        "Year": years_list,
        "Population": population_list,
        "Type": ["Historical" if y <= 2011 else "Forecasted" for y in years_list]
    })
    
    # Line chart representing history vs forecast
    fig_timeline = px.line(
        df_timeline, 
        x="Year", 
        y="Population", 
        color_discrete_sequence=["#00F2FE"],
        markers=True
    )
    
    # Visual threshold line separating history and projections
    fig_timeline.add_vline(
        x=2011, 
        line_dash="dash", 
        line_color="#FF9933", 
        annotation_text="Forecast Start (2012)",
        annotation_position="bottom right"
    )
    
    fig_timeline.update_layout(
        xaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.05)", dtick=2),
        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.05)"),
        hovermode="x unified"
    )
    apply_plotly_theme(fig_timeline, height=450)
    
    st.plotly_chart(fig_timeline, use_container_width=True)


# 6.2 Tab: Demographic Indicators
with tab_details:
    if not show_indicators:
        st.info("Select variables to analyze from the sidebar Display Options.")
        
    # --- Indicator 1: Gender Analysis ---
    # Computes male/female distributions for 2001 and 2011 to evaluate gender split changes
    if "Gender Analysis" in show_indicators:
        st.markdown("<h3 style='color: #00F2FE;'>Gender Demographics & Sex Ratios</h3>", unsafe_allow_html=True)
        
        # 2001 genders columns: "Males", "Females"
        m_2001 = int(filtered_df["Males"].sum())
        f_2001 = int(filtered_df["Females"].sum())
        
        # 2011 genders columns: "Male", "Female"
        m_2011 = int(filtered_df["Male"].sum())
        f_2011 = int(filtered_df["Female"].sum())
        
        col_gen1, col_gen2 = st.columns(2)
        
        with col_gen1:
            st.markdown("##### Census 2001 Gender Split")
            # Donut chart for 2001 gender proportions
            fig_pie_2001 = px.pie(
                names=["Males", "Females"],
                values=[m_2001, f_2001],
                color_discrete_sequence=["#4FACFE", "#FF007F"],
                hole=0.4
            )
            apply_plotly_theme(fig_pie_2001, height=300)
            st.plotly_chart(fig_pie_2001, use_container_width=True)
            
            # Sex Ratio formula: (Females / Males) * 1000 (females per 1000 males)
            sex_ratio_2001 = (f_2001 / m_2001 * 1000) if m_2001 > 0 else 0
            st.write(f"**Sex Ratio (2001):** {sex_ratio_2001:.0f} females per 1000 males")
            
        with col_gen2:
            st.markdown("##### Census 2011 Gender Split")
            # Donut chart for 2011 gender proportions
            fig_pie_2011 = px.pie(
                names=["Males", "Females"],
                values=[m_2011, f_2011],
                color_discrete_sequence=["#4FACFE", "#FF007F"],
                hole=0.4
            )
            apply_plotly_theme(fig_pie_2011, height=300)
            st.plotly_chart(fig_pie_2011, use_container_width=True)
            
            # Sex Ratio formula for 2011
            sex_ratio_2011 = (f_2011 / m_2011 * 1000) if m_2011 > 0 else 0
            st.write(f"**Sex Ratio (2011):** {sex_ratio_2011:.0f} females per 1000 males")
        st.markdown("---")
        
    # --- Indicator 2: Age Gaps ---
    # Visualizes the shift in age demographic bins across the two census periods
    if "Age Gaps Distribution" in show_indicators:
        st.markdown("<h3 style='color: #00F2FE;'>Age Gaps & Groupings</h3>", unsafe_allow_html=True)
        st.markdown("_Note: Census 2001 and 2011 used different age-group gaps in their datasets._")
        
        col_age1, col_age2 = st.columns(2)
        
        with col_age1:
            st.markdown("##### 2001 Age Groups (Total Pop)")
            # 2001 age grouping columns: 0-4, 5-14, 15-59. The rest (60+) is inferred.
            age_0_4 = filtered_df["X0...4.years"].sum()
            age_5_14 = filtered_df["X5...14.years"].sum()
            age_15_59 = filtered_df["X15...59.years"].sum()
            age_60_plus = max(0, p_2001 - (age_0_4 + age_5_14 + age_15_59))
            
            df_age_2001 = pd.DataFrame({
                "Age Gap": ["0-4 Years", "5-14 Years", "15-59 Years", "60+ Years"],
                "Population": [age_0_4, age_5_14, age_15_59, age_60_plus]
            })
            # Bar chart for 2001 age groups
            fig_age_2001 = px.bar(
                df_age_2001,
                x="Age Gap",
                y="Population",
                color_discrete_sequence=["#00F2FE"]
            )
            apply_plotly_theme(fig_age_2001, height=320)
            st.plotly_chart(fig_age_2001, use_container_width=True)
            
        with col_age2:
            st.markdown("##### 2011 Age Groups (Total Pop)")
            # 2011 age grouping columns: 0-29, 30-49, 50+
            age_0_29 = filtered_df["Age_Group_0_29"].sum()
            age_30_49 = filtered_df["Age_Group_30_49"].sum()
            age_50_plus = filtered_df["Age_Group_50"].sum()
            
            df_age_2011 = pd.DataFrame({
                "Age Gap": ["0-29 Years", "30-49 Years", "50+ Years"],
                "Population": [age_0_29, age_30_49, age_50_plus]
            })
            # Bar chart for 2011 age groups
            fig_age_2011 = px.bar(
                df_age_2011,
                x="Age Gap",
                y="Population",
                color_discrete_sequence=["#FF9933"]
            )
            apply_plotly_theme(fig_age_2011, height=320)
            st.plotly_chart(fig_age_2011, use_container_width=True)
        st.markdown("---")
        
    # --- Indicator 3: Literacy & Education ---
    # Compares historical literacy rates and estimated literate population sizes
    if "Literacy & Education" in show_indicators:
        st.markdown("<h3 style='color: #00F2FE;'>Literacy Rates & Profile</h3>", unsafe_allow_html=True)
        
        # Calculate overall literacy rate in 2001
        lit_2001 = filtered_df["Persons..literate"].sum()
        lit_rate_2001 = (lit_2001 / p_2001 * 100) if p_2001 > 0 else 0
        
        # Calculate weighted average literacy rate in 2011 across selected regions
        total_pop_2011 = filtered_df["Population"].sum()
        if total_pop_2011 > 0:
            lit_rate_2011 = (filtered_df["Population"] * filtered_df["Literacy_Rate"]).sum() / total_pop_2011 * 100
        else:
            lit_rate_2011 = 0
            
        col_lit1, col_lit2 = st.columns(2)
        
        with col_lit1:
            st.markdown("##### 2001 Literacy Profile")
            st.write(f"📊 **Overall Literacy Rate:** {lit_rate_2001:.2f}%")
            st.write(f"👥 **Literate Population:** {int(lit_2001):,}")
            
        with col_lit2:
            st.markdown("##### 2011 Literacy Profile")
            st.write(f"📊 **Overall Literacy Rate (Est):** {lit_rate_2011:.2f}%")
            # Calculate estimated literate count based on the calculated rate and population
            lit_2011 = (filtered_df["Population"] * filtered_df["Literacy_Rate"]).sum()
            st.write(f"👥 **Literate Population (Est):** {int(lit_2011):,}")
        st.markdown("---")
        
    # --- Indicator 4: Employment & Workers ---
    # Tracks occupational sectors for the working population in 2011
    if "Employment & Workers" in show_indicators:
        st.markdown("<h3 style='color: #00F2FE;'>Workers & Employment Dynamic</h3>", unsafe_allow_html=True)
        
        # Aggregate worker counts by segment: Cultivator, Agricultural, and Household
        cult_w = filtered_df["Cultivator_Workers"].sum()
        agri_w = filtered_df["Agricultural_Workers"].sum()
        hh_w = filtered_df["Household_Workers"].sum()
        
        df_occupations = pd.DataFrame({
            "Occupational Segment": ["Cultivators", "Agri Workers", "Household Ind"],
            "Count": [cult_w, agri_w, hh_w]
        })
        
        # Plot occupational distribution
        fig_occupations = px.bar(
            df_occupations,
            x="Occupational Segment",
            y="Count",
            color_discrete_sequence=["#FF9933"]
        )
        apply_plotly_theme(fig_occupations, height=320)
        st.markdown("##### 2011 Occupational Segments (Workers)")
        st.plotly_chart(fig_occupations, use_container_width=True)
        st.markdown("---")
        
    # --- Indicator 5: Caste Composition ---
    # Displays the proportion of Scheduled Caste (SC), Scheduled Tribe (ST) and general population
    if "Caste Composition" in show_indicators:
        st.markdown("<h3 style='color: #00F2FE;'>Social Group / Caste Demographics</h3>", unsafe_allow_html=True)
        col_c1, col_c2 = st.columns(2)
        
        with col_c1:
            st.markdown("##### 2001 Caste Breakdown")
            sc_pop_01 = filtered_df["Scheduled.Caste.population"].sum()
            st_pop_01 = filtered_df["Scheduled.Tribe.population"].sum()
            # General / Others population is the remainder of 2001 total population
            gen_pop_01 = max(0, p_2001 - (sc_pop_01 + st_pop_01))
            
            # Donut chart for 2001 caste split
            fig_c_01 = px.pie(
                names=["Scheduled Caste (SC)", "Scheduled Tribe (ST)", "General / Others"],
                values=[sc_pop_01, st_pop_01, gen_pop_01],
                color_discrete_sequence=["#FFC300", "#FF5733", "#C70039"],
                hole=0.4
            )
            apply_plotly_theme(fig_c_01, height=280)
            st.plotly_chart(fig_c_01, use_container_width=True)
            
        with col_c2:
            st.write("📈 **2001 SC/ST Ratios:**")
            st.write(f"🔸 Scheduled Caste: **{(sc_pop_01 / p_2001 * 100):.2f}%** of total population")
            st.write(f"🔸 Scheduled Tribe: **{(st_pop_01 / p_2001 * 100):.2f}%** of total population")
        st.markdown("---")


# 6.3 Tab: Data & Export
with tab_data:
    st.subheader("Interactive Forecast Data & Export Options")
    
    # Specify base and dynamic columns to showcase
    display_cols = ["State", "District", "Persons", "Population", "Annual_Growth_Rate"]
    for yr in range(2012, 2027):
        display_cols.append(f"Population_{yr}")
        
    df_data = filtered_df[display_cols].copy()
    
    # Rename columns for presentation readability
    rename_dict = {
        "Persons": "Population_2001",
        "Population": "Population_2011",
        "Annual_Growth_Rate": "CAGR_Rate"
    }
    df_data = df_data.rename(columns=rename_dict)
    
    # Format CAGR rate to percentage
    df_data["CAGR_Rate"] = df_data["CAGR_Rate"].apply(lambda val: f"{val*100:.2f}%")
    
    st.dataframe(df_data, use_container_width=True)
    
    # Enable CSV data download
    csv_data = df_data.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 Download Projections as CSV",
        data=csv_data,
        file_name=f"India_Census_Forecast_{title_label.replace(' ', '_').lower()}.csv",
        mime='text/csv'
    )
