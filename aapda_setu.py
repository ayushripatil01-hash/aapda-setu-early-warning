import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="AapdaSetu India | All-India Multi-Hazard Early Warning",
    layout="wide",
)
st.title("🇮🇳 AapdaSetu: All-India Open-Data Early Warning & Response")
st.caption(
    "Type ANY city, district, or coastal town across India to monitor live"
    " Flood, Heatwave, Cyclone & Tsunami signals"
)

# Sidebar Controls
st.sidebar.header("🔍 All-India Location Search")
city_query = st.sidebar.text_input(
    "Enter any Indian City / District / Town:", value="Amravati"
)
alert_lang = st.sidebar.radio(
    "Community Alert Language", ["English", "मराठी (Marathi)", "हिंदी (Hindi)"]
)
demo_mode = st.sidebar.selectbox(
    "Demo Simulation Mode",
    [
        "Live Open Data",
        "Simulate Flood Surge",
        "Simulate Extreme Heatwave",
        "Simulate Cyclone / Tsunami",
    ],
)

# 1. Dynamic All-India Geocoding (Finds coordinates for ANY Indian place)
lat, lon, display_name, elevation = 20.93, 77.75, "Amravati, Maharashtra", 343.0

if city_query.strip():
  geo_url = (
      "https://open-meteo.com"
      f"?name={city_query.strip()}&count=1&language=en&format=json&countryCode=IN"
  )
  try:
    geo_res = requests.get(geo_url, timeout=8).json()
    if "results" in geo_res and geo_res["results"]:
      place = geo_res["results"][0]
      lat = place["latitude"]
      lon = place["longitude"]
      state = place.get("admin1", "India")
      display_name = f"{place['name']}, {state}"
      elevation = place.get("elevation", 100.0)
    else:
      st.sidebar.warning(
          f"'{city_query}' not found in India. Showing Amravati."
      )
  except Exception:
    st.sidebar.info("Offline mode: Using default coordinates.")

st.sidebar.markdown(
    f"**Active Coordinates:** `{lat:.2f}°N, {lon:.2f}°E`  \n**Elevation:**"
    f" `{elevation} m`"
)

# 2. Fetch Live Weather + Soil Moisture + 24h Forecast
weather_url = (
    "https://open-meteo.com"
    f"?latitude={lat}&longitude={lon}"
    "&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,soil_moisture_0_to_1cm"
    "&hourly=temperature_2m,precipitation&forecast_days=1"
)

# 3. Fetch Live River Discharge (GloFAS Flood API)
flood_url = (
    "https://open-meteo.com"
    f"?latitude={lat}&longitude={lon}"
    "&daily=river_discharge,river_discharge_mean&forecast_days=1"
)

# 4. Fetch Live Major Earthquakes for Tsunami / Seismic Watch (USGS)
quake_url = "https://usgs.gov"

live_connected = True
try:
  w_res = requests.get(weather_url, timeout=8).json()
  curr = w_res["current"]
  temp = curr["temperature_2m"]
  humidity = curr["relative_humidity_2m"]
  rain = curr["precipitation"]
  wind = curr["wind_speed_10m"]
  soil = round((curr.get("soil_moisture_0_to_1cm") or 0.25) * 100, 1)
  hourly_df = pd.DataFrame({
      "Hour": w_res["hourly"]["time"][:24],
      "Temp (°C)": w_res["hourly"]["temperature_2m"][:24],
      "Rain (mm)": w_res["hourly"]["precipitation"][:24],
  }).set_index("Hour")
except Exception:
  live_connected = False
  temp, humidity, rain, wind, soil = 29.5, 48, 0.0, 11.0, 32.0
  hourly_df = pd.DataFrame(
      {
          "Temp (°C)": [24.0, 27.5, 31.0, 30.2, 27.0, 25.0],
          "Rain (mm)": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
      },
      index=["06:00", "09:00", "12:00", "15:00", "18:00", "21:00"],
  )

try:
  f_res = requests.get(flood_url, timeout=8).json()
  river_flow = round(f_res["daily"]["river_discharge"][0] or 45.0, 1)
  normal_flow = round(f_res["daily"]["river_discharge_mean"][0] or 40.0, 1)
except Exception:
  river_flow, normal_flow = 45.0, 40.0

try:
  q_res = requests.get(quake_url, timeout=8).json()
  if q_res["features"]:
    q_prop = q_res["features"][0]["properties"]
    quake_mag = q_prop["mag"]
    quake_place = q_prop["place"]
  else:
    quake_mag, quake_place = 0.0, "No M6.0+ earthquakes in last 24h"
except Exception:
  quake_mag, quake_place = 0.0, "Offline seismic watch"

# Demo Simulation Overrides
if demo_mode == "Simulate Flood Surge":
  rain, soil, river_flow = 64.0, 89.0, round(normal_flow * 3.5, 1)
elif demo_mode == "Simulate Extreme Heatwave":
  temp, humidity = 45.2, 62
elif demo_mode == "Simulate Cyclone / Tsunami":
  wind, rain, quake_mag, quake_place = 112.0, 48.0, 7.2, "Indian Ocean Offshore"

