# src/streamlit_app.py
import streamlit as st
import pandas as pd
import numpy as np
import os
import matplotlib.pyplot as plt
import seaborn as sns

# Set matplotlib to use a non-GUI backend for streamlit
plt.style.use('default')
sns.set_palette("husl")

# folium and streamlit_folium are optional runtime dependencies for map
# rendering. Import them lazily and handle the case where they're missing
# so the app can still run other functionality and show helpful messages.
try:
    import folium
    from folium.plugins import TimestampedGeoJson
    FOLIUM_AVAILABLE = True
except Exception:
    folium = None
    TimestampedGeoJson = None
    FOLIUM_AVAILABLE = False

try:
    from streamlit_folium import st_folium
    STREAMLIT_FOLIUM_AVAILABLE = True
except Exception:
    st_folium = None
    STREAMLIT_FOLIUM_AVAILABLE = False

from src.utils import clean_incidents, geocode_missing_coordinates, assign_city_by_coords
from src.hotspots import compute_kde

st.set_page_config(layout='wide')
st.title('Crimes on Women — Crime Hotspot Analysis')

# Add information about visualizations
with st.expander("ℹ️ About this Application"):
    st.markdown("""
    This application **automatically analyzes any dataset** you upload and creates appropriate visualizations:
    
    **📊 For Individual Incident Data:**
    - 🗺️ **Interactive Crime Maps** (if coordinates available)
    - 📈 **Time-based Trends** (daily, monthly, yearly patterns)
    - 🥧 **Crime Type Distribution** (bar charts, pie charts)
    - 📅 **Day-of-Week Analysis** 
    - 📍 **Location Hotspots**
    - 📋 **Detailed Data Tables**
    
    **📈 For Aggregated Statistical Data:**
    - 📊 **Multi-type Bar Charts** (distribution, rankings, comparisons)
    - 📈 **Time Series Analysis** (trends over years)
    - 📊 **Area Charts** (composition analysis)
    - 🔥 **Statistical Heatmaps** (intensity across categories)
    - 🥧 **Distribution Pie Charts**
    - � **Enhanced Data Tables** with color coding
    
    **🔍 For Unknown/Any Dataset:**
    - 🤖 **Automatic Detection** and analysis
    - 🎛️ **Custom Chart Builder** (user-defined X/Y axes)
    - 📊 **Multiple Chart Types** (bar, line, scatter, histogram)
    - 📈 **Statistical Summaries** for numeric data
    - 📋 **Interactive Data Exploration**
    
    **✨ Smart Features:**
    - Auto-detects dataset type and column purposes
    - Handles missing coordinates with geocoding options
    - Flexible date/time parsing
    - Works with any CSV structure
    """)

st.sidebar.header('Data input')
uploaded = st.sidebar.file_uploader('Upload CSV (Urban Ride Safety & Crime dataset)', type=['csv'])
use_local = st.sidebar.checkbox('Use local data (data/raw/*.csv)', value=True)

def find_local_csv():
    raw_dir = os.path.join('data', 'raw')
    if not os.path.isdir(raw_dir):
        return None
    # prefer known dataset names if present
    preferred = ['CrimesOnWomenData.csv', 'ride_safety_dataset.csv', 'urban_ride_safety_mumbai_delhi.csv', 'urban_ride_safety.csv']
    files = [f for f in os.listdir(raw_dir) if f.lower().endswith('.csv')]
    for p in preferred:
        if p in files:
            return os.path.join(raw_dir, p)
    if files:
        # fallback: return the first csv
        return os.path.join(raw_dir, files[0])
    return None

if uploaded is None and use_local:
    path = find_local_csv()
    if path is None or not os.path.exists(path):
        raw_dir = os.path.join('data', 'raw')
        st.error(f'No local dataset found in {raw_dir} — please upload or place a CSV file there.')
        sample_list = []
        if os.path.isdir(raw_dir):
            sample_list = [f for f in os.listdir(raw_dir) if f.lower().endswith('.csv')]
        if sample_list:
            st.info('Found these CSV(s) in data/raw: ' + ', '.join(sample_list))
        st.stop()
    else:
        df = pd.read_csv(path)
