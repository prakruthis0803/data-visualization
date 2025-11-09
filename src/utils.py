# src/utils.py
import pandas as pd
import numpy as np

INDIA_BOUNDS = dict(min_lat=6, max_lat=38, min_lon=68, max_lon=98)


def geocode_missing_coordinates(df, address_col='Location', city_col='City', lat_col='Latitude', lon_col='Longitude', cache_path=None, user_agent='crime-geocoder'):
    """
    Geocode rows that are missing lat/lon using geopy.Nominatim.

    - df: DataFrame to operate on (a copy is returned)
    - address_col: free-text location/address column to include in geocode queries
    - city_col: city column to add context to queries
    - lat_col, lon_col: column names for latitude and longitude (will be created if missing)
    - cache_path: optional path to write a CSV of the geocoded output to avoid repeated geocoding
    - user_agent: geopy user agent string

    Returns a new DataFrame with lat/lon filled where possible and a dict with stats.
    Note: this function requires the `geopy` package and an internet connection.
    """
    df = df.copy()
    # ensure lat/lon columns exist
    if lat_col not in df.columns:
        df[lat_col] = np.nan
    if lon_col not in df.columns:
        df[lon_col] = np.nan

    # quick check - nothing to do
    missing_mask = df[lat_col].isna() | df[lon_col].isna()
    if not missing_mask.any():
        return df, {'geocoded': 0, 'total_missing': 0}

    try:
        from geopy.geocoders import Nominatim
        from geopy.extra.rate_limiter import RateLimiter
    except Exception as e:
        raise RuntimeError('geopy is required for geocoding. Install with `pip install geopy`.') from e

    geolocator = Nominatim(user_agent=user_agent)
    geocode = RateLimiter(geolocator.geocode, min_delay_seconds=1, max_retries=2, error_wait_seconds=5)

    geocoded = 0
    total_missing = missing_mask.sum()

    # iterate rows with missing coordinates
    for idx in df[missing_mask].index:
        addr = ''
        if address_col in df.columns and pd.notna(df.at[idx, address_col]):
            addr = str(df.at[idx, address_col])
        if city_col in df.columns and pd.notna(df.at[idx, city_col]):
            if addr:
                query = f"{addr}, {df.at[idx, city_col]}, India"
            else:
                query = f"{df.at[idx, city_col]}, India"
        else:
            query = addr or None

        if not query:
            continue

        try:
            location = geocode(query)
        except Exception:
            location = None

        if location is not None:
            try:
                lat = float(location.latitude)
                lon = float(location.longitude)
                df.at[idx, lat_col] = lat
                df.at[idx, lon_col] = lon
                geocoded += 1
            except Exception:
                # skip if values invalid
                pass

    if cache_path:
        try:
            df.to_csv(cache_path, index=False)
        except Exception:
            # non-fatal
            pass

    return df, {'geocoded': int(geocoded), 'total_missing': int(total_missing)}


def assign_city_by_coords(df, city_names=None, lat_col='Latitude', lon_col='Longitude'):
    """
    Assigns a city label based on coordinates.

    - If `city_names` contains known cities (e.g. ['Mumbai','Delhi']), the function will assign
      the nearest known city centroid. Otherwise it will cluster coordinates into N clusters where
      N = len(unique City values) (or 2 fallback) and map clusters to city names when possible.
    - Returns the DataFrame with a new column `City_by_coords` and a mapping dict.
    """
    df = df.copy()
    if lat_col not in df.columns or lon_col not in df.columns:
        # nothing we can do
        return df, {}

    # drop rows without numeric coords for the purpose of assignment
    coords = df[[lat_col, lon_col]].apply(pd.to_numeric, errors='coerce')
    ok = coords.dropna()
    if ok.empty:
        return df, {}

    # Known city centroids (latitude, longitude)
    known = {
        'mumbai': (19.0760, 72.8777),
        'delhi': (28.7041, 77.1025),
    }

    mapping = {}
    df['City_by_coords'] = None

    if city_names:
        names_lower = [c.lower() for c in city_names]
        # if both mumbai and delhi present, use centroid nearest
        if 'mumbai' in names_lower and 'delhi' in names_lower:
            # compute distance to both centroids and choose nearest
            m_lat, m_lon = known['mumbai']
            d_lat, d_lon = known['delhi']
            latvals = coords[lat_col]
            lonvals = coords[lon_col]
            # simple squared distance
            dist_m = (latvals - m_lat)**2 + (lonvals - m_lon)**2
            dist_d = (latvals - d_lat)**2 + (lonvals - d_lon)**2
            assign_mumbai = dist_m <= dist_d
            df.loc[assign_mumbai.index, 'City_by_coords'] = np.where(assign_mumbai, 'Mumbai', 'Delhi')
            mapping = {'method': 'centroid', 'mapping': {'Mumbai': known['mumbai'], 'Delhi': known['delhi']}}
            return df, mapping

    # fallback: cluster into k groups where k = number of unique city labels if available
    unique_cities = df['City'].dropna().unique() if 'City' in df.columns else []
    k = len(unique_cities) if len(unique_cities) >= 2 else 2

    try:
        from sklearn.cluster import KMeans
        coords_arr = ok[[lat_col, lon_col]].values
        kmeans = KMeans(n_clusters=k, random_state=0).fit(coords_arr)
        # map back to full index
        labels = pd.Series(index=ok.index, data=kmeans.labels_)
        # assign readable names like Cluster 0/1
        for idx, lbl in labels.items():
            df.at[idx, 'City_by_coords'] = f'Cluster-{lbl}'
        mapping = {'method': 'kmeans', 'centers': kmeans.cluster_centers_.tolist()}
        return df, mapping
    except Exception:
        # if sklearn missing or clustering fails, just return original df
        return df, {}



def parse_datetime_from_cols(df, date_col='Date', time_col='Time'):
    s = df[date_col].astype(str).str.strip().replace({'nan': None})
    t = df[time_col].astype(str).str.strip().replace({'nan': None})
    combined = []
    for dd, tt in zip(s, t):
        if pd.isna(dd) and pd.isna(tt):
            combined.append(pd.NaT)
            continue
        text = ''
        if not pd.isna(dd):
            text += dd
        if not pd.isna(tt):
            text += ' ' + tt
        dt = pd.to_datetime(text, errors='coerce', dayfirst=False)
        combined.append(dt)
    return pd.to_datetime(pd.Series(combined))

def clean_incidents(df, lat_col='Latitude', lon_col='Longitude', date_col='Date', time_col='Time'):
    df = df.copy()
    if date_col in df.columns and time_col in df.columns:
        df['timestamp'] = parse_datetime_from_cols(df, date_col=date_col, time_col=time_col)
    else:
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
        else:
            raise ValueError('No Date+Time or timestamp column found')

    df[lat_col] = pd.to_numeric(df[lat_col], errors='coerce')
    df[lon_col] = pd.to_numeric(df[lon_col], errors='coerce')

    df = df.dropna(subset=[lat_col, lon_col, 'timestamp'])

    df = df[(df[lat_col] >= INDIA_BOUNDS['min_lat']) & (df[lat_col] <= INDIA_BOUNDS['max_lat']) &
            (df[lon_col] >= INDIA_BOUNDS['min_lon']) & (df[lon_col] <= INDIA_BOUNDS['max_lon'])]

    df = df.sort_values('timestamp').reset_index(drop=True)

    df['hour'] = df['timestamp'].dt.hour
    df['time_of_day'] = pd.cut(df['hour'], bins=[-1,5,11,17,23], labels=['Night','Morning','Afternoon','Evening'])

    return df