if not live_connected and demo_mode == "Live Open Data":
  st.info(
      "📡 Offline/Cached Mode active (connect active internet & refresh for"
      " live All-India data)."
  )

# 5. Area-Relative Risk Scoring Engine
is_coastal = elevation <= 25.0
flood_danger = (rain > 40 and soil > 75) or (
    river_flow > max(normal_flow * 2.2, 100.0)
)
heat_danger = temp >= 43.0 or (temp >= 40.0 and humidity >= 60)
cyclone_tsunami_danger = wind >= 85.0 or (is_coastal and quake_mag >= 6.8)

if flood_danger or heat_danger or cyclone_tsunami_danger:
  level = "RED"
  if flood_danger:
    hazard_name = "FLASH FLOOD & RIVER SURGE"
  elif heat_danger:
    hazard_name = "SEVERE HEATWAVE"
  else:
    hazard_name = "CYCLONE / COASTAL SURGE"
  st.error(
      f"🔴 RED ALERT ({display_name} — {hazard_name}): Immediate Action"
      " Required!"
  )
elif rain > 15 or temp >= 39.0 or wind >= 50.0:
  level = "ORANGE"
  hazard_name = "ELEVATED WEATHER WATCH"
  st.warning(
      f"🟠 ORANGE WARNING ({display_name} — {hazard_name}): Stay Alert &"
      " Prepare"
  )
else:
  level = "GREEN"
  hazard_name = "NORMAL"
  st.success(
      f"🟢 GREEN STATUS ({display_name}): All Environmental Signals Normal"
  )

# 6. Multi-Signal Metrics
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Rainfall (mm/h)", f"{rain}")
c2.metric("Soil Moisture", f"{soil}%")
c3.metric("River Flow (m³/s)", f"{river_flow}", f"Normal: {normal_flow}")
c4.metric("Temp (°C)", f"{temp}")
c5.metric("Humidity", f"{humidity}%")
c6.metric("Wind (km/h)", f"{wind}")

zone_type = (
    "Coastal / Low-Elevation Zone"
    if is_coastal
    else f"Inland Zone ({elevation}m elev.)"
)
st.caption(
    f"🗺️ **Zone Classification:** {zone_type} | 🌊 **USGS Seismic Feed:**"
    f" Latest M{quake_mag} — {quake_place}"
)

# 7. Dynamic Shelter & Multilingual Broadcast
shelter_text = (
    f"Nearest District High-Ground / Municipal Relief Shelter in {display_name}"
)

if level == "RED":
  msgs = {
      "English": (
          f"URGENT {hazard_name} ALERT for {display_name}! Move immediately to"
          f" {shelter_text}. Turn off main electricity/gas. National Emergency:"
          " 112 | Disaster Helpline: 1077."
      ),
      "मराठी (Marathi)": (
          f"तातडीचा इशारा ({display_name}): {hazard_name} चा धोका! कृपया"
          f" तात्काळ सुरक्षित स्थळी ({shelter_text}) जा. वीज व गॅस बंद ठेवा."
          " आपत्कालीन मदत: 112 / 1077."
      ),
      "हिंदी (Hindi)": (
          f"आपातकालीन चेतावनी ({display_name}): {hazard_name} का खतरा! तुरंत"
          f" सुरक्षित स्थान ({shelter_text}) पर जाएं। बिजली और गैस बंद करें।"
          " राष्ट्रीय आपातकाल: 112 / 1077."
      ),
  }
else:
  msgs = {
      "English": (
          f"STATUS UPDATE ({display_name}): Conditions are currently {level}."
          f" Designated shelter: {shelter_text}."
      ),
      "मराठी (Marathi)": (
          f"स्थिती अपडेट ({display_name}): सध्याची पातळी {level} आहे. जवळचे"
          f" निवारा केंद्र: {shelter_text}."
      ),
      "हिंदी (Hindi)": (
          f"स्थिति अपडेट ({display_name}): वर्तमान स्तर {level} है। निकटतम"
          f" आश्रय स्थल: {shelter_text}."
      ),
  }

# 8. Map, 24h Trend & Community Response
left, right = st.columns([1.1, 1])

with left:
  st.subheader(f"📍 Live Map & 24-Hour Trend: {display_name}")
  st.map(pd.DataFrame({"lat": [lat], "lon": [lon]}), zoom=9)
  st.line_chart(hourly_df)

with right:
  st.subheader("📢 Last-Mile Community Broadcast")
  st.text_area("Ready-to-Send Alert Message", msgs[alert_lang], height=130)
  if st.button("🚀 Broadcast Alert to Local Ward & Volunteers"):
    st.toast(
        f"Alert dispatched for {display_name} in {alert_lang}!", icon="✅"
    )

  st.divider()
  st.subheader("🙋 Citizen Ground-Truth Report")
  report = st.selectbox(
      "Report local condition:",
      [
          "None",
          "Water rising in street drain",
          "Blocked nala / culvert",
          "Extreme heat / water shortage",
          "Coastal high waves / strong winds",
      ],
  )
  if st.button("Submit Ground Report") and report != "None":
    st.warning(
        f"Citizen Report Logged for {display_name}: '{report}' — Flagged for"
        " local control room!"
    )