else:
    if uploaded is None:
        st.warning('Upload the CSV or enable the local file option.'); st.stop()
    df = pd.read_csv(uploaded)

st.sidebar.write('Rows loaded:', len(df))

# Detect dataset type
def detect_dataset_type(df):
    """Detect if this is aggregated data or individual incident data"""
    cols = df.columns.tolist()
    cols_lower = [col.lower() for col in cols]
    
    # Check for aggregated data patterns (state-wise crime statistics)
    if any('state' in col.lower() for col in cols) and any('year' in col.lower() for col in cols) and \
       any(col in cols for col in ['Rape', 'K&A', 'DD', 'AoW', 'DV']):
        return 'aggregated'
    
    # Check for individual incident data patterns
    incident_indicators = [
        # Location indicators
        any(keyword in ' '.join(cols_lower) for keyword in ['latitude', 'longitude', 'lat', 'lng', 'lon']),
        # Crime/incident indicators  
        any(keyword in ' '.join(cols_lower) for keyword in ['crime', 'incident', 'offense', 'violation']),
        # ID/report indicators
        any(keyword in ' '.join(cols_lower) for keyword in ['report', 'case', 'incident_id', 'id', 'number']),
        # Date/time indicators
        any(keyword in ' '.join(cols_lower) for keyword in ['date', 'time', 'occurred', 'reported']),
        # Location text indicators
        any(keyword in ' '.join(cols_lower) for keyword in ['location', 'address', 'street', 'area', 'district'])
    ]
    
    if sum(incident_indicators) >= 2:  # At least 2 indicators suggest individual incidents
        return 'incidents'
    
    return 'unknown'

def detect_key_columns(df):
    """Detect key columns in any dataset"""
    cols = df.columns.tolist()
    cols_lower = [col.lower() for col in cols]
    
    detected = {
        'latitude': None,
        'longitude': None, 
        'crime_type': None,
        'date_cols': [],
        'time_cols': [],
        'location_text': None,
        'id_col': None
    }
    
    # Detect coordinate columns
    for col in cols:
        col_lower = col.lower()
        if any(keyword in col_lower for keyword in ['latitude', 'lat']) and 'lat' in col_lower:
            detected['latitude'] = col
        elif any(keyword in col_lower for keyword in ['longitude', 'lng', 'lon']) and ('lng' in col_lower or 'lon' in col_lower):
            detected['longitude'] = col
    
    # Detect crime/offense type columns
    for col in cols:
        col_lower = col.lower()
        if any(keyword in col_lower for keyword in ['crime', 'offense', 'violation', 'type', 'category']):
            detected['crime_type'] = col
            break
    
    # Detect date columns
    for col in cols:
        col_lower = col.lower()
        if any(keyword in col_lower for keyword in ['date']) and not any(keyword in col_lower for keyword in ['time']):
            detected['date_cols'].append(col)
        elif any(keyword in col_lower for keyword in ['time']) and not any(keyword in col_lower for keyword in ['date']):
            detected['time_cols'].append(col)
        elif any(keyword in col_lower for keyword in ['timestamp', 'datetime']):
            detected['date_cols'].append(col)
    
    # Detect location text
    for col in cols:
        col_lower = col.lower()
        if any(keyword in col_lower for keyword in ['location', 'address', 'street', 'area']):
            detected['location_text'] = col
            break
    
    # Detect ID column
    for col in cols:
        col_lower = col.lower()
        if any(keyword in col_lower for keyword in ['id', 'number', 'report', 'case']):
            detected['id_col'] = col
            break
    
    return detected

dataset_type = detect_dataset_type(df)
key_columns = detect_key_columns(df)

st.write("**Dataset Analysis:**")
col1, col2 = st.columns(2)
with col1:
    st.write(f"- **Dataset Type:** {dataset_type.title()}")
    st.write(f"- **Rows:** {len(df):,}")
    st.write(f"- **Columns:** {len(df.columns)}")

with col2:
    st.write("**Key Columns Detected:**")
    for key, value in key_columns.items():
        if value:
            if isinstance(value, list):
                st.write(f"- **{key.replace('_', ' ').title()}:** {', '.join(value)}")
            else:
                st.write(f"- **{key.replace('_', ' ').title()}:** {value}")

if dataset_type == 'aggregated':
    st.info("📊 **Aggregated Crime Data Detected** - This dataset contains state-wise crime statistics rather than individual incident locations.")
    
    # For aggregated data, create a different visualization
    st.subheader('State-wise Crime Analysis')
    
    # Crime type mapping for better readability
    crime_mapping = {
        'Rape': 'Rape',
        'K&A': 'Kidnapping & Abduction', 
        'DD': 'Dowry Deaths',
        'AoW': 'Assault on Women',
        'AoM': 'Assault on Modesty',
        'DV': 'Domestic Violence',
        'WT': 'Women Trafficking'
    }
    
    # Year selection
    if 'Year' in df.columns:
        years = sorted(df['Year'].unique())
        selected_year = st.sidebar.selectbox('Select Year', years, index=len(years)-1)
        year_df = df[df['Year'] == selected_year]
    else:
        year_df = df
        selected_year = 'All Years'
    
    # State selection
    if 'State' in df.columns:
        states = ['All States'] + sorted(year_df['State'].unique().tolist())
        selected_state = st.sidebar.selectbox('Select State', states)
        if selected_state != 'All States':
            display_df = year_df[year_df['State'] == selected_state]
        else:
            display_df = year_df
    else:
        display_df = year_df
        selected_state = 'All States'
    
    # Crime type selection
    crime_cols = [col for col in df.columns if col in crime_mapping.keys()]
    if crime_cols:
        selected_crimes = st.sidebar.multiselect('Select Crime Types', 
                                                  options=crime_cols, 
                                                  default=crime_cols,
                                                  format_func=lambda x: crime_mapping.get(x, x))
    
    # Display summary statistics
    col1, col2, col3 = st.columns(3)
    
    if selected_crimes and len(display_df) > 0:
        total_crimes = display_df[selected_crimes].sum().sum()
        avg_per_state = total_crimes / len(display_df) if len(display_df) > 0 else 0
        highest_crime = display_df[selected_crimes].sum(axis=1).max()
        
        col1.metric('Total Crimes', f"{total_crimes:,}")
        col2.metric('Average per State', f"{avg_per_state:.0f}")
        col3.metric('Highest (Single State)', f"{highest_crime:,}")
        
        # Multiple visualization types
        if len(display_df) > 0:
            crime_totals = display_df[selected_crimes].sum()
            crime_totals.index = [crime_mapping.get(col, col) for col in crime_totals.index]
            
            # 1. Bar chart of crimes by type
            st.subheader(f'📊 Crime Distribution for {selected_state} in {selected_year}')
            st.bar_chart(crime_totals)
            
            # 2. Line chart showing trend over years (if multiple years available)
            if selected_state != 'All States' and len(years) > 1:
                st.subheader(f'📈 Crime Trends Over Time for {selected_state}')
                state_data = df[df['State'] == selected_state]
                trend_data = state_data.groupby('Year')[selected_crimes].sum()
                st.line_chart(trend_data)
            
            # 3. Area chart for overall composition
            st.subheader('📊 Crime Composition (Area Chart)')
            if len(display_df) > 1:  # Multiple states
                area_data = display_df.set_index('State')[selected_crimes]
                area_data.columns = [crime_mapping.get(col, col) for col in area_data.columns]
                st.area_chart(area_data)
            else:  # Single state - show as area chart over time
                if selected_state != 'All States' and len(years) > 1:
                    state_data = df[df['State'] == selected_state]
                    area_trend = state_data.groupby('Year')[selected_crimes].sum()
                    area_trend.columns = [crime_mapping.get(col, col) for col in area_trend.columns]
                    st.area_chart(area_trend)
                else:
                    # Show single state as pie chart alternative
                    fig, ax = plt.subplots(figsize=(8, 6))
                    colors = plt.cm.Set3(range(len(crime_totals)))
                    ax.pie(crime_totals.values, labels=crime_totals.index, autopct='%1.1f%%', colors=colors)
                    ax.set_title(f'Crime Distribution - {selected_state} ({selected_year})')
                    st.pyplot(fig)
            
            # 4. Top states comparison (when All States selected)
            if selected_state == 'All States' and len(display_df) > 1:
                st.subheader('🏆 Top 10 States by Total Crime Count')
                state_totals = display_df.set_index('State')[selected_crimes].sum(axis=1).sort_values(ascending=False).head(10)
                st.bar_chart(state_totals)
                
                # 5. Heatmap-style visualization
                st.subheader('🔥 Crime Intensity Heatmap')
                heatmap_data = display_df.set_index('State')[selected_crimes].head(15)  # Top 15 states
                heatmap_data.columns = [crime_mapping.get(col, col) for col in heatmap_data.columns]
                
                # Normalize data for better heatmap visualization
                normalized_data = heatmap_data.div(heatmap_data.max(axis=1), axis=0)
                
                try:
                    fig, ax = plt.subplots(figsize=(12, 8))
                    sns.heatmap(normalized_data.T, annot=True, cmap='Reds', fmt='.2f', 
                               cbar_kws={'label': 'Normalized Crime Rate'})
                    plt.title('Crime Types vs States (Normalized Intensity)')
                    plt.xticks(rotation=45, ha='right')
                    plt.tight_layout()
                    st.pyplot(fig)
                except ImportError:
                    st.info("Install seaborn for advanced heatmap: `pip install seaborn`")
                    # Fallback to simple color-coded table
                    st.dataframe(heatmap_data.style.background_gradient(cmap='Reds'))
            
            # 6. Data table (enhanced)
            st.subheader('📋 Detailed Data Table')
            display_table = display_df[['State'] + selected_crimes].copy()
            display_table.columns = ['State'] + [crime_mapping.get(col, col) for col in selected_crimes]
            
            # Add total column
            display_table['Total Crimes'] = display_table.iloc[:, 1:].sum(axis=1)
            
            # Style the dataframe
            styled_table = display_table.style.background_gradient(subset=display_table.columns[1:], cmap='Reds')
            st.dataframe(styled_table, use_container_width=True)
        else:
            st.warning('No data available for the selected filters.')
    
    st.stop()  # Don't proceed with incident-based analysis

elif dataset_type == 'incidents':
    st.info("🎯 **Individual Incident Data Detected** - This dataset contains individual crime records with detailed information.")
    
    # Column mapping interface
    st.subheader("📋 Column Mapping")
    with st.expander("Map your dataset columns to standard fields"):
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Required Fields:**")
            crime_col = st.selectbox("Crime/Offense Type Column", 
                                   options=[None] + df.columns.tolist(), 
                                   index=df.columns.tolist().index(key_columns['crime_type']) + 1 if key_columns['crime_type'] else 0)
            
            date_col = st.selectbox("Date Column", 
                                  options=[None] + df.columns.tolist(),
                                  index=df.columns.tolist().index(key_columns['date_cols'][0]) + 1 if key_columns['date_cols'] else 0)
        
        with col2:
            st.write("**Optional Fields:**")
            location_col = st.selectbox("Location/Address Column", 
                                      options=[None] + df.columns.tolist(),
                                      index=df.columns.tolist().index(key_columns['location_text']) + 1 if key_columns['location_text'] else 0)
            
            lat_col = st.selectbox("Latitude Column", 
                                 options=[None] + df.columns.tolist(),
                                 index=df.columns.tolist().index(key_columns['latitude']) + 1 if key_columns['latitude'] else 0)
            
            lon_col = st.selectbox("Longitude Column", 
                                 options=[None] + df.columns.tolist(),
                                 index=df.columns.tolist().index(key_columns['longitude']) + 1 if key_columns['longitude'] else 0)
    
    # Data processing for incidents
    if crime_col:
        # Basic analysis
        st.subheader("📊 Crime Analysis")
        
        # Time-based analysis if date column available
        if date_col:
            try:
                df['parsed_date'] = pd.to_datetime(df[date_col], errors='coerce')
                df['year'] = df['parsed_date'].dt.year
                df['month'] = df['parsed_date'].dt.month
                df['day_of_week'] = df['parsed_date'].dt.day_name()
                
                # Time-based filters
                col1, col2 = st.columns(2)
                with col1:
                    years = sorted(df['year'].dropna().unique())
                    if len(years) > 1:
                        selected_years = st.multiselect("Select Years", years, default=years[-3:] if len(years) > 3 else years)
                    else:
                        selected_years = years
                
                with col2:
                    months = ['All'] + [f"{i:02d} - {pd.Timestamp(2023, i, 1).strftime('%B')}" for i in range(1, 13)]
                    selected_month = st.selectbox("Select Month", months)
                
                # Filter data
                filtered_df = df[df['year'].isin(selected_years)] if selected_years else df
                if selected_month != 'All':
                    month_num = int(selected_month.split(' - ')[0])
                    filtered_df = filtered_df[filtered_df['month'] == month_num]
                
            except:
                st.warning("Could not parse date column. Proceeding with full dataset.")
                filtered_df = df
        else:
            filtered_df = df
        
        # Crime type analysis
        crime_counts = filtered_df[crime_col].value_counts()
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Incidents", len(filtered_df))
        col2.metric("Crime Types", len(crime_counts))
        col3.metric("Most Common", crime_counts.index[0] if len(crime_counts) > 0 else "N/A")
        
        # Visualizations
        st.subheader("📊 Crime Distribution")
        
        # Bar chart - Top crimes
        top_crimes = crime_counts.head(10)
        st.bar_chart(top_crimes)
        
        # Pie chart for top 5 crimes
        if len(crime_counts) > 1:
            st.subheader("🥧 Top Crime Types (Pie Chart)")
            fig, ax = plt.subplots(figsize=(10, 6))
            top_5_crimes = crime_counts.head(5)
            colors = plt.cm.Set3(range(len(top_5_crimes)))
            ax.pie(top_5_crimes.values, labels=top_5_crimes.index, autopct='%1.1f%%', colors=colors)
            ax.set_title('Top 5 Crime Types Distribution')
            st.pyplot(fig)
        
        # Time-based analysis
        if date_col and 'parsed_date' in filtered_df.columns:
            st.subheader("📈 Time-based Analysis")
            
            # Monthly trends
            if len(filtered_df) > 0:
                monthly_counts = filtered_df.groupby(['year', 'month']).size().reset_index(name='count')
                monthly_counts['date'] = pd.to_datetime(monthly_counts[['year', 'month']].assign(day=1))
                monthly_counts = monthly_counts.set_index('date')['count']
                st.line_chart(monthly_counts)
                
                # Day of week analysis
                if 'day_of_week' in filtered_df.columns:
                    dow_counts = filtered_df['day_of_week'].value_counts()
                    day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
                    dow_counts = dow_counts.reindex([day for day in day_order if day in dow_counts.index])
                    
                    st.subheader("📅 Crimes by Day of Week")
                    st.bar_chart(dow_counts)
        
        # Location analysis if available
        if location_col:
            st.subheader("📍 Location Analysis")
            location_counts = filtered_df[location_col].value_counts().head(10)
            st.write("**Top 10 Crime Locations:**")
            st.bar_chart(location_counts)
        
        # Map visualization if coordinates available
        if lat_col and lon_col:
            st.subheader("🗺️ Crime Map")
            map_df = filtered_df[[lat_col, lon_col]].dropna()
            
            if len(map_df) > 0:
                if FOLIUM_AVAILABLE:
                    center_lat = map_df[lat_col].mean()
                    center_lon = map_df[lon_col].mean()
                    
                    crime_map = folium.Map(location=[center_lat, center_lon], zoom_start=12)
                    
                    # Add markers (sample if too many)
                    sample_size = min(500, len(map_df))
                    sample_df = map_df.sample(n=sample_size)
                    
                    for idx, row in sample_df.iterrows():
                        folium.CircleMarker(
                            location=[row[lat_col], row[lon_col]],
                            radius=3,
                            popup=f"Crime at {row[lat_col]:.4f}, {row[lon_col]:.4f}",
                            color='red',
                            fillColor='red',
                            fillOpacity=0.6
                        ).add_to(crime_map)
                    
                    if STREAMLIT_FOLIUM_AVAILABLE:
                        st_folium(crime_map, width=700, height=500)
                    else:
                        st.warning("Install streamlit-folium to display interactive maps")
                else:
                    st.warning("Install folium to display maps")
                    # Fallback: show coordinate statistics
                    st.write("**Coordinate Statistics:**")
                    st.write(f"Latitude range: {map_df[lat_col].min():.4f} to {map_df[lat_col].max():.4f}")
                    st.write(f"Longitude range: {map_df[lon_col].min():.4f} to {map_df[lon_col].max():.4f}")
        
        # Data table
        st.subheader("📋 Data Sample")
        display_cols = [col for col in [crime_col, date_col, location_col, lat_col, lon_col] if col]
        st.dataframe(filtered_df[display_cols].head(20), use_container_width=True)
    
    else:
        st.warning("Please select a Crime/Offense Type column to proceed with analysis.")
    
    st.stop()

elif dataset_type == 'unknown':
    st.warning("🔍 **Unknown Dataset Format** - Let me help you analyze this data!")
    
    # Show dataset info
    st.write("**Dataset Overview:**")
    st.write("**Columns found:**", df.columns.tolist())
    st.write("**Sample data:**")
    st.dataframe(df.head(10))
    
    # Let user choose how to treat the data
    st.subheader("How would you like to analyze this data?")
    
    analysis_type = st.radio(
        "Choose analysis type:",
        ["Automatic Analysis", "Treat as Individual Incidents", "Treat as Aggregated Data", "Custom Column Analysis"]
    )
    
    if analysis_type == "Automatic Analysis":
        # Try to do some basic analysis
        st.subheader("📊 Basic Data Analysis")
        
        # Find numeric columns
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        text_cols = df.select_dtypes(include=['object']).columns.tolist()
        
        if numeric_cols:
            st.write("**Numeric Columns Summary:**")
            st.dataframe(df[numeric_cols].describe())
            
            # Plot numeric columns
            st.subheader("📈 Numeric Data Visualization")
            for col in numeric_cols[:5]:  # Limit to first 5 numeric columns
                if df[col].notna().sum() > 0:
                    st.write(f"**{col} Distribution:**")
                    fig, ax = plt.subplots(figsize=(10, 4))
                    df[col].dropna().hist(bins=30, ax=ax)
                    ax.set_title(f'Distribution of {col}')
                    ax.set_xlabel(col)
                    ax.set_ylabel('Frequency')
                    st.pyplot(fig)
        
        if text_cols:
            st.write("**Text Columns Analysis:**")
            for col in text_cols[:3]:  # Limit to first 3 text columns
                if len(df[col].dropna()) > 0:
                    value_counts = df[col].value_counts().head(10)
                    if len(value_counts) > 1:
                        st.write(f"**Top values in {col}:**")
                        st.bar_chart(value_counts)
    
    elif analysis_type == "Treat as Individual Incidents":
        # Force incident analysis
        st.info("Analyzing as individual incident data...")
        # You can copy the incident analysis code here or call a function
        
    elif analysis_type == "Treat as Aggregated Data":
        # Force aggregated analysis  
        st.info("Analyzing as aggregated statistical data...")
        # You can copy the aggregated analysis code here or call a function
        
    elif analysis_type == "Custom Column Analysis":
        st.subheader("🎛️ Custom Analysis")
        
        # Let user select columns for analysis
        col1, col2 = st.columns(2)
        
        with col1:
            x_axis = st.selectbox("Select X-axis column:", df.columns.tolist())
            chart_type = st.selectbox("Chart type:", ["Bar Chart", "Line Chart", "Scatter Plot", "Histogram"])
        
        with col2:
            if chart_type in ["Bar Chart", "Line Chart", "Scatter Plot"]:
                y_axis = st.selectbox("Select Y-axis column:", df.columns.tolist())
            else:
                y_axis = None
        
        if st.button("Generate Chart"):
            try:
                if chart_type == "Bar Chart" and y_axis:
                    chart_data = df.groupby(x_axis)[y_axis].sum().head(20)
                    st.bar_chart(chart_data)
                elif chart_type == "Line Chart" and y_axis:
                    chart_data = df.groupby(x_axis)[y_axis].sum()
                    st.line_chart(chart_data)
                elif chart_type == "Histogram":
                    fig, ax = plt.subplots(figsize=(10, 6))
                    df[x_axis].dropna().hist(bins=30, ax=ax)
                    ax.set_title(f'Distribution of {x_axis}')
                    st.pyplot(fig)
                elif chart_type == "Scatter Plot" and y_axis:
                    fig, ax = plt.subplots(figsize=(10, 6))
                    df.plot.scatter(x=x_axis, y=y_axis, ax=ax, alpha=0.6)
                    ax.set_title(f'{x_axis} vs {y_axis}')
                    st.pyplot(fig)
                    
            except Exception as e:
                st.error(f"Error generating chart: {e}")
                st.write("Please check your column selections and data types.")
    
    st.stop()

# If the file has missing or no latitude/longitude columns, offer to geocode
lat_present = ('Latitude' in df.columns) and ('Longitude' in df.columns)
missing_frac = 1.0
if lat_present:
    missing_frac = df['Latitude'].isna().mean() or 0.0

if (not lat_present) or (missing_frac > 0.05):
    with st.sidebar.expander('Missing coordinates / Geocoding'):
        st.write('This dataset is missing Latitude/Longitude or has many missing values.')
        st.write(f'Latitude column present: {lat_present}, fraction missing: {missing_frac:.2%}')
        st.write('You can attempt to geocode using the `Location` + `City` columns (internet required).')
        geocode_button = st.button('Attempt geocoding missing coordinates')
        if geocode_button:
            # attempt geocoding; show helpful message if geopy missing
            try:
                import geopy  # noqa: F401
            except Exception:
                st.error('The `geopy` package is not installed. Install it with `pip install geopy` and try again.')
            else:
                st.info('Starting geocoding. This may take time and requires an internet connection. Be polite - Nominatim has rate limits.')
                processed_dir = os.path.join('data', 'processed')
                try:
                    os.makedirs(processed_dir, exist_ok=True)
                except OSError as e:
                    st.error(f'Could not create processed directory: {e}')
                    st.stop()
                cache_path = os.path.join(processed_dir, os.path.basename(path) if 'path' in locals() else 'geocoded.csv')
                with st.spinner('Geocoding missing records (this may take a while)...'):
                    try:
                        new_df, stats = geocode_missing_coordinates(df, address_col='Location', city_col='City', lat_col='Latitude', lon_col='Longitude', cache_path=cache_path)
                        df = new_df
                        st.success(f"Geocoding finished: {stats['geocoded']} rows geocoded, {stats['total_missing']} rows had missing coords.")
                        st.info(f'Geocoded output saved to: {cache_path}')
                    except Exception as e:
                        st.error(f'Geocoding failed: {e}')
                        st.stop()

