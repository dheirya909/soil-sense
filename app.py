"""
SoilSense AI - Hybrid Soil Monitoring and Early-Warning Dashboard

The application combines:
1. ESP32-C3 sensor telemetry (soil moisture, temperature and humidity)
2. Offline Scikit-learn anomaly detection and short-term trend forecasting
3. Open-Meteo weather context (no key required for non-commercial use)
4. Gemini-generated plain-language reports when internet and a key are available
5. A fully offline, model-informed report fallback
6. English, Hindi, Punjabi, Marathi and Bengali interface/report support

Target Python Version: 3.11+
Dependencies:
    pip install customtkinter matplotlib requests numpy scikit-learn pillow tkintermapview

Gemini setup (recommended):
    Set the GEMINI_API_KEY environment variable before launching the app.
    The key is never stored in this source file.
"""

import os
import sys
import json
import time
import csv
import threading
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

import requests
import numpy as np
from PIL import Image, ImageTk, ImageFilter, ImageEnhance

# --- SCIKIT-LEARN INTEGRATION ---
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

import tkinter as tk
from tkinter import filedialog, messagebox

# CustomTkinter with standard Tkinter fallback
try:
    import customtkinter as ctk
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")
except ImportError:
    import tkinter as ctk
    print("Warning: CustomTkinter not installed. Run 'pip install customtkinter'.")

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Optional embedded OpenStreetMap location picker. The rest of the app keeps
# working if this extra package has not been installed.
try:
    import tkintermapview
except ImportError:
    tkintermapview = None


# ==========================================
# CONFIGURATION & GRAYSCALE COLOR PALETTE
# ==========================================
CONFIG_FILE = "soilsense_config.json"
DEFAULT_CONFIG = {
    "esp32_ip": "http://192.168.4.1/data",
    "refresh_interval_ms": 1000,
    "dry_calibration": 3000,
    "wet_calibration": 1200,
    "high_humidity_threshold": 80.0,
    "site_name": "SoilSense Demo Site",
    "latitude": 28.6139,
    "longitude": 77.2090,
    "weather_enabled": True,
    "gemini_model": "gemini-2.5-flash",
    "language": "English"
}

LANGUAGE_NATIVE_NAMES = {
    "English": "English",
    "Hindi": "हिन्दी",
    "Punjabi": "ਪੰਜਾਬੀ",
    "Marathi": "मराठी",
    "Bengali": "বাংলা"
}
LANGUAGE_FROM_DISPLAY = {
    display: language
    for language, display in LANGUAGE_NATIVE_NAMES.items()
}
LANGUAGE_API_CODES = {
    "English": "en",
    "Hindi": "hi",
    "Punjabi": "pa",
    "Marathi": "mr",
    "Bengali": "bn"
}

UI_TEXT = {
    "English": {
        "initializing": "Initializing Hybrid Local ML + Cloud AI Engine...",
        "dashboard_title": "SOILSENSE AI  |  HYBRID SOIL INTELLIGENCE",
        "surface_temp": "SURFACE TEMP",
        "atmos_humidity": "ATMOS HUMIDITY",
        "soil_moisture_index": "RELATIVE SOIL MOISTURE INDEX",
        "relative_moisture": "RELATIVE MOISTURE",
        "monitoring_indicators": "MONITORING INDICATORS & LOCAL ML",
        "saturation_warning": "Saturation Warning",
        "cold_wet_condition": "Cold-Wet Condition",
        "moisture_change_rate": "Moisture Change Rate",
        "ai_anomaly": "AI Anomaly Detection",
        "five_min_forecast": "Five-Minute Forecast",
        "monitoring_priority": "Monitoring Priority",
        "area_weather": "AREA WEATHER  •  OPEN-METEO",
        "temp": "TEMP",
        "humidity": "HUMIDITY",
        "rain_6h": "RAIN 6H",
        "gemini": "GEMINI",
        "checking": "CHECKING",
        "refresh": "Refresh",
        "updating": "UPDATING",
        "key_ready": "KEY READY",
        "key_missing": "KEY MISSING",
        "offline": "OFFLINE",
        "unavailable": "UNAVAILABLE",
        "live_plot": "Live Telemetry Plot",
        "report_generator": "AI Report Generator",
        "settings": "Settings",
        "generate_report": "Generate Hybrid AI Report",
        "export_report": "Export Report (.txt)",
        "report_intro": "Click 'Generate Hybrid AI Report'. Gemini will be used when a key and internet are available; otherwise the local ML fallback will generate the report.",
        "site_name": "Survey Sector / Site Name:",
        "esp32_url": "ESP32 Endpoint URL:",
        "dry_calibration": "Dry Calibration Value (Raw ADC):",
        "wet_calibration": "Wet Calibration Value (Raw ADC):",
        "latitude": "Site Latitude:",
        "longitude": "Site Longitude:",
        "find_site": "Find Monitoring Site:",
        "search_placeholder": "Search city, address or site name",
        "search_place": "Search Place",
        "detect_location": "Detect Approx. Location",
        "location_help": "Search, detect an approximate laptop location, or click the map. Then save settings.",
        "gemini_model": "Gemini Model:",
        "language": "Dashboard & Report Language:",
        "save_settings": "Save Settings",
        "export_csv": "Export CSV Log File",
        "last_update": "Last Update",
        "never": "Never",
        "latency": "Latency",
        "online": "ONLINE",
        "disconnected": "DISCONNECTED",
        "calibrating": "CALIBRATING",
        "unusual_pattern": "UNUSUAL PATTERN DETECTED",
        "normal_pattern": "NORMAL PATTERN",
        "rising": "RISING",
        "falling": "FALLING",
        "stable": "STABLE",
        "generating": "Generating...",
        "analyzing": "Analyzing sensor history, weather context and AI outputs...",
        "saved_title": "Settings",
        "saved_message": "Configuration saved successfully.",
        "restart_note": "Restart the app once to apply the new language everywhere.",
        "no_sensor_title": "No Sensor Data",
        "no_sensor_message": "Collect at least one sensor reading before generating a report.",
        "connection_title": "Connection Failure",
        "connection_message": "Lost connection with the SoilSense ESP32 surveying node."
    },
    "Hindi": {
        "initializing": "हाइब्रिड लोकल ML और क्लाउड AI इंजन शुरू हो रहा है...",
        "dashboard_title": "SOILSENSE AI  |  हाइब्रिड मृदा बुद्धिमत्ता",
        "surface_temp": "सतह तापमान",
        "atmos_humidity": "वायुमंडलीय आर्द्रता",
        "soil_moisture_index": "सापेक्ष मृदा नमी सूचकांक",
        "relative_moisture": "सापेक्ष नमी",
        "monitoring_indicators": "निगरानी सूचक और लोकल ML",
        "saturation_warning": "संतृप्ति चेतावनी",
        "cold_wet_condition": "ठंडी-गीली स्थिति",
        "moisture_change_rate": "नमी परिवर्तन दर",
        "ai_anomaly": "AI असामान्यता पहचान",
        "five_min_forecast": "पाँच मिनट का पूर्वानुमान",
        "monitoring_priority": "निगरानी प्राथमिकता",
        "area_weather": "क्षेत्रीय मौसम  •  OPEN-METEO",
        "temp": "तापमान",
        "humidity": "आर्द्रता",
        "rain_6h": "6 घंटे की वर्षा",
        "gemini": "GEMINI",
        "checking": "जाँच जारी",
        "refresh": "रीफ्रेश",
        "updating": "अपडेट हो रहा है",
        "key_ready": "कुंजी तैयार",
        "key_missing": "कुंजी उपलब्ध नहीं",
        "offline": "ऑफलाइन",
        "unavailable": "अनुपलब्ध",
        "live_plot": "लाइव टेलीमेट्री ग्राफ",
        "report_generator": "AI रिपोर्ट जनरेटर",
        "settings": "सेटिंग्स",
        "generate_report": "हाइब्रिड AI रिपोर्ट बनाएँ",
        "export_report": "रिपोर्ट निर्यात करें (.txt)",
        "report_intro": "रिपोर्ट बनाने के लिए बटन दबाएँ। इंटरनेट या Gemini उपलब्ध न होने पर लोकल ML रिपोर्ट बनाएगा।",
        "site_name": "सर्वे क्षेत्र / साइट का नाम:",
        "esp32_url": "ESP32 एंडपॉइंट URL:",
        "dry_calibration": "सूखी कैलिब्रेशन वैल्यू (Raw ADC):",
        "wet_calibration": "गीली कैलिब्रेशन वैल्यू (Raw ADC):",
        "latitude": "साइट अक्षांश:",
        "longitude": "साइट देशांतर:",
        "find_site": "निगरानी साइट खोजें:",
        "search_placeholder": "शहर, पता या साइट का नाम खोजें",
        "search_place": "स्थान खोजें",
        "detect_location": "अनुमानित स्थान पहचानें",
        "location_help": "स्थान खोजें, अनुमानित लैपटॉप स्थान लें या मानचित्र पर क्लिक करें। फिर सेटिंग्स सेव करें।",
        "gemini_model": "Gemini मॉडल:",
        "language": "डैशबोर्ड और रिपोर्ट भाषा:",
        "save_settings": "सेटिंग्स सेव करें",
        "export_csv": "CSV लॉग निर्यात करें",
        "last_update": "अंतिम अपडेट",
        "never": "कभी नहीं",
        "latency": "विलंब",
        "online": "ऑनलाइन",
        "disconnected": "डिस्कनेक्टेड",
        "calibrating": "कैलिब्रेशन जारी",
        "unusual_pattern": "असामान्य पैटर्न मिला",
        "normal_pattern": "सामान्य पैटर्न",
        "rising": "बढ़ रहा है",
        "falling": "घट रहा है",
        "stable": "स्थिर",
        "generating": "रिपोर्ट बन रही है...",
        "analyzing": "सेंसर इतिहास, मौसम और AI परिणामों का विश्लेषण हो रहा है...",
        "saved_title": "सेटिंग्स",
        "saved_message": "कॉन्फ़िगरेशन सफलतापूर्वक सेव हुआ।",
        "restart_note": "नई भाषा हर जगह लागू करने के लिए ऐप एक बार पुनः शुरू करें।",
        "no_sensor_title": "सेंसर डेटा नहीं",
        "no_sensor_message": "रिपोर्ट से पहले कम-से-कम एक सेंसर रीडिंग लें।",
        "connection_title": "कनेक्शन विफल",
        "connection_message": "SoilSense ESP32 सर्वे नोड से कनेक्शन टूट गया।"
    },
    "Punjabi": {
        "initializing": "ਹਾਈਬ੍ਰਿਡ ਲੋਕਲ ML ਅਤੇ ਕਲਾਉਡ AI ਇੰਜਣ ਸ਼ੁਰੂ ਹੋ ਰਿਹਾ ਹੈ...",
        "dashboard_title": "SOILSENSE AI  |  ਹਾਈਬ੍ਰਿਡ ਮਿੱਟੀ ਬੁੱਧੀ",
        "surface_temp": "ਸਤਹ ਤਾਪਮਾਨ",
        "atmos_humidity": "ਵਾਤਾਵਰਣੀ ਨਮੀ",
        "soil_moisture_index": "ਸਾਪੇਖ ਮਿੱਟੀ ਨਮੀ ਸੂਚਕ",
        "relative_moisture": "ਸਾਪੇਖ ਨਮੀ",
        "monitoring_indicators": "ਨਿਗਰਾਨੀ ਸੂਚਕ ਅਤੇ ਲੋਕਲ ML",
        "saturation_warning": "ਸੰਤ੍ਰਿਪਤੀ ਚੇਤਾਵਨੀ",
        "cold_wet_condition": "ਠੰਡੀ-ਗੀਲੀ ਸਥਿਤੀ",
        "moisture_change_rate": "ਨਮੀ ਬਦਲਾਅ ਦਰ",
        "ai_anomaly": "AI ਅਸਧਾਰਣਤਾ ਪਛਾਣ",
        "five_min_forecast": "ਪੰਜ ਮਿੰਟ ਦਾ ਅਨੁਮਾਨ",
        "monitoring_priority": "ਨਿਗਰਾਨੀ ਤਰਜੀਹ",
        "area_weather": "ਖੇਤਰੀ ਮੌਸਮ  •  OPEN-METEO",
        "temp": "ਤਾਪਮਾਨ",
        "humidity": "ਨਮੀ",
        "rain_6h": "6 ਘੰਟੇ ਦੀ ਵਰਖਾ",
        "gemini": "GEMINI",
        "checking": "ਜਾਂਚ ਜਾਰੀ",
        "refresh": "ਤਾਜ਼ਾ ਕਰੋ",
        "updating": "ਅਪਡੇਟ ਹੋ ਰਿਹਾ ਹੈ",
        "key_ready": "ਕੁੰਜੀ ਤਿਆਰ",
        "key_missing": "ਕੁੰਜੀ ਨਹੀਂ",
        "offline": "ਆਫਲਾਈਨ",
        "unavailable": "ਉਪਲਬਧ ਨਹੀਂ",
        "live_plot": "ਲਾਈਵ ਟੈਲੀਮੀਟਰੀ ਗ੍ਰਾਫ",
        "report_generator": "AI ਰਿਪੋਰਟ ਜਨਰੇਟਰ",
        "settings": "ਸੈਟਿੰਗਾਂ",
        "generate_report": "ਹਾਈਬ੍ਰਿਡ AI ਰਿਪੋਰਟ ਬਣਾਓ",
        "export_report": "ਰਿਪੋਰਟ ਐਕਸਪੋਰਟ ਕਰੋ (.txt)",
        "report_intro": "ਰਿਪੋਰਟ ਬਣਾਉਣ ਲਈ ਬਟਨ ਦਬਾਓ। ਇੰਟਰਨੈੱਟ ਜਾਂ Gemini ਨਾ ਹੋਣ 'ਤੇ ਲੋਕਲ ML ਰਿਪੋਰਟ ਬਣਾਏਗਾ।",
        "site_name": "ਸਰਵੇ ਖੇਤਰ / ਸਾਈਟ ਨਾਮ:",
        "esp32_url": "ESP32 ਐਂਡਪੌਇੰਟ URL:",
        "dry_calibration": "ਸੁੱਕੀ ਕੈਲੀਬ੍ਰੇਸ਼ਨ ਵੈਲਯੂ (Raw ADC):",
        "wet_calibration": "ਗੀਲੀ ਕੈਲੀਬ੍ਰੇਸ਼ਨ ਵੈਲਯੂ (Raw ADC):",
        "latitude": "ਸਾਈਟ ਅਕਸ਼ਾਂਸ਼:",
        "longitude": "ਸਾਈਟ ਦੇਸ਼ਾਂਤਰ:",
        "find_site": "ਨਿਗਰਾਨੀ ਸਾਈਟ ਲੱਭੋ:",
        "search_placeholder": "ਸ਼ਹਿਰ, ਪਤਾ ਜਾਂ ਸਾਈਟ ਨਾਮ ਲੱਭੋ",
        "search_place": "ਥਾਂ ਲੱਭੋ",
        "detect_location": "ਅੰਦਾਜ਼ਨ ਥਾਂ ਪਛਾਣੋ",
        "location_help": "ਥਾਂ ਲੱਭੋ, ਲੈਪਟਾਪ ਦੀ ਅੰਦਾਜ਼ਨ ਥਾਂ ਲਵੋ ਜਾਂ ਨਕਸ਼ੇ 'ਤੇ ਕਲਿੱਕ ਕਰੋ। ਫਿਰ ਸੈਟਿੰਗਾਂ ਸੰਭਾਲੋ।",
        "gemini_model": "Gemini ਮਾਡਲ:",
        "language": "ਡੈਸ਼ਬੋਰਡ ਅਤੇ ਰਿਪੋਰਟ ਭਾਸ਼ਾ:",
        "save_settings": "ਸੈਟਿੰਗਾਂ ਸੰਭਾਲੋ",
        "export_csv": "CSV ਲਾਗ ਐਕਸਪੋਰਟ ਕਰੋ",
        "last_update": "ਆਖਰੀ ਅਪਡੇਟ",
        "never": "ਕਦੇ ਨਹੀਂ",
        "latency": "ਦੇਰੀ",
        "online": "ਆਨਲਾਈਨ",
        "disconnected": "ਡਿਸਕਨੈਕਟਡ",
        "calibrating": "ਕੈਲੀਬ੍ਰੇਸ਼ਨ ਜਾਰੀ",
        "unusual_pattern": "ਅਸਧਾਰਣ ਪੈਟਰਨ ਮਿਲਿਆ",
        "normal_pattern": "ਸਧਾਰਣ ਪੈਟਰਨ",
        "rising": "ਵੱਧ ਰਿਹਾ",
        "falling": "ਘੱਟ ਰਿਹਾ",
        "stable": "ਸਥਿਰ",
        "generating": "ਰਿਪੋਰਟ ਬਣ ਰਹੀ ਹੈ...",
        "analyzing": "ਸੈਂਸਰ ਇਤਿਹਾਸ, ਮੌਸਮ ਅਤੇ AI ਨਤੀਜੇ ਵਿਸ਼ਲੇਸ਼ਿਤ ਹੋ ਰਹੇ ਹਨ...",
        "saved_title": "ਸੈਟਿੰਗਾਂ",
        "saved_message": "ਕੰਫਿਗਰੇਸ਼ਨ ਸਫਲਤਾਪੂਰਵਕ ਸੰਭਾਲੀ ਗਈ।",
        "restart_note": "ਨਵੀਂ ਭਾਸ਼ਾ ਹਰ ਥਾਂ ਲਾਗੂ ਕਰਨ ਲਈ ਐਪ ਇੱਕ ਵਾਰ ਮੁੜ ਚਲਾਓ।",
        "no_sensor_title": "ਸੈਂਸਰ ਡਾਟਾ ਨਹੀਂ",
        "no_sensor_message": "ਰਿਪੋਰਟ ਤੋਂ ਪਹਿਲਾਂ ਘੱਟੋ-ਘੱਟ ਇੱਕ ਸੈਂਸਰ ਰੀਡਿੰਗ ਲਵੋ।",
        "connection_title": "ਕਨੈਕਸ਼ਨ ਅਸਫਲ",
        "connection_message": "SoilSense ESP32 ਸਰਵੇ ਨੋਡ ਨਾਲ ਕਨੈਕਸ਼ਨ ਟੁੱਟ ਗਿਆ।"
    },
    "Marathi": {
        "initializing": "हायब्रिड लोकल ML आणि क्लाउड AI इंजिन सुरू होत आहे...",
        "dashboard_title": "SOILSENSE AI  |  हायब्रिड मृदा बुद्धिमत्ता",
        "surface_temp": "पृष्ठभाग तापमान",
        "atmos_humidity": "वातावरणीय आर्द्रता",
        "soil_moisture_index": "सापेक्ष माती ओलावा निर्देशांक",
        "relative_moisture": "सापेक्ष ओलावा",
        "monitoring_indicators": "निरीक्षण निर्देशक आणि लोकल ML",
        "saturation_warning": "संतृप्तता इशारा",
        "cold_wet_condition": "थंड-ओलसर स्थिती",
        "moisture_change_rate": "ओलावा बदल दर",
        "ai_anomaly": "AI असामान्यता शोध",
        "five_min_forecast": "पाच मिनिटांचा अंदाज",
        "monitoring_priority": "निरीक्षण प्राधान्य",
        "area_weather": "परिसर हवामान  •  OPEN-METEO",
        "temp": "तापमान",
        "humidity": "आर्द्रता",
        "rain_6h": "6 तासांचा पाऊस",
        "gemini": "GEMINI",
        "checking": "तपासणी सुरू",
        "refresh": "रिफ्रेश",
        "updating": "अपडेट होत आहे",
        "key_ready": "की तयार",
        "key_missing": "की उपलब्ध नाही",
        "offline": "ऑफलाइन",
        "unavailable": "अनुपलब्ध",
        "live_plot": "लाइव्ह टेलीमेट्री आलेख",
        "report_generator": "AI अहवाल जनरेटर",
        "settings": "सेटिंग्ज",
        "generate_report": "हायब्रिड AI अहवाल तयार करा",
        "export_report": "अहवाल निर्यात करा (.txt)",
        "report_intro": "अहवालासाठी बटण दाबा. इंटरनेट किंवा Gemini उपलब्ध नसल्यास लोकल ML अहवाल तयार करेल.",
        "site_name": "सर्वे क्षेत्र / साइटचे नाव:",
        "esp32_url": "ESP32 एंडपॉइंट URL:",
        "dry_calibration": "कोरडे कॅलिब्रेशन मूल्य (Raw ADC):",
        "wet_calibration": "ओले कॅलिब्रेशन मूल्य (Raw ADC):",
        "latitude": "साइट अक्षांश:",
        "longitude": "साइट रेखांश:",
        "find_site": "निरीक्षण साइट शोधा:",
        "search_placeholder": "शहर, पत्ता किंवा साइटचे नाव शोधा",
        "search_place": "ठिकाण शोधा",
        "detect_location": "अंदाजे स्थान शोधा",
        "location_help": "ठिकाण शोधा, लॅपटॉपचे अंदाजे स्थान घ्या किंवा नकाशावर क्लिक करा. नंतर सेटिंग्ज सेव करा.",
        "gemini_model": "Gemini मॉडेल:",
        "language": "डॅशबोर्ड आणि अहवाल भाषा:",
        "save_settings": "सेटिंग्ज सेव करा",
        "export_csv": "CSV लॉग निर्यात करा",
        "last_update": "शेवटचे अपडेट",
        "never": "कधीही नाही",
        "latency": "विलंब",
        "online": "ऑनलाइन",
        "disconnected": "डिस्कनेक्टेड",
        "calibrating": "कॅलिब्रेशन सुरू",
        "unusual_pattern": "असामान्य नमुना आढळला",
        "normal_pattern": "सामान्य नमुना",
        "rising": "वाढत आहे",
        "falling": "कमी होत आहे",
        "stable": "स्थिर",
        "generating": "अहवाल तयार होत आहे...",
        "analyzing": "सेन्सर इतिहास, हवामान आणि AI परिणामांचे विश्लेषण होत आहे...",
        "saved_title": "सेटिंग्ज",
        "saved_message": "कॉन्फिगरेशन यशस्वीरीत्या सेव झाले.",
        "restart_note": "नवीन भाषा सर्वत्र लागू करण्यासाठी ॲप एकदा पुन्हा सुरू करा.",
        "no_sensor_title": "सेन्सर डेटा नाही",
        "no_sensor_message": "अहवालापूर्वी किमान एक सेन्सर रीडिंग घ्या.",
        "connection_title": "कनेक्शन अयशस्वी",
        "connection_message": "SoilSense ESP32 सर्वे नोडशी कनेक्शन तुटले."
    },
    "Bengali": {
        "initializing": "হাইব্রিড লোকাল ML এবং ক্লাউড AI ইঞ্জিন চালু হচ্ছে...",
        "dashboard_title": "SOILSENSE AI  |  হাইব্রিড মৃত্তিকা বুদ্ধিমত্তা",
        "surface_temp": "পৃষ্ঠের তাপমাত্রা",
        "atmos_humidity": "বায়ুমণ্ডলীয় আর্দ্রতা",
        "soil_moisture_index": "আপেক্ষিক মাটির আর্দ্রতা সূচক",
        "relative_moisture": "আপেক্ষিক আর্দ্রতা",
        "monitoring_indicators": "পর্যবেক্ষণ সূচক এবং লোকাল ML",
        "saturation_warning": "সম্পৃক্ততা সতর্কতা",
        "cold_wet_condition": "ঠান্ডা-ভেজা অবস্থা",
        "moisture_change_rate": "আর্দ্রতা পরিবর্তনের হার",
        "ai_anomaly": "AI অস্বাভাবিকতা শনাক্তকরণ",
        "five_min_forecast": "পাঁচ মিনিটের পূর্বাভাস",
        "monitoring_priority": "পর্যবেক্ষণ অগ্রাধিকার",
        "area_weather": "এলাকার আবহাওয়া  •  OPEN-METEO",
        "temp": "তাপমাত্রা",
        "humidity": "আর্দ্রতা",
        "rain_6h": "6 ঘণ্টার বৃষ্টি",
        "gemini": "GEMINI",
        "checking": "যাচাই চলছে",
        "refresh": "রিফ্রেশ",
        "updating": "আপডেট হচ্ছে",
        "key_ready": "কী প্রস্তুত",
        "key_missing": "কী নেই",
        "offline": "অফলাইন",
        "unavailable": "অনুপলব্ধ",
        "live_plot": "লাইভ টেলিমেট্রি গ্রাফ",
        "report_generator": "AI রিপোর্ট জেনারেটর",
        "settings": "সেটিংস",
        "generate_report": "হাইব্রিড AI রিপোর্ট তৈরি করুন",
        "export_report": "রিপোর্ট এক্সপোর্ট করুন (.txt)",
        "report_intro": "রিপোর্ট তৈরির বোতাম চাপুন। ইন্টারনেট বা Gemini না থাকলে লোকাল ML রিপোর্ট তৈরি করবে।",
        "site_name": "সার্ভে এলাকা / সাইটের নাম:",
        "esp32_url": "ESP32 এন্ডপয়েন্ট URL:",
        "dry_calibration": "শুকনো ক্যালিব্রেশন মান (Raw ADC):",
        "wet_calibration": "ভেজা ক্যালিব্রেশন মান (Raw ADC):",
        "latitude": "সাইট অক্ষাংশ:",
        "longitude": "সাইট দ্রাঘিমাংশ:",
        "find_site": "পর্যবেক্ষণ সাইট খুঁজুন:",
        "search_placeholder": "শহর, ঠিকানা বা সাইটের নাম খুঁজুন",
        "search_place": "স্থান খুঁজুন",
        "detect_location": "আনুমানিক অবস্থান শনাক্ত করুন",
        "location_help": "স্থান খুঁজুন, ল্যাপটপের আনুমানিক অবস্থান নিন বা মানচিত্রে ক্লিক করুন। তারপর সেটিংস সেভ করুন।",
        "gemini_model": "Gemini মডেল:",
        "language": "ড্যাশবোর্ড এবং রিপোর্টের ভাষা:",
        "save_settings": "সেটিংস সেভ করুন",
        "export_csv": "CSV লগ এক্সপোর্ট করুন",
        "last_update": "সর্বশেষ আপডেট",
        "never": "কখনও নয়",
        "latency": "বিলম্ব",
        "online": "অনলাইন",
        "disconnected": "বিচ্ছিন্ন",
        "calibrating": "ক্যালিব্রেশন চলছে",
        "unusual_pattern": "অস্বাভাবিক প্যাটার্ন শনাক্ত",
        "normal_pattern": "স্বাভাবিক প্যাটার্ন",
        "rising": "বাড়ছে",
        "falling": "কমছে",
        "stable": "স্থিতিশীল",
        "generating": "রিপোর্ট তৈরি হচ্ছে...",
        "analyzing": "সেন্সর ইতিহাস, আবহাওয়া এবং AI ফলাফল বিশ্লেষণ হচ্ছে...",
        "saved_title": "সেটিংস",
        "saved_message": "কনফিগারেশন সফলভাবে সেভ হয়েছে।",
        "restart_note": "নতুন ভাষা সর্বত্র প্রয়োগ করতে অ্যাপ একবার পুনরায় চালু করুন।",
        "no_sensor_title": "সেন্সর ডেটা নেই",
        "no_sensor_message": "রিপোর্টের আগে অন্তত একটি সেন্সর রিডিং নিন।",
        "connection_title": "সংযোগ ব্যর্থ",
        "connection_message": "SoilSense ESP32 সার্ভে নোডের সংযোগ বিচ্ছিন্ন হয়েছে।"
    }
}

UI_EXTRA_TEXT = {
    "English": {
        "map_optional": "Interactive map is optional.\nInstall it with:\npython -m pip install tkintermapview\n\nPlace search and approximate location detection still work.",
        "save_for_weather": "Click Save Settings to use this for weather.",
        "monitoring_site": "Monitoring Site",
        "map_selected": "Map-selected site",
        "enter_place": "Enter a city, address or site name first.",
        "searching_for": "Searching for {query}...",
        "no_place": "No matching place was found.",
        "place_found": "Place found: {label}",
        "search_failed": "Location search failed.",
        "detecting_location": "Detecting approximate public-IP location...",
        "detection_failed": "Location detection failed.",
        "approximate_location": "Approximate IP location: {label}",
        "location_unavailable": "Location unavailable: {message}",
        "firmware": "ESP32 Firmware",
        "export_complete": "Export Complete",
        "report_saved": "Report saved successfully to:\n{path}",
        "export_failed": "Export Failed",
        "error_occurred": "An error occurred: {error}",
        "error": "Error",
        "validation_error": "Calibration values must be integers and coordinates must be valid numbers.\n\n{error}",
        "csv_saved": "CSV log saved to:\n{path}",
        "csv_failed": "Failed to export CSV: {error}",
        "text_files": "Text files",
        "csv_files": "CSV files"
    },
    "Hindi": {
        "map_optional": "इंटरैक्टिव मानचित्र वैकल्पिक है।\nइंस्टॉल करें:\npython -m pip install tkintermapview\n\nस्थान खोज और अनुमानित स्थान पहचान फिर भी काम करेंगे।",
        "save_for_weather": "मौसम के लिए इस स्थान का उपयोग करने हेतु सेटिंग्स सेव करें।",
        "monitoring_site": "निगरानी साइट",
        "map_selected": "मानचित्र से चुनी गई साइट",
        "enter_place": "पहले शहर, पता या साइट का नाम दर्ज करें।",
        "searching_for": "{query} खोजा जा रहा है...",
        "no_place": "मिलता-जुलता स्थान नहीं मिला।",
        "place_found": "स्थान मिला: {label}",
        "search_failed": "स्थान खोज विफल रही।",
        "detecting_location": "सार्वजनिक IP से अनुमानित स्थान खोजा जा रहा है...",
        "detection_failed": "स्थान पहचान विफल रही।",
        "approximate_location": "अनुमानित IP स्थान: {label}",
        "location_unavailable": "स्थान अनुपलब्ध: {message}",
        "firmware": "ESP32 फर्मवेयर",
        "export_complete": "निर्यात पूर्ण",
        "report_saved": "रिपोर्ट सफलतापूर्वक यहाँ सेव हुई:\n{path}",
        "export_failed": "निर्यात विफल",
        "error_occurred": "त्रुटि हुई: {error}",
        "error": "त्रुटि",
        "validation_error": "कैलिब्रेशन मान पूर्णांक और निर्देशांक वैध संख्याएँ होने चाहिए।\n\n{error}",
        "csv_saved": "CSV लॉग यहाँ सेव हुआ:\n{path}",
        "csv_failed": "CSV निर्यात विफल: {error}",
        "text_files": "टेक्स्ट फ़ाइलें",
        "csv_files": "CSV फ़ाइलें"
    },
    "Punjabi": {
        "map_optional": "ਇੰਟਰਐਕਟਿਵ ਨਕਸ਼ਾ ਵਿਕਲਪਿਕ ਹੈ।\nਇੰਸਟਾਲ ਕਰੋ:\npython -m pip install tkintermapview\n\nਥਾਂ ਖੋਜ ਅਤੇ ਅੰਦਾਜ਼ਨ ਥਾਂ ਪਛਾਣ ਫਿਰ ਵੀ ਕੰਮ ਕਰਨਗੇ।",
        "save_for_weather": "ਮੌਸਮ ਲਈ ਇਹ ਥਾਂ ਵਰਤਣ ਵਾਸਤੇ ਸੈਟਿੰਗਾਂ ਸੰਭਾਲੋ।",
        "monitoring_site": "ਨਿਗਰਾਨੀ ਸਾਈਟ",
        "map_selected": "ਨਕਸ਼ੇ ਤੋਂ ਚੁਣੀ ਸਾਈਟ",
        "enter_place": "ਪਹਿਲਾਂ ਸ਼ਹਿਰ, ਪਤਾ ਜਾਂ ਸਾਈਟ ਨਾਮ ਦਰਜ ਕਰੋ।",
        "searching_for": "{query} ਲੱਭਿਆ ਜਾ ਰਿਹਾ ਹੈ...",
        "no_place": "ਮਿਲਦੀ ਥਾਂ ਨਹੀਂ ਲੱਭੀ।",
        "place_found": "ਥਾਂ ਮਿਲੀ: {label}",
        "search_failed": "ਥਾਂ ਖੋਜ ਅਸਫਲ ਰਹੀ।",
        "detecting_location": "ਜਨਤਕ IP ਤੋਂ ਅੰਦਾਜ਼ਨ ਥਾਂ ਲੱਭੀ ਜਾ ਰਹੀ ਹੈ...",
        "detection_failed": "ਥਾਂ ਪਛਾਣ ਅਸਫਲ ਰਹੀ।",
        "approximate_location": "ਅੰਦਾਜ਼ਨ IP ਥਾਂ: {label}",
        "location_unavailable": "ਥਾਂ ਉਪਲਬਧ ਨਹੀਂ: {message}",
        "firmware": "ESP32 ਫਰਮਵੇਅਰ",
        "export_complete": "ਐਕਸਪੋਰਟ ਪੂਰਾ",
        "report_saved": "ਰਿਪੋਰਟ ਇੱਥੇ ਸੰਭਾਲੀ ਗਈ:\n{path}",
        "export_failed": "ਐਕਸਪੋਰਟ ਅਸਫਲ",
        "error_occurred": "ਗਲਤੀ ਹੋਈ: {error}",
        "error": "ਗਲਤੀ",
        "validation_error": "ਕੈਲੀਬ੍ਰੇਸ਼ਨ ਮੁੱਲ ਪੂਰਨ ਅੰਕ ਅਤੇ ਕੋਆਰਡੀਨੇਟ ਵੈਧ ਨੰਬਰ ਹੋਣੇ ਚਾਹੀਦੇ ਹਨ।\n\n{error}",
        "csv_saved": "CSV ਲਾਗ ਇੱਥੇ ਸੰਭਾਲਿਆ ਗਿਆ:\n{path}",
        "csv_failed": "CSV ਐਕਸਪੋਰਟ ਅਸਫਲ: {error}",
        "text_files": "ਟੈਕਸਟ ਫਾਈਲਾਂ",
        "csv_files": "CSV ਫਾਈਲਾਂ"
    },
    "Marathi": {
        "map_optional": "इंटरॅक्टिव्ह नकाशा पर्यायी आहे।\nइंस्टॉल करा:\npython -m pip install tkintermapview\n\nठिकाण शोध आणि अंदाजे स्थान शोध तरीही काम करतील।",
        "save_for_weather": "हवामानासाठी हे स्थान वापरण्यास सेटिंग्ज सेव करा।",
        "monitoring_site": "निरीक्षण साइट",
        "map_selected": "नकाशावरून निवडलेली साइट",
        "enter_place": "प्रथम शहर, पत्ता किंवा साइटचे नाव टाका।",
        "searching_for": "{query} शोधत आहे...",
        "no_place": "जुळणारे ठिकाण सापडले नाही।",
        "place_found": "ठिकाण सापडले: {label}",
        "search_failed": "ठिकाण शोध अयशस्वी।",
        "detecting_location": "सार्वजनिक IP वरून अंदाजे स्थान शोधत आहे...",
        "detection_failed": "स्थान शोध अयशस्वी।",
        "approximate_location": "अंदाजे IP स्थान: {label}",
        "location_unavailable": "स्थान उपलब्ध नाही: {message}",
        "firmware": "ESP32 फर्मवेअर",
        "export_complete": "निर्यात पूर्ण",
        "report_saved": "अहवाल येथे सेव झाला:\n{path}",
        "export_failed": "निर्यात अयशस्वी",
        "error_occurred": "त्रुटी आली: {error}",
        "error": "त्रुटी",
        "validation_error": "कॅलिब्रेशन मूल्ये पूर्णांक आणि निर्देशांक वैध संख्या असाव्यात।\n\n{error}",
        "csv_saved": "CSV लॉग येथे सेव झाला:\n{path}",
        "csv_failed": "CSV निर्यात अयशस्वी: {error}",
        "text_files": "टेक्स्ट फाइल्स",
        "csv_files": "CSV फाइल्स"
    },
    "Bengali": {
        "map_optional": "ইন্টারঅ্যাক্টিভ মানচিত্র ঐচ্ছিক।\nইনস্টল করুন:\npython -m pip install tkintermapview\n\nস্থান অনুসন্ধান এবং আনুমানিক অবস্থান শনাক্তকরণ তবুও কাজ করবে।",
        "save_for_weather": "আবহাওয়ার জন্য এই অবস্থান ব্যবহার করতে সেটিংস সেভ করুন।",
        "monitoring_site": "পর্যবেক্ষণ সাইট",
        "map_selected": "মানচিত্রে নির্বাচিত সাইট",
        "enter_place": "প্রথমে শহর, ঠিকানা বা সাইটের নাম লিখুন।",
        "searching_for": "{query} খোঁজা হচ্ছে...",
        "no_place": "মিলযুক্ত স্থান পাওয়া যায়নি।",
        "place_found": "স্থান পাওয়া গেছে: {label}",
        "search_failed": "স্থান অনুসন্ধান ব্যর্থ।",
        "detecting_location": "পাবলিক IP থেকে আনুমানিক অবস্থান শনাক্ত হচ্ছে...",
        "detection_failed": "অবস্থান শনাক্তকরণ ব্যর্থ।",
        "approximate_location": "আনুমানিক IP অবস্থান: {label}",
        "location_unavailable": "অবস্থান অনুপলব্ধ: {message}",
        "firmware": "ESP32 ফার্মওয়্যার",
        "export_complete": "এক্সপোর্ট সম্পূর্ণ",
        "report_saved": "রিপোর্ট এখানে সেভ হয়েছে:\n{path}",
        "export_failed": "এক্সপোর্ট ব্যর্থ",
        "error_occurred": "ত্রুটি ঘটেছে: {error}",
        "error": "ত্রুটি",
        "validation_error": "ক্যালিব্রেশন মান পূর্ণসংখ্যা এবং স্থানাঙ্ক বৈধ সংখ্যা হতে হবে।\n\n{error}",
        "csv_saved": "CSV লগ এখানে সেভ হয়েছে:\n{path}",
        "csv_failed": "CSV এক্সপোর্ট ব্যর্থ: {error}",
        "text_files": "টেক্সট ফাইল",
        "csv_files": "CSV ফাইল"
    }
}
for _language, _extra in UI_EXTRA_TEXT.items():
    UI_TEXT[_language].update(_extra)


def ui_text(language: str, key: str) -> str:
    """Returns a translated UI string with English as a safe fallback."""
    language_table = UI_TEXT.get(language, UI_TEXT["English"])
    return language_table.get(key, UI_TEXT["English"].get(key, key))


REPORT_TEXT = {
    "English": {
        "report_title": "SOIL MONITORING REPORT",
        "mode": "REPORT MODE",
        "local_mode": "OFFLINE LOCAL ML FALLBACK",
        "cloud_mode": "GEMINI CLOUD AI + LOCAL SCIKIT-LEARN",
        "site": "Site",
        "timestamp": "Report Timestamp",
        "samples": "Analyzed Samples",
        "sensor_summary": "ON-SITE SENSOR SUMMARY",
        "soil_moisture": "Relative Soil Moisture Index",
        "peak": "Peak",
        "measured_temp": "Measured Temperature",
        "measured_humidity": "Measured Atmospheric Humidity",
        "change_rate": "Relative Moisture Change Rate",
        "local_outputs": "LOCAL MACHINE-LEARNING OUTPUTS",
        "isolation_status": "Isolation Forest Pattern Status",
        "normal": "NORMAL PATTERN DETECTED",
        "unusual": "UNUSUAL PATTERN DETECTED",
        "forecast": "Five-Minute Moisture Trend Estimate",
        "calibrating": "CALIBRATING - collect at least 30 seconds of history",
        "saturation": "Saturation Warning Indicator",
        "cold_wet": "Cold-Wet Condition Indicator",
        "priority": "Monitoring Priority Score",
        "weather": "AREA-LEVEL WEATHER CONTEXT",
        "area_temp": "Current area temperature",
        "area_humidity": "Current area humidity",
        "rain_probability": "Maximum rain probability (next 6 h)",
        "expected_rain": "Expected precipitation (next 6 h)",
        "weather_unavailable": "Weather context unavailable; offline mode continues.",
        "interpretation": "AI INTERPRETATION & RECOMMENDED ACTION",
        "status": "MONITORING STATUS",
        "alert": "ALERT",
        "watch": "WATCH",
        "stable": "STABLE",
        "alert_action": "Verify the sensor reading and inspect the site for water accumulation, leakage or drainage problems. Continue monitoring and obtain detailed soil testing before major land-use or construction decisions.",
        "watch_action": "Continue monitoring the site. Check drainage and observe whether the relative soil-moisture trend continues.",
        "stable_action": "No major anomaly has been detected in the monitored variables. Continue routine monitoring.",
        "cloud_analysis": "GEMINI PLAIN-LANGUAGE ANALYSIS",
        "limitation": "LIMITATION",
        "limitation_text": "This is preliminary AI-assisted monitoring. It does not determine bearing capacity, construction safety, liquefaction, frost heave, ground movement or structural soil stability. Detailed professional soil testing may be required.",
        "generated": "Report generated by SoilSense AI Hybrid Engine v3.1",
        "no_data": "ERROR: Collect sensor readings before generating a report."
    },
    "Hindi": {
        "report_title": "मृदा निगरानी रिपोर्ट",
        "mode": "रिपोर्ट मोड",
        "local_mode": "ऑफलाइन लोकल ML बैकअप",
        "cloud_mode": "GEMINI क्लाउड AI + लोकल SCIKIT-LEARN",
        "site": "साइट",
        "timestamp": "रिपोर्ट समय",
        "samples": "विश्लेषित नमूने",
        "sensor_summary": "साइट पर सेंसर सारांश",
        "soil_moisture": "सापेक्ष मृदा नमी सूचकांक",
        "peak": "अधिकतम",
        "measured_temp": "मापा गया तापमान",
        "measured_humidity": "मापी गई वायुमंडलीय आर्द्रता",
        "change_rate": "सापेक्ष नमी परिवर्तन दर",
        "local_outputs": "लोकल मशीन लर्निंग परिणाम",
        "isolation_status": "Isolation Forest पैटर्न स्थिति",
        "normal": "सामान्य पैटर्न मिला",
        "unusual": "असामान्य पैटर्न मिला",
        "forecast": "पाँच मिनट की नमी प्रवृत्ति",
        "calibrating": "कैलिब्रेशन जारी - कम-से-कम 30 सेकंड का डेटा लें",
        "saturation": "संतृप्ति चेतावनी सूचक",
        "cold_wet": "ठंडी-गीली स्थिति सूचक",
        "priority": "निगरानी प्राथमिकता स्कोर",
        "weather": "क्षेत्रीय मौसम संदर्भ",
        "area_temp": "वर्तमान क्षेत्रीय तापमान",
        "area_humidity": "वर्तमान क्षेत्रीय आर्द्रता",
        "rain_probability": "अगले 6 घंटों में अधिकतम वर्षा संभावना",
        "expected_rain": "अगले 6 घंटों में अपेक्षित वर्षा",
        "weather_unavailable": "मौसम संदर्भ उपलब्ध नहीं; ऑफलाइन मोड जारी है।",
        "interpretation": "AI व्याख्या और अनुशंसित कार्रवाई",
        "status": "निगरानी स्थिति",
        "alert": "चेतावनी",
        "watch": "निगरानी रखें",
        "stable": "स्थिर",
        "alert_action": "सेंसर रीडिंग की पुष्टि करें और जलभराव, रिसाव या निकासी समस्या के लिए साइट की जाँच करें। बड़े भूमि-उपयोग या निर्माण निर्णय से पहले विस्तृत मृदा परीक्षण कराएँ।",
        "watch_action": "साइट की निगरानी जारी रखें। जल निकासी जाँचें और देखें कि मृदा नमी की प्रवृत्ति जारी रहती है या नहीं।",
        "stable_action": "निगरानी किए गए मानों में कोई बड़ी असामान्यता नहीं मिली। नियमित निगरानी जारी रखें।",
        "cloud_analysis": "GEMINI का सरल भाषा में विश्लेषण",
        "limitation": "सीमा",
        "limitation_text": "यह प्रारंभिक AI-सहायित निगरानी है। यह वहन क्षमता, निर्माण सुरक्षा, द्रवीकरण, फ्रॉस्ट हीव, भूमि गति या संरचनात्मक मृदा स्थिरता निर्धारित नहीं करती। पेशेवर मृदा परीक्षण आवश्यक हो सकता है।",
        "generated": "SoilSense AI Hybrid Engine v3.1 द्वारा रिपोर्ट तैयार",
        "no_data": "त्रुटि: रिपोर्ट से पहले सेंसर रीडिंग लें।"
    },
    "Punjabi": {
        "report_title": "ਮਿੱਟੀ ਨਿਗਰਾਨੀ ਰਿਪੋਰਟ",
        "mode": "ਰਿਪੋਰਟ ਮੋਡ",
        "local_mode": "ਆਫਲਾਈਨ ਲੋਕਲ ML ਬੈਕਅੱਪ",
        "cloud_mode": "GEMINI ਕਲਾਉਡ AI + ਲੋਕਲ SCIKIT-LEARN",
        "site": "ਸਾਈਟ",
        "timestamp": "ਰਿਪੋਰਟ ਸਮਾਂ",
        "samples": "ਵਿਸ਼ਲੇਸ਼ਿਤ ਨਮੂਨੇ",
        "sensor_summary": "ਸਾਈਟ ਸੈਂਸਰ ਸੰਖੇਪ",
        "soil_moisture": "ਸਾਪੇਖ ਮਿੱਟੀ ਨਮੀ ਸੂਚਕ",
        "peak": "ਵੱਧ ਤੋਂ ਵੱਧ",
        "measured_temp": "ਮਾਪਿਆ ਤਾਪਮਾਨ",
        "measured_humidity": "ਮਾਪੀ ਵਾਤਾਵਰਣੀ ਨਮੀ",
        "change_rate": "ਸਾਪੇਖ ਨਮੀ ਬਦਲਾਅ ਦਰ",
        "local_outputs": "ਲੋਕਲ ਮਸ਼ੀਨ ਲਰਨਿੰਗ ਨਤੀਜੇ",
        "isolation_status": "Isolation Forest ਪੈਟਰਨ ਸਥਿਤੀ",
        "normal": "ਸਧਾਰਣ ਪੈਟਰਨ ਮਿਲਿਆ",
        "unusual": "ਅਸਧਾਰਣ ਪੈਟਰਨ ਮਿਲਿਆ",
        "forecast": "ਪੰਜ ਮਿੰਟ ਦੀ ਨਮੀ ਰੁਝਾਨ ਅਨੁਮਾਨ",
        "calibrating": "ਕੈਲੀਬ੍ਰੇਸ਼ਨ ਜਾਰੀ - ਘੱਟੋ-ਘੱਟ 30 ਸਕਿੰਟ ਦਾ ਡਾਟਾ ਲਵੋ",
        "saturation": "ਸੰਤ੍ਰਿਪਤੀ ਚੇਤਾਵਨੀ ਸੂਚਕ",
        "cold_wet": "ਠੰਡੀ-ਗੀਲੀ ਸਥਿਤੀ ਸੂਚਕ",
        "priority": "ਨਿਗਰਾਨੀ ਤਰਜੀਹ ਸਕੋਰ",
        "weather": "ਖੇਤਰੀ ਮੌਸਮ ਸੰਦਰਭ",
        "area_temp": "ਮੌਜੂਦਾ ਖੇਤਰੀ ਤਾਪਮਾਨ",
        "area_humidity": "ਮੌਜੂਦਾ ਖੇਤਰੀ ਨਮੀ",
        "rain_probability": "ਅਗਲੇ 6 ਘੰਟਿਆਂ ਵਿੱਚ ਵੱਧ ਤੋਂ ਵੱਧ ਵਰਖਾ ਸੰਭਾਵਨਾ",
        "expected_rain": "ਅਗਲੇ 6 ਘੰਟਿਆਂ ਵਿੱਚ ਸੰਭਾਵਿਤ ਵਰਖਾ",
        "weather_unavailable": "ਮੌਸਮ ਸੰਦਰਭ ਉਪਲਬਧ ਨਹੀਂ; ਆਫਲਾਈਨ ਮੋਡ ਜਾਰੀ ਹੈ।",
        "interpretation": "AI ਵਿਆਖਿਆ ਅਤੇ ਸਿਫਾਰਸ਼ੀ ਕਾਰਵਾਈ",
        "status": "ਨਿਗਰਾਨੀ ਸਥਿਤੀ",
        "alert": "ਚੇਤਾਵਨੀ",
        "watch": "ਨਿਗਰਾਨੀ ਰੱਖੋ",
        "stable": "ਸਥਿਰ",
        "alert_action": "ਸੈਂਸਰ ਰੀਡਿੰਗ ਦੀ ਪੁਸ਼ਟੀ ਕਰੋ ਅਤੇ ਪਾਣੀ ਇਕੱਠਾ ਹੋਣ, ਰਿਸਾਅ ਜਾਂ ਨਿਕਾਸੀ ਸਮੱਸਿਆ ਲਈ ਸਾਈਟ ਜਾਂਚੋ। ਵੱਡੇ ਭੂ-ਵਰਤੋਂ ਜਾਂ ਨਿਰਮਾਣ ਫੈਸਲੇ ਤੋਂ ਪਹਿਲਾਂ ਵਿਸਥਾਰਤ ਮਿੱਟੀ ਟੈਸਟ ਕਰਵਾਓ।",
        "watch_action": "ਸਾਈਟ ਦੀ ਨਿਗਰਾਨੀ ਜਾਰੀ ਰੱਖੋ। ਨਿਕਾਸੀ ਜਾਂਚੋ ਅਤੇ ਵੇਖੋ ਕਿ ਮਿੱਟੀ ਦੀ ਨਮੀ ਦਾ ਰੁਝਾਨ ਜਾਰੀ ਰਹਿੰਦਾ ਹੈ ਜਾਂ ਨਹੀਂ।",
        "stable_action": "ਨਿਗਰਾਨੀ ਕੀਤੇ ਮੁੱਲਾਂ ਵਿੱਚ ਕੋਈ ਵੱਡੀ ਅਸਧਾਰਣਤਾ ਨਹੀਂ ਮਿਲੀ। ਰੁਟੀਨ ਨਿਗਰਾਨੀ ਜਾਰੀ ਰੱਖੋ।",
        "cloud_analysis": "GEMINI ਦਾ ਸਧਾਰਣ ਭਾਸ਼ਾ ਵਿਸ਼ਲੇਸ਼ਣ",
        "limitation": "ਸੀਮਾ",
        "limitation_text": "ਇਹ ਸ਼ੁਰੂਆਤੀ AI-ਸਹਾਇਤ ਨਿਗਰਾਨੀ ਹੈ। ਇਹ ਭਾਰ ਝੱਲਣ ਸਮਰੱਥਾ, ਨਿਰਮਾਣ ਸੁਰੱਖਿਆ, ਦ੍ਰਵੀਕਰਨ, ਫ੍ਰਾਸਟ ਹੀਵ, ਜ਼ਮੀਨੀ ਹਿਲਜੁਲ ਜਾਂ ਸੰਰਚਨਾਤਮਕ ਮਿੱਟੀ ਸਥਿਰਤਾ ਨਿਰਧਾਰਤ ਨਹੀਂ ਕਰਦੀ। ਪੇਸ਼ੇਵਰ ਮਿੱਟੀ ਟੈਸਟ ਲੋੜੀਂਦਾ ਹੋ ਸਕਦਾ ਹੈ।",
        "generated": "SoilSense AI Hybrid Engine v3.1 ਦੁਆਰਾ ਰਿਪੋਰਟ ਤਿਆਰ",
        "no_data": "ਗਲਤੀ: ਰਿਪੋਰਟ ਤੋਂ ਪਹਿਲਾਂ ਸੈਂਸਰ ਰੀਡਿੰਗ ਲਵੋ।"
    },
    "Marathi": {
        "report_title": "मृदा निरीक्षण अहवाल",
        "mode": "अहवाल मोड",
        "local_mode": "ऑफलाइन लोकल ML बॅकअप",
        "cloud_mode": "GEMINI क्लाउड AI + लोकल SCIKIT-LEARN",
        "site": "साइट",
        "timestamp": "अहवाल वेळ",
        "samples": "विश्लेषित नमुने",
        "sensor_summary": "साइटवरील सेन्सर सारांश",
        "soil_moisture": "सापेक्ष माती ओलावा निर्देशांक",
        "peak": "कमाल",
        "measured_temp": "मोजलेले तापमान",
        "measured_humidity": "मोजलेली वातावरणीय आर्द्रता",
        "change_rate": "सापेक्ष ओलावा बदल दर",
        "local_outputs": "लोकल मशीन लर्निंग परिणाम",
        "isolation_status": "Isolation Forest नमुना स्थिती",
        "normal": "सामान्य नमुना आढळला",
        "unusual": "असामान्य नमुना आढळला",
        "forecast": "पाच मिनिटांचा ओलावा कल अंदाज",
        "calibrating": "कॅलिब्रेशन सुरू - किमान 30 सेकंदांचा डेटा घ्या",
        "saturation": "संतृप्तता इशारा निर्देशक",
        "cold_wet": "थंड-ओलसर स्थिती निर्देशक",
        "priority": "निरीक्षण प्राधान्य गुण",
        "weather": "परिसर हवामान संदर्भ",
        "area_temp": "सध्याचे परिसर तापमान",
        "area_humidity": "सध्याची परिसर आर्द्रता",
        "rain_probability": "पुढील 6 तासांतील कमाल पावसाची शक्यता",
        "expected_rain": "पुढील 6 तासांतील अपेक्षित पाऊस",
        "weather_unavailable": "हवामान संदर्भ उपलब्ध नाही; ऑफलाइन मोड सुरू आहे.",
        "interpretation": "AI विश्लेषण आणि सुचवलेली कृती",
        "status": "निरीक्षण स्थिती",
        "alert": "इशारा",
        "watch": "लक्ष ठेवा",
        "stable": "स्थिर",
        "alert_action": "सेन्सर रीडिंग तपासा आणि पाणी साचणे, गळती किंवा निचरा समस्या यासाठी साइट पाहा. मोठ्या भू-वापर किंवा बांधकाम निर्णयापूर्वी सविस्तर मृदा परीक्षण करा.",
        "watch_action": "साइटचे निरीक्षण सुरू ठेवा. निचरा तपासा आणि मातीतील ओलाव्याचा कल सुरू राहतो का ते पाहा.",
        "stable_action": "निरीक्षण केलेल्या मूल्यांमध्ये मोठी असामान्यता आढळली नाही. नियमित निरीक्षण सुरू ठेवा.",
        "cloud_analysis": "GEMINI चे सोप्या भाषेतील विश्लेषण",
        "limitation": "मर्यादा",
        "limitation_text": "हे प्राथमिक AI-सहायित निरीक्षण आहे. ते वहन क्षमता, बांधकाम सुरक्षितता, द्रवीकरण, फ्रॉस्ट हीव, जमिनीची हालचाल किंवा संरचनात्मक माती स्थिरता ठरवत नाही. व्यावसायिक मृदा परीक्षण आवश्यक असू शकते.",
        "generated": "SoilSense AI Hybrid Engine v3.1 द्वारे अहवाल तयार",
        "no_data": "त्रुटी: अहवालापूर्वी सेन्सर रीडिंग घ्या."
    },
    "Bengali": {
        "report_title": "মাটি পর্যবেক্ষণ রিপোর্ট",
        "mode": "রিপোর্ট মোড",
        "local_mode": "অফলাইন লোকাল ML ব্যাকআপ",
        "cloud_mode": "GEMINI ক্লাউড AI + লোকাল SCIKIT-LEARN",
        "site": "সাইট",
        "timestamp": "রিপোর্টের সময়",
        "samples": "বিশ্লেষিত নমুনা",
        "sensor_summary": "সাইট সেন্সর সারাংশ",
        "soil_moisture": "আপেক্ষিক মাটির আর্দ্রতা সূচক",
        "peak": "সর্বোচ্চ",
        "measured_temp": "পরিমাপ করা তাপমাত্রা",
        "measured_humidity": "পরিমাপ করা বায়ুমণ্ডলীয় আর্দ্রতা",
        "change_rate": "আপেক্ষিক আর্দ্রতা পরিবর্তনের হার",
        "local_outputs": "লোকাল মেশিন লার্নিং ফলাফল",
        "isolation_status": "Isolation Forest প্যাটার্ন অবস্থা",
        "normal": "স্বাভাবিক প্যাটার্ন শনাক্ত",
        "unusual": "অস্বাভাবিক প্যাটার্ন শনাক্ত",
        "forecast": "পাঁচ মিনিটের আর্দ্রতা প্রবণতা পূর্বাভাস",
        "calibrating": "ক্যালিব্রেশন চলছে - অন্তত 30 সেকেন্ডের ডেটা নিন",
        "saturation": "সম্পৃক্ততা সতর্কতা সূচক",
        "cold_wet": "ঠান্ডা-ভেজা অবস্থা সূচক",
        "priority": "পর্যবেক্ষণ অগ্রাধিকার স্কোর",
        "weather": "এলাকার আবহাওয়া প্রসঙ্গ",
        "area_temp": "বর্তমান এলাকার তাপমাত্রা",
        "area_humidity": "বর্তমান এলাকার আর্দ্রতা",
        "rain_probability": "পরবর্তী 6 ঘণ্টায় সর্বোচ্চ বৃষ্টির সম্ভাবনা",
        "expected_rain": "পরবর্তী 6 ঘণ্টায় প্রত্যাশিত বৃষ্টি",
        "weather_unavailable": "আবহাওয়ার প্রসঙ্গ অনুপলব্ধ; অফলাইন মোড চলছে।",
        "interpretation": "AI বিশ্লেষণ এবং প্রস্তাবিত পদক্ষেপ",
        "status": "পর্যবেক্ষণ অবস্থা",
        "alert": "সতর্কতা",
        "watch": "নজর রাখুন",
        "stable": "স্থিতিশীল",
        "alert_action": "সেন্সর রিডিং যাচাই করুন এবং পানি জমা, লিকেজ বা নিষ্কাশন সমস্যার জন্য সাইট পরীক্ষা করুন। বড় ভূমি-ব্যবহার বা নির্মাণ সিদ্ধান্তের আগে বিস্তারিত মাটি পরীক্ষা করান।",
        "watch_action": "সাইট পর্যবেক্ষণ চালিয়ে যান। নিষ্কাশন পরীক্ষা করুন এবং মাটির আর্দ্রতার প্রবণতা অব্যাহত থাকে কি না দেখুন।",
        "stable_action": "পর্যবেক্ষিত মানে বড় কোনো অস্বাভাবিকতা শনাক্ত হয়নি। নিয়মিত পর্যবেক্ষণ চালিয়ে যান।",
        "cloud_analysis": "GEMINI-এর সহজ ভাষার বিশ্লেষণ",
        "limitation": "সীমাবদ্ধতা",
        "limitation_text": "এটি প্রাথমিক AI-সহায়িত পর্যবেক্ষণ। এটি ভারবহন ক্ষমতা, নির্মাণ নিরাপত্তা, তরলীকরণ, ফ্রস্ট হিভ, ভূমির নড়াচড়া বা কাঠামোগত মাটির স্থিতিশীলতা নির্ধারণ করে না। পেশাদার মাটি পরীক্ষা প্রয়োজন হতে পারে।",
        "generated": "SoilSense AI Hybrid Engine v3.1 দ্বারা রিপোর্ট তৈরি",
        "no_data": "ত্রুটি: রিপোর্ট তৈরির আগে সেন্সর রিডিং নিন।"
    }
}


def report_text(language: str, key: str) -> str:
    language_table = REPORT_TEXT.get(language, REPORT_TEXT["English"])
    return language_table.get(key, REPORT_TEXT["English"].get(key, key))

# Grayscale / Desaturated Aesthetic Palette
COLOR_BG = "#0D0E10"
COLOR_CARD = "#16181C"
COLOR_CARD_BORDER = "#2A2D34"
COLOR_ACCENT = "#D0D5DD"         # Light Gray / Off-white primary focus
COLOR_GREEN = "#41B883"          # Stable
COLOR_ORANGE = "#F2A93B"         # Watch
COLOR_RED = "#E45B5B"            # Alert
COLOR_TEXT_MAIN = "#E6E8EC"      # High contrast light gray text
COLOR_TEXT_MUTED = "#828995"     # Subdued gray text


def bundled_resource_path(filename: str) -> str:
    """Finds optional assets both in source mode and inside PyInstaller."""
    bundle_root = getattr(
        sys,
        "_MEIPASS",
        os.path.dirname(os.path.abspath(__file__))
    )
    return os.path.join(bundle_root, filename)


# ==========================================
# 1. SOIL MONITORING INDICATORS & LOCAL ML ENGINE
# ==========================================
class LandSurveyMatrixEngine:
    """
    Computes transparent monitoring indicators and runs local Scikit-learn
    models. The indicators are preliminary screening aids, not substitutes for
    laboratory or professional geotechnical testing.
    """

    def __init__(self):
        self.anomaly_detector = IsolationForest(
            n_estimators=100,
            contamination=0.05,
            random_state=42
        )
        self.trend_regressor = LinearRegression()
        self.last_forecast_ready = False
        self.last_forecast_r2 = 0.0
        self.last_forecast_slope = 0.0

    @staticmethod
    def calculate_ssi(raw_adc: int, dry_val: int, wet_val: int) -> float:
        """Relative Soil Moisture Index (0-100%) from calibrated ADC values."""
        if dry_val == wet_val:
            return 0.0
        ssi = ((dry_val - raw_adc) / (dry_val - wet_val)) * 100.0
        return max(0.0, min(100.0, ssi))

    @staticmethod
    def calculate_swi(ssi: float, humidity: float) -> float:
        """
        Saturation Warning Indicator (0-100).
        This transparent heuristic combines local relative soil moisture with
        ambient humidity. It does not diagnose liquefaction or bearing capacity.
        """
        risk = (ssi * 0.75) + (humidity * 0.25)
        if ssi < 55.0:
            risk *= 0.4
        return max(0.0, min(100.0, risk))

    @staticmethod
    def calculate_cwi(temp: float, ssi: float) -> float:
        """
        Cold-Wet Condition Indicator (0-100).
        It flags the combination of low measured temperature and wet soil.
        It is not a frost-heave diagnosis.
        """
        if temp > 5.0:
            return 0.0
        cold_factor = max(0.0, min(1.0, (5.0 - temp) / 10.0))
        return max(0.0, min(100.0, cold_factor * ssi))

    @staticmethod
    def calculate_moisture_change_rate(
        history: List[Dict[str, Any]],
        fallback_interval_sec: float = 1.0
    ) -> float:
        """Relative moisture-index change per minute over the latest readings."""
        if len(history) < 5:
            return 0.0

        window = history[-5:]
        delta_ssi = float(window[-1].get("ssi", 0)) - float(window[0].get("ssi", 0))

        first_ts = window[0].get("timestamp")
        last_ts = window[-1].get("timestamp")

        if first_ts is not None and last_ts is not None and last_ts > first_ts:
            total_time_min = (float(last_ts) - float(first_ts)) / 60.0
        else:
            total_time_min = ((len(window) - 1) * fallback_interval_sec) / 60.0

        return delta_ssi / total_time_min if total_time_min > 0 else 0.0

    @staticmethod
    def calculate_priority(
        ssi: float,
        saturation_warning: float,
        cold_wet: float,
        is_anomaly: bool = False
    ) -> float:
        """Monitoring Priority Score (0-100), not an engineering safety score."""
        score = (0.50 * ssi) + (0.35 * saturation_warning) + (0.15 * cold_wet)
        if is_anomaly:
            score += 20.0
        return max(0.0, min(100.0, score))

    # --------------------------------------
    # SCIKIT-LEARN ML FUNCTIONS
    # --------------------------------------
    def detect_anomalies(self, history: List[Dict[str, Any]]) -> bool:
        """
        Learns the previous pattern and tests the newest reading separately.
        The model identifies unusual combinations; it does not identify cause.
        """
        if len(history) < 21:
            return False

        baseline = history[:-1]
        latest = history[-1]

        x_train = np.array([
            [
                float(d.get("temperature", 0)),
                float(d.get("humidity", 0)),
                float(d.get("ssi", 0))
            ]
            for d in baseline
        ])

        x_latest = np.array([[
            float(latest.get("temperature", 0)),
            float(latest.get("humidity", 0)),
            float(latest.get("ssi", 0))
        ]])

        scaler = StandardScaler()
        x_train_scaled = scaler.fit_transform(x_train)
        x_latest_scaled = scaler.transform(x_latest)

        self.anomaly_detector.fit(x_train_scaled)
        prediction = self.anomaly_detector.predict(x_latest_scaled)[0]
        standardized_distance = float(
            np.linalg.norm(x_latest_scaled[0])
        )

        # The distance guard reduces false alarms at the edge of a normal,
        # slowly changing trend while retaining multivariable anomaly detection.
        return bool(
            prediction == -1
            and standardized_distance >= 3.0
        )

    def predict_future_ssi(self, history: List[Dict[str, Any]], minutes_ahead: float = 5.0) -> float:
        """Forecasts the Relative Soil Moisture Index using actual timestamps."""
        valid_history = [
            d for d in history
            if "timestamp" in d and "ssi" in d
        ][-300:]

        self.last_forecast_ready = False
        self.last_forecast_r2 = 0.0
        self.last_forecast_slope = 0.0

        if len(valid_history) < 10:
            return float(valid_history[-1].get("ssi", 0.0)) if valid_history else 0.0

        start_time = float(valid_history[0]["timestamp"])
        x_time = np.array([
            (float(d["timestamp"]) - start_time) / 60.0
            for d in valid_history
        ]).reshape(-1, 1)
        y_ssi = np.array([float(d.get("ssi", 0.0)) for d in valid_history])

        observed_minutes = float(x_time[-1][0] - x_time[0][0])
        if observed_minutes < 0.5:
            return float(y_ssi[-1])

        self.trend_regressor.fit(x_time, y_ssi)
        future_time = float(x_time[-1][0] + minutes_ahead)
        predicted_ssi = float(self.trend_regressor.predict([[future_time]])[0])

        self.last_forecast_ready = True
        self.last_forecast_r2 = max(0.0, float(self.trend_regressor.score(x_time, y_ssi)))
        self.last_forecast_slope = float(self.trend_regressor.coef_[0])

        return max(0.0, min(100.0, predicted_ssi))


# ==========================================
# 2. HYBRID AI REPORT GENERATOR
# ==========================================
class AISurveyReportGenerator:
    """Generates Gemini reports with an automatic offline ML fallback."""

    def __init__(
        self,
        matrix_engine: LandSurveyMatrixEngine,
        config: Dict[str, Any]
    ):
        self.engine = matrix_engine
        self.config = config
        self.last_cloud_error = ""

    @property
    def language(self) -> str:
        return str(self.config.get("language", "English"))

    def rt(self, key: str) -> str:
        return report_text(self.language, key)

    def fetch_weather_context(self) -> Dict[str, Any]:
        """
        Fetches area-level weather context from Open-Meteo.
        Open-Meteo is contextual data, not an on-site sensor reading.
        """
        if not bool(self.config.get("weather_enabled", True)):
            return {
                "available": False,
                "reason": "Weather integration disabled",
                "source": "Open-Meteo"
            }

        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": float(self.config.get("latitude", 28.6139)),
            "longitude": float(self.config.get("longitude", 77.2090)),
            "current": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "precipitation"
            ),
            "hourly": (
                "precipitation_probability,"
                "precipitation"
            ),
            "forecast_hours": 6,
            "timezone": "auto"
        }

        try:
            response = requests.get(url, params=params, timeout=8.0)
            response.raise_for_status()
            payload = response.json()

            current = payload.get("current", {})
            hourly = payload.get("hourly", {})
            rain_probabilities = [
                float(value)
                for value in hourly.get("precipitation_probability", [])
                if value is not None
            ]
            precipitation = [
                float(value)
                for value in hourly.get("precipitation", [])
                if value is not None
            ]

            return {
                "available": True,
                "current_temperature": current.get("temperature_2m"),
                "current_humidity": current.get("relative_humidity_2m"),
                "current_precipitation": current.get("precipitation", 0.0),
                "maximum_rain_probability_6h": (
                    max(rain_probabilities) if rain_probabilities else 0.0
                ),
                "expected_rainfall_6h": sum(precipitation[:6]),
                "source": "Open-Meteo"
            }
        except Exception as error:
            return {
                "available": False,
                "reason": str(error),
                "source": "Open-Meteo"
            }

    def generate_gemini_text(self, prompt: str) -> Optional[str]:
        """
        Calls Gemini through REST. No extra SDK is needed.
        The key must be provided through GEMINI_API_KEY.
        """
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.last_cloud_error = ""

        if not api_key:
            self.last_cloud_error = "GEMINI_API_KEY is not set."
            return None

        requested_model = str(
            self.config.get("gemini_model", "gemini-2.5-flash")
        ).strip()
        candidate_models = []
        for model_name in (requested_model, "gemini-3.5-flash"):
            if model_name and model_name not in candidate_models:
                candidate_models.append(model_name)

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 700
            }
        }

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key
        }

        errors = []
        for model_name in candidate_models:
            url = (
                "https://generativelanguage.googleapis.com/"
                f"v1beta/models/{model_name}:generateContent"
            )
            try:
                response = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=15.0
                )
                response.raise_for_status()
                result = response.json()
                text_parts = (
                    result.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [])
                )
                generated_text = "\n".join(
                    str(part.get("text", "")).strip()
                    for part in text_parts
                    if part.get("text")
                ).strip()

                if generated_text:
                    return generated_text

                errors.append(f"{model_name}: empty response")
            except Exception as error:
                errors.append(f"{model_name}: {error}")

        self.last_cloud_error = " | ".join(errors)
        return None

    @staticmethod
    def _choose_monitoring_status(
        avg_ssi: float,
        forecast_ssi: float,
        moisture_rate: float,
        is_anomaly: bool,
        weather: Dict[str, Any]
    ) -> Tuple[str, str]:
        rain_probability = float(
            weather.get("maximum_rain_probability_6h", 0.0)
        ) if weather.get("available") else 0.0

        if (
            is_anomaly
            or forecast_ssi >= 80.0
            or avg_ssi >= 85.0
            or (avg_ssi >= 65.0 and rain_probability >= 70.0)
        ):
            return (
                "ALERT",
                "Verify the sensor reading and inspect the site for water "
                "accumulation, leakage or drainage problems. Continue "
                "monitoring and obtain detailed soil testing before major "
                "land-use or construction decisions."
            )

        if (
            forecast_ssi >= 65.0
            or avg_ssi >= 60.0
            or abs(moisture_rate) >= 3.0
            or rain_probability >= 50.0
        ):
            return (
                "WATCH",
                "Continue monitoring the site. Check drainage and observe "
                "whether the relative soil-moisture trend continues."
            )

        return (
            "STABLE",
            "No major anomaly has been detected in the monitored variables. "
            "Continue routine monitoring."
        )

    def _build_gemini_prompt(
        self,
        site_name: str,
        avg_temp: float,
        avg_hum: float,
        avg_ssi: float,
        peak_ssi: float,
        saturation_warning: float,
        cold_wet: float,
        moisture_rate: float,
        priority: float,
        is_anomaly: bool,
        forecast_ssi: float,
        forecast_ready: bool,
        forecast_r2: float,
        status: str,
        weather: Dict[str, Any]
    ) -> str:
        language_name = LANGUAGE_NATIVE_NAMES.get(
            self.language,
            self.language
        )
        if weather.get("available"):
            weather_block = f"""
AREA-LEVEL WEATHER CONTEXT FROM OPEN-METEO:
- Current modelled air temperature: {weather.get("current_temperature")} °C
- Current modelled relative humidity: {weather.get("current_humidity")}%
- Current precipitation: {weather.get("current_precipitation")} mm
- Maximum rain probability in next 6 hours:
  {weather.get("maximum_rain_probability_6h", 0):.1f}%
- Expected precipitation in next 6 hours:
  {weather.get("expected_rainfall_6h", 0):.2f} mm
"""
        else:
            weather_block = """
AREA-LEVEL WEATHER CONTEXT:
- Unavailable. Do not invent weather information.
"""

        forecast_description = (
            f"{forecast_ssi:.1f}% with trend-fit score {forecast_r2:.2f}"
            if forecast_ready
            else "Calibrating; insufficient elapsed history for a reliable forecast"
        )

        return f"""
You are the plain-language reporting layer of SoilSense AI.

Prepare a concise preliminary soil-monitoring report using only the
information supplied below.

LANGUAGE REQUIREMENT:
- Write the complete report in {language_name}.
- Translate all five section headings into {language_name}.
- Keep product names, model names and measurement units unchanged.

SITE:
- Name: {site_name}

ON-SITE SENSOR SUMMARY:
- Relative Soil Moisture Index: {avg_ssi:.1f}%
- Peak Relative Soil Moisture Index: {peak_ssi:.1f}%
- Measured temperature: {avg_temp:.1f} °C
- Measured atmospheric humidity: {avg_hum:.1f}%

LOCAL MACHINE-LEARNING AND MONITORING OUTPUTS:
- Isolation Forest unusual-pattern flag: {is_anomaly}
- Five-minute relative-moisture forecast: {forecast_description}
- Relative moisture change rate: {moisture_rate:.2f}% per minute
- Saturation Warning Indicator: {saturation_warning:.1f}/100
- Cold-Wet Condition Indicator: {cold_wet:.1f}/100
- Monitoring Priority Score: {priority:.1f}/100
- Deterministic monitoring status: {status}

{weather_block}

Write exactly these five short sections:
1. CURRENT CONDITIONS
2. AI PATTERN ANALYSIS
3. SHORT-TERM OUTLOOK
4. RECOMMENDED ACTION
5. LIMITATION

Rules:
- Use plain text, not a markdown table.
- Keep the report below 220 words.
- Do not claim to determine bearing capacity or construction safety.
- Do not confirm liquefaction, frost heave, ground movement or soil stability.
- Do not invent a soil type, sensor, measurement or weather condition.
- Treat weather information as area-level forecast context, not an on-site reading.
- Explain that an anomaly is an unusual combination, not a diagnosis of its cause.
- Clearly call this preliminary monitoring.
""".strip()

    def _build_local_report(
        self,
        site_name: str,
        sample_count: int,
        avg_temp: float,
        avg_hum: float,
        avg_ssi: float,
        peak_ssi: float,
        saturation_warning: float,
        cold_wet: float,
        moisture_rate: float,
        priority: float,
        is_anomaly: bool,
        forecast_ssi: float,
        forecast_ready: bool,
        forecast_r2: float,
        status: str,
        directive: str,
        weather: Dict[str, Any]
    ) -> str:
        if weather.get("available"):
            weather_lines = f"""{self.rt("area_temp")}: {weather.get("current_temperature")} °C
{self.rt("area_humidity")}: {weather.get("current_humidity")} %
{self.rt("rain_probability")}: {weather.get("maximum_rain_probability_6h", 0):.1f} %
{self.rt("expected_rain")}: {weather.get("expected_rainfall_6h", 0):.2f} mm
Source: Open-Meteo"""
        else:
            weather_lines = self.rt("weather_unavailable")

        forecast_line = (
            f"{forecast_ssi:.2f}% (trend-fit: {forecast_r2:.2f})"
            if forecast_ready
            else self.rt("calibrating")
        )
        status_key = status.lower()
        localized_status = self.rt(status_key)
        localized_directive = self.rt(f"{status_key}_action")
        pattern = self.rt("unusual") if is_anomaly else self.rt("normal")

        return f"""================================================================================
                   SOILSENSE AI - {self.rt("report_title")}
================================================================================
{self.rt("mode")}: {self.rt("local_mode")}
{self.rt("site")}: {site_name}
{self.rt("timestamp")}: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
{self.rt("samples")}: {sample_count}
--------------------------------------------------------------------------------

1. {self.rt("sensor_summary")}
--------------------------------------------------------------------------------
{self.rt("soil_moisture")}: {avg_ssi:.2f}% ({self.rt("peak")}: {peak_ssi:.2f}%)
{self.rt("measured_temp")}: {avg_temp:.2f} °C
{self.rt("measured_humidity")}: {avg_hum:.2f} %
{self.rt("change_rate")}: {moisture_rate:.2f} %/min

2. {self.rt("local_outputs")}
--------------------------------------------------------------------------------
{self.rt("isolation_status")}: {pattern}
{self.rt("forecast")}: {forecast_line}
{self.rt("saturation")}: {saturation_warning:.2f} / 100
{self.rt("cold_wet")}: {cold_wet:.2f} / 100
{self.rt("priority")}: {priority:.2f} / 100

3. {self.rt("weather")}
--------------------------------------------------------------------------------
{weather_lines}

4. {self.rt("interpretation")}
--------------------------------------------------------------------------------
{self.rt("status")}: {localized_status}

{localized_directive}

5. {self.rt("limitation")}
--------------------------------------------------------------------------------
{self.rt("limitation_text")}

================================================================================
{self.rt("generated")}
================================================================================
"""

    def generate_report(
        self,
        telemetry_data: List[Dict[str, Any]],
        site_name: str
    ) -> str:
        if not telemetry_data:
            return self.rt("no_data")

        temps = [float(d.get("temperature", 0)) for d in telemetry_data]
        hums = [float(d.get("humidity", 0)) for d in telemetry_data]
        ssis = [float(d.get("ssi", 0)) for d in telemetry_data]

        avg_temp = float(np.mean(temps))
        avg_hum = float(np.mean(hums))
        avg_ssi = float(np.mean(ssis))
        peak_ssi = float(np.max(ssis))

        saturation_warning = self.engine.calculate_swi(avg_ssi, avg_hum)
        cold_wet = self.engine.calculate_cwi(avg_temp, avg_ssi)
        moisture_rate = self.engine.calculate_moisture_change_rate(
            telemetry_data,
            float(self.config.get("refresh_interval_ms", 1000)) / 1000.0
        )

        is_anomaly = self.engine.detect_anomalies(telemetry_data)
        forecast_ssi = self.engine.predict_future_ssi(
            telemetry_data,
            minutes_ahead=5.0
        )
        forecast_ready = self.engine.last_forecast_ready
        forecast_r2 = self.engine.last_forecast_r2

        priority = self.engine.calculate_priority(
            avg_ssi,
            saturation_warning,
            cold_wet,
            is_anomaly
        )

        weather = self.fetch_weather_context()
        status, directive = self._choose_monitoring_status(
            avg_ssi,
            forecast_ssi,
            moisture_rate,
            is_anomaly,
            weather
        )

        prompt = self._build_gemini_prompt(
            site_name,
            avg_temp,
            avg_hum,
            avg_ssi,
            peak_ssi,
            saturation_warning,
            cold_wet,
            moisture_rate,
            priority,
            is_anomaly,
            forecast_ssi,
            forecast_ready,
            forecast_r2,
            status,
            weather
        )

        gemini_text = self.generate_gemini_text(prompt)

        if gemini_text:
            pattern = self.rt("unusual") if is_anomaly else self.rt("normal")
            forecast_line = (
                f"{forecast_ssi:.2f}% (fit: {forecast_r2:.2f})"
                if forecast_ready
                else self.rt("calibrating")
            )
            return f"""================================================================================
                   SOILSENSE AI - {self.rt("report_title")}
================================================================================
{self.rt("mode")}: {self.rt("cloud_mode")}
{self.rt("site")}: {site_name}
{self.rt("timestamp")}: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
{self.rt("samples")}: {len(telemetry_data)}
--------------------------------------------------------------------------------

{self.rt("local_outputs")}
--------------------------------------------------------------------------------
{self.rt("isolation_status")}: {pattern}
{self.rt("forecast")}: {forecast_line}
{self.rt("status")}: {self.rt(status.lower())}
{self.rt("priority")}: {priority:.2f} / 100

{self.rt("cloud_analysis")}
--------------------------------------------------------------------------------
{gemini_text}

--------------------------------------------------------------------------------
{self.rt("limitation")}: {self.rt("limitation_text")}

Source: Open-Meteo (when available)
{self.rt("generated")}
================================================================================
"""

        return self._build_local_report(
            site_name,
            len(telemetry_data),
            avg_temp,
            avg_hum,
            avg_ssi,
            peak_ssi,
            saturation_warning,
            cold_wet,
            moisture_rate,
            priority,
            is_anomaly,
            forecast_ssi,
            forecast_ready,
            forecast_r2,
            status,
            directive,
            weather
        )


# ==========================================
# 3. GRAYSCALE CIRCULAR GAUGE WIDGET
# ==========================================
class CircularGauge(tk.Canvas):
    """Custom Canvas-based Circular Gauge with dynamic grayscale response."""
    def __init__(
        self,
        master,
        size: int = 180,
        bg_color: str = COLOR_CARD,
        label_text: str = "RELATIVE MOISTURE",
        **kwargs
    ):
        super().__init__(master, width=size, height=size, bg=bg_color, highlightthickness=0, **kwargs)
        self.size = size
        self.center = size / 2
        self.label_text = label_text
        self.current_value = 0.0
        self.target_value = 0.0
        self.draw_gauge(0.0)

    def draw_gauge(self, percent: float):
        self.delete("all")
        self.create_arc(15, 15, self.size - 15, self.size - 15, start=-30, extent=240, style=tk.ARC, outline="#252A30", width=12)
        
        # Grayscale color mapping
        color = "#E0E0E0" if percent < 40 else "#9E9E9E" if percent < 70 else "#424242"
        extent_angle = -(percent / 100.0) * 240

        if percent > 0:
            self.create_arc(15, 15, self.size - 15, self.size - 15, start=210, extent=extent_angle, style=tk.ARC, outline=color, width=12)

        self.create_text(self.center, self.center - 10, text=f"{percent:.1f}%", fill=COLOR_TEXT_MAIN, font=("Segoe UI", 22, "bold"))
        self.create_text(
            self.center,
            self.center + 20,
            text=self.label_text,
            fill=COLOR_TEXT_MUTED,
            font=("Segoe UI", 8, "bold")
        )

    def set_value(self, target_percent: float):
        self.target_value = max(0.0, min(100.0, target_percent))
        self._animate()

    def _animate(self):
        diff = self.target_value - self.current_value
        if abs(diff) > 0.5:
            self.current_value += diff * 0.2
            self.draw_gauge(self.current_value)
            self.after(30, self._animate)
        else:
            self.current_value = self.target_value
            self.draw_gauge(self.current_value)


# ==========================================
# 4. MAIN DASHBOARD APPLICATION
# ==========================================
class SoilSenseApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("SoilSense AI - Hybrid Soil Monitoring Dashboard")
        self.geometry("1300x900")
        self.configure(fg_color=COLOR_BG)

        self.config = self.load_config()
        self.title(
            f"SoilSense AI - {ui_text(self.config.get('language', 'English'), 'dashboard_title')}"
        )
        self.matrix_engine = LandSurveyMatrixEngine()
        self.report_gen = AISurveyReportGenerator(
            LandSurveyMatrixEngine(),
            self.config
        )

        self.data_history: List[Dict[str, Any]] = []
        self.max_history = 300
        self.is_connected = False
        self.last_latency = 0.0
        self.csv_file = f"soilsense_monitoring_log_{int(time.time())}.csv"
        self.weather_refresh_job = None
        self.weather_refresh_in_progress = False
        self.location_marker = None
        self.location_lookup_in_progress = False
        self.dashboard_ready = False

        self.notified_disconnect = False
        self.init_csv()

        # Setup blurred background canvas
        self.bg_image_raw = None
        self.bg_photo = None
        self.setup_blurred_background()

        self.show_splash()

    def t(self, key: str) -> str:
        return ui_text(str(self.config.get("language", "English")), key)

    def setup_blurred_background(self):
        """Creates or updates a grayscale blurred background using Pillow."""
        self.bg_canvas = tk.Canvas(self, highlightthickness=0)
        self.bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)

        bg_path = bundled_resource_path("background.jpg")
        if os.path.exists(bg_path):
            img = Image.open(bg_path)
        else:
            img = Image.new("RGB", (1920, 1080), color=(30, 35, 45))

        img = img.convert("L").convert("RGB")
        enhancer = ImageEnhance.Brightness(img)
        img = enhancer.enhance(0.35)
        self.bg_image_raw = img.filter(ImageFilter.GaussianBlur(radius=25))

        self.bind("<Configure>", self.on_resize)

    def on_resize(self, event):
        if event.widget == self:
            w, h = event.width, event.height
            if w > 10 and h > 10:
                resized = self.bg_image_raw.resize((w, h), Image.Resampling.LANCZOS)
                self.bg_photo = ImageTk.PhotoImage(resized)
                self.bg_canvas.delete("all")
                self.bg_canvas.create_image(0, 0, image=self.bg_photo, anchor="nw")

    def load_config(self) -> Dict[str, Any]:
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    return {**DEFAULT_CONFIG, **json.load(f)}
            except Exception:
                pass
        return DEFAULT_CONFIG.copy()

    def save_config(self):
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump(self.config, f, indent=4)
        except Exception as e:
            print(f"Error saving config: {e}")

    def init_csv(self):
        if not os.path.exists(self.csv_file):
            with open(self.csv_file, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "Timestamp",
                    "Temp_C",
                    "Humidity_Pct",
                    "Raw_Soil",
                    "Relative_Moisture_Index_Pct",
                    "Saturation_Warning_Indicator",
                    "Cold_Wet_Indicator",
                    "Moisture_Change_Rate_Pct_Min",
                    "Monitoring_Priority_Score",
                    "Anomaly_Flag"
                ])

    def show_splash(self):
        self.splash_frame = ctk.CTkFrame(self, fg_color=COLOR_BG)
        self.splash_frame.pack(fill="both", expand=True)

        ctk.CTkLabel(self.splash_frame, text="SOILSENSE AI", font=("Segoe UI", 42, "bold"), text_color=COLOR_ACCENT).pack(expand=True)
        ctk.CTkLabel(
            self.splash_frame,
            text=self.t("initializing"),
            font=("Segoe UI", 14),
            text_color=COLOR_TEXT_MUTED
        ).pack(pady=(0, 100))

        self.after(1800, self.build_dashboard)

    def build_dashboard(self):
        self.splash_frame.destroy()
        self._build_dashboard_widgets()

        self.polling_thread = threading.Thread(
            target=self.poll_esp32,
            daemon=True
        )
        self.polling_thread.start()

        self.dashboard_ready = True
        self.update_ui_loop()
        self.after(300, self.refresh_weather_panel)

    def _build_dashboard_widgets(self):
        self.build_header()

        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(fill="both", expand=True, padx=20, pady=10)

        self.left_column = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.left_column.pack(side="left", fill="both", expand=False, padx=(0, 10))

        self.build_live_cards(self.left_column)
        self.build_matrices_panel(self.left_column)

        self.right_column = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.right_column.pack(side="right", fill="both", expand=True)

        self.build_weather_panel(self.right_column)
        self.build_tab_view(self.right_column)
        self.build_status_bar()

    def rebuild_dashboard_for_language(self):
        """Recreates every visible widget immediately in the selected language."""
        if not self.dashboard_ready:
            return

        if self.weather_refresh_job is not None:
            try:
                self.after_cancel(self.weather_refresh_job)
            except Exception:
                pass
            self.weather_refresh_job = None

        for widget_name in ("header_frame", "main_container", "status_bar"):
            widget = getattr(self, widget_name, None)
            if widget is not None:
                try:
                    widget.destroy()
                except Exception:
                    pass

        self.title(
            f"SoilSense AI - {self.t('dashboard_title')}"
        )
        self.location_marker = None
        self.location_lookup_in_progress = False
        self.weather_refresh_in_progress = False
        self._build_dashboard_widgets()
        self.tabview.set(self.t("settings"))
        self.after(100, self.refresh_weather_panel)

    def build_header(self):
        self.header_frame = ctk.CTkFrame(self, fg_color=COLOR_CARD, corner_radius=12, border_color=COLOR_CARD_BORDER, border_width=1)
        self.header_frame.pack(fill="x", padx=20, pady=(15, 5))

        ctk.CTkLabel(
            self.header_frame,
            text=self.t("dashboard_title"),
            font=("Segoe UI", 22, "bold"),
            text_color=COLOR_ACCENT
        ).pack(side="left", padx=20, pady=15)
        self.clock_label = ctk.CTkLabel(self.header_frame, text="--:--:--", font=("Segoe UI", 14), text_color=COLOR_TEXT_MAIN)
        self.clock_label.pack(side="right", padx=20)

        self.status_indicator = ctk.CTkLabel(
            self.header_frame,
            text=f"● {self.t('disconnected')}",
            font=("Segoe UI", 12, "bold"),
            text_color=COLOR_TEXT_MUTED
        )
        self.status_indicator.pack(side="right", padx=15)

    def build_live_cards(self, parent):
        cards_frame = ctk.CTkFrame(parent, fg_color="transparent")
        cards_frame.pack(fill="x", pady=(0, 10))

        # Temperature Card
        temp_card = ctk.CTkFrame(cards_frame, fg_color=COLOR_CARD, width=170, height=120, corner_radius=12, border_color=COLOR_CARD_BORDER, border_width=1)
        temp_card.pack(side="left", padx=(0, 5))
        temp_card.pack_propagate(False)
        ctk.CTkLabel(temp_card, text=self.t("surface_temp"), font=("Segoe UI", 10, "bold"), text_color=COLOR_TEXT_MUTED).pack(anchor="w", padx=12, pady=(12, 0))
        self.temp_val_label = ctk.CTkLabel(temp_card, text="-- °C", font=("Segoe UI", 24, "bold"), text_color=COLOR_TEXT_MAIN)
        self.temp_val_label.pack(expand=True)

        # Humidity Card
        hum_card = ctk.CTkFrame(cards_frame, fg_color=COLOR_CARD, width=170, height=120, corner_radius=12, border_color=COLOR_CARD_BORDER, border_width=1)
        hum_card.pack(side="left", padx=(5, 0))
        hum_card.pack_propagate(False)
        ctk.CTkLabel(hum_card, text=self.t("atmos_humidity"), font=("Segoe UI", 10, "bold"), text_color=COLOR_TEXT_MUTED).pack(anchor="w", padx=12, pady=(12, 0))
        self.hum_val_label = ctk.CTkLabel(hum_card, text="-- %", font=("Segoe UI", 24, "bold"), text_color=COLOR_TEXT_MAIN)
        self.hum_val_label.pack(expand=True)

        # Gauge Display Container
        gauge_card = ctk.CTkFrame(parent, fg_color=COLOR_CARD, corner_radius=12, border_color=COLOR_CARD_BORDER, border_width=1)
        gauge_card.pack(fill="x", pady=10)
        ctk.CTkLabel(
            gauge_card,
            text=self.t("soil_moisture_index"),
            font=("Segoe UI", 11, "bold"),
            text_color=COLOR_TEXT_MUTED
        ).pack(anchor="w", padx=15, pady=(12, 0))
        self.gauge = CircularGauge(
            gauge_card,
            size=180,
            bg_color=COLOR_CARD,
            label_text=self.t("relative_moisture")
        )
        self.gauge.pack(pady=5)

    def build_matrices_panel(self, parent):
        panel = ctk.CTkFrame(parent, fg_color=COLOR_CARD, corner_radius=12, border_color=COLOR_CARD_BORDER, border_width=1)
        panel.pack(fill="both", expand=True, pady=(5, 0))

        ctk.CTkLabel(
            panel,
            text=self.t("monitoring_indicators"),
            font=("Segoe UI", 11, "bold"),
            text_color=COLOR_ACCENT
        ).pack(anchor="w", padx=15, pady=(12, 8))

        self.lbl_matrix_swi = ctk.CTkLabel(
            panel,
            text=f"1. {self.t('saturation_warning')}: -- / 100",
            font=("Segoe UI", 12),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_matrix_swi.pack(anchor="w", padx=15, pady=4)

        self.lbl_matrix_cwi = ctk.CTkLabel(
            panel,
            text=f"2. {self.t('cold_wet_condition')}: -- / 100",
            font=("Segoe UI", 12),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_matrix_cwi.pack(anchor="w", padx=15, pady=4)

        self.lbl_matrix_rate = ctk.CTkLabel(
            panel,
            text=f"3. {self.t('moisture_change_rate')}: -- %/min",
            font=("Segoe UI", 12),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_matrix_rate.pack(anchor="w", padx=15, pady=4)

        self.lbl_matrix_ml_anomaly = ctk.CTkLabel(
            panel,
            text=f"4. {self.t('ai_anomaly')}: {self.t('calibrating')}",
            font=("Segoe UI", 12),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_matrix_ml_anomaly.pack(anchor="w", padx=15, pady=4)

        self.lbl_matrix_forecast = ctk.CTkLabel(
            panel,
            text=f"5. {self.t('five_min_forecast')}: {self.t('calibrating')}",
            font=("Segoe UI", 12),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_matrix_forecast.pack(anchor="w", padx=15, pady=4)

        self.lbl_matrix_priority = ctk.CTkLabel(
            panel,
            text=f"6. {self.t('monitoring_priority')}: -- / 100",
            font=("Segoe UI", 14, "bold"),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_matrix_priority.pack(anchor="w", padx=15, pady=(8, 12))

    def build_weather_panel(self, parent):
        """Persistent area-weather and cloud-readiness panel."""
        panel = ctk.CTkFrame(
            parent,
            fg_color=COLOR_CARD,
            corner_radius=12,
            border_color=COLOR_CARD_BORDER,
            border_width=1
        )
        panel.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            panel,
            text=self.t("area_weather"),
            font=("Segoe UI", 11, "bold"),
            text_color=COLOR_ACCENT
        ).pack(side="left", padx=(15, 18), pady=12)

        self.lbl_weather_temp = ctk.CTkLabel(
            panel,
            text=f"{self.t('temp')}: -- °C",
            font=("Segoe UI", 11, "bold"),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_weather_temp.pack(side="left", padx=10)

        self.lbl_weather_humidity = ctk.CTkLabel(
            panel,
            text=f"{self.t('humidity')}: -- %",
            font=("Segoe UI", 11, "bold"),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_weather_humidity.pack(side="left", padx=10)

        self.lbl_weather_rain = ctk.CTkLabel(
            panel,
            text=f"{self.t('rain_6h')}: --",
            font=("Segoe UI", 11, "bold"),
            text_color=COLOR_TEXT_MAIN
        )
        self.lbl_weather_rain.pack(side="left", padx=10)

        self.lbl_gemini_status = ctk.CTkLabel(
            panel,
            text=f"{self.t('gemini')}: {self.t('checking')}",
            font=("Segoe UI", 11, "bold"),
            text_color=COLOR_TEXT_MUTED
        )
        self.lbl_gemini_status.pack(side="left", padx=10)

        self.btn_refresh_weather = ctk.CTkButton(
            panel,
            text=self.t("refresh"),
            width=72,
            height=28,
            fg_color="#333842",
            hover_color="#454B57",
            text_color=COLOR_TEXT_MAIN,
            command=self.refresh_weather_panel
        )
        self.btn_refresh_weather.pack(side="right", padx=12, pady=8)

    @staticmethod
    def _format_weather_number(
        value: Any,
        decimals: int = 1
    ) -> str:
        try:
            return f"{float(value):.{decimals}f}"
        except (TypeError, ValueError):
            return "--"

    def refresh_weather_panel(self):
        """Fetches weather in a worker thread so the dashboard stays responsive."""
        if self.weather_refresh_in_progress:
            return

        self.weather_refresh_in_progress = True
        self.btn_refresh_weather.configure(
            text=f"{self.t('updating')}...",
            state="disabled"
        )
        self.lbl_weather_temp.configure(
            text=f"{self.t('temp')}: -- °C",
            text_color=COLOR_TEXT_MUTED
        )
        self.lbl_weather_humidity.configure(
            text=f"{self.t('humidity')}: -- %",
            text_color=COLOR_TEXT_MUTED
        )
        self.lbl_weather_rain.configure(
            text=f"{self.t('rain_6h')}: {self.t('updating')}",
            text_color=COLOR_TEXT_MUTED
        )

        key_ready = bool(os.getenv("GEMINI_API_KEY", "").strip())
        self.lbl_gemini_status.configure(
            text=(
                f"{self.t('gemini')}: {self.t('key_ready')}"
                if key_ready
                else f"{self.t('gemini')}: {self.t('key_missing')}"
            ),
            text_color=COLOR_GREEN if key_ready else COLOR_ORANGE
        )

        def worker():
            weather = self.report_gen.fetch_weather_context()
            self.after(
                0,
                lambda: self._apply_weather_panel_update(
                    weather,
                    key_ready
                )
            )

        threading.Thread(target=worker, daemon=True).start()

    def _apply_weather_panel_update(
        self,
        weather: Dict[str, Any],
        key_ready: bool
    ):
        if weather.get("available"):
            temperature = self._format_weather_number(
                weather.get("current_temperature")
            )
            humidity = self._format_weather_number(
                weather.get("current_humidity"),
                decimals=0
            )
            rain_probability = self._format_weather_number(
                weather.get("maximum_rain_probability_6h"),
                decimals=0
            )
            expected_rain = self._format_weather_number(
                weather.get("expected_rainfall_6h")
            )

            self.lbl_weather_temp.configure(
                text=f"{self.t('temp')}: {temperature} °C",
                text_color=COLOR_TEXT_MAIN
            )
            self.lbl_weather_humidity.configure(
                text=f"{self.t('humidity')}: {humidity} %",
                text_color=COLOR_TEXT_MAIN
            )
            self.lbl_weather_rain.configure(
                text=f"{self.t('rain_6h')}: {rain_probability}% / {expected_rain} mm",
                text_color=(
                    COLOR_ORANGE
                    if float(weather.get(
                        "maximum_rain_probability_6h", 0
                    )) >= 50.0
                    else COLOR_TEXT_MAIN
                )
            )
        else:
            self.lbl_weather_temp.configure(
                text=f"{self.t('temp')}: {self.t('offline')}",
                text_color=COLOR_TEXT_MUTED
            )
            self.lbl_weather_humidity.configure(
                text=f"{self.t('humidity')}: {self.t('offline')}",
                text_color=COLOR_TEXT_MUTED
            )
            self.lbl_weather_rain.configure(
                text=f"{self.t('rain_6h')}: {self.t('unavailable')}",
                text_color=COLOR_TEXT_MUTED
            )

        self.lbl_gemini_status.configure(
            text=(
                f"{self.t('gemini')}: {self.t('key_ready')}"
                if key_ready
                else f"{self.t('gemini')}: {self.t('key_missing')}"
            ),
            text_color=COLOR_GREEN if key_ready else COLOR_ORANGE
        )
        self.btn_refresh_weather.configure(
            text=self.t("refresh"),
            state="normal"
        )
        self.weather_refresh_in_progress = False

        if self.weather_refresh_job is not None:
            try:
                self.after_cancel(self.weather_refresh_job)
            except Exception:
                pass

        self.weather_refresh_job = self.after(
            600_000,
            self.refresh_weather_panel
        )

    def build_tab_view(self, parent):
        self.tabview = ctk.CTkTabview(parent, fg_color=COLOR_CARD, segmented_button_selected_color=COLOR_CARD_BORDER, corner_radius=12)
        self.tabview.pack(fill="both", expand=True)

        self.tab_graph = self.tabview.add(self.t("live_plot"))
        self.tab_report = self.tabview.add(self.t("report_generator"))
        self.tab_settings = self.tabview.add(self.t("settings"))

        # Graph Setup (Grayscale Plotting)
        self.fig = Figure(figsize=(6, 4), facecolor=COLOR_CARD)
        self.ax = self.fig.add_subplot(111)
        self.ax.set_facecolor(COLOR_CARD)
        self.ax.tick_params(colors=COLOR_TEXT_MUTED, labelsize=9)
        for spine in self.ax.spines.values():
            spine.set_color(COLOR_CARD_BORDER)

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab_graph)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        # Build Tab Content
        self.build_report_tab(self.tab_report)
        self.build_settings_tab(self.tab_settings)

    def build_report_tab(self, parent):
        container = ctk.CTkFrame(parent, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=15, pady=15)

        btn_box = ctk.CTkFrame(container, fg_color="transparent")
        btn_box.pack(fill="x", pady=(0, 10))

        self.btn_generate_report = ctk.CTkButton(
            btn_box,
            text=self.t("generate_report"),
            fg_color="#333842",
            hover_color="#454B57",
            text_color=COLOR_TEXT_MAIN,
            command=self.action_generate_report
        )
        self.btn_generate_report.pack(side="left", padx=(0, 10))
        ctk.CTkButton(btn_box, text=self.t("export_report"), fg_color="#23272F", hover_color="#333842", text_color=COLOR_TEXT_MAIN, command=self.action_export_report).pack(side="left")

        self.txt_report_view = ctk.CTkTextbox(container, fg_color=COLOR_BG, text_color=COLOR_TEXT_MAIN, font=("Segoe UI", 12))
        self.txt_report_view.pack(fill="both", expand=True)
        self.txt_report_view.insert(
            "1.0",
            self.t("report_intro")
        )

    def build_settings_tab(self, parent):
        container = ctk.CTkScrollableFrame(
            parent,
            fg_color="transparent"
        )
        container.pack(fill="both", expand=True, padx=12, pady=12)
        container.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            container,
            text=self.t("language"),
            font=("Segoe UI", 12, "bold"),
            text_color=COLOR_ACCENT
        ).grid(row=0, column=0, sticky="w", pady=(4, 14))
        self.language_var = tk.StringVar(
            value=LANGUAGE_NATIVE_NAMES.get(
                str(self.config.get("language", "English")),
                "English"
            )
        )
        self.language_menu = ctk.CTkOptionMenu(
            container,
            values=list(LANGUAGE_NATIVE_NAMES.values()),
            variable=self.language_var,
            command=self.action_language_change,
            width=360,
            fg_color="#333842",
            button_color="#454B57",
            button_hover_color="#555C69",
            text_color=COLOR_TEXT_MAIN
        )
        self.language_menu.grid(
            row=0,
            column=1,
            sticky="ew",
            pady=(4, 14)
        )

        ctk.CTkLabel(container, text=self.t("site_name")).grid(row=1, column=0, sticky="w", pady=10)
        self.entry_site = ctk.CTkEntry(container, width=360)
        self.entry_site.insert(0, self.config["site_name"])
        self.entry_site.grid(row=1, column=1, sticky="ew", pady=10)

        ctk.CTkLabel(container, text=self.t("esp32_url")).grid(row=2, column=0, sticky="w", pady=10)
        self.entry_ip = ctk.CTkEntry(container, width=360)
        self.entry_ip.insert(0, self.config["esp32_ip"])
        self.entry_ip.grid(row=2, column=1, sticky="ew", pady=10)

        ctk.CTkLabel(container, text=self.t("dry_calibration")).grid(row=3, column=0, sticky="w", pady=10)
        self.entry_dry = ctk.CTkEntry(container, width=360)
        self.entry_dry.insert(0, str(self.config["dry_calibration"]))
        self.entry_dry.grid(row=3, column=1, sticky="ew", pady=10)

        ctk.CTkLabel(container, text=self.t("wet_calibration")).grid(row=4, column=0, sticky="w", pady=10)
        self.entry_wet = ctk.CTkEntry(container, width=360)
        self.entry_wet.insert(0, str(self.config["wet_calibration"]))
        self.entry_wet.grid(row=4, column=1, sticky="ew", pady=10)

        ctk.CTkLabel(container, text=self.t("latitude")).grid(row=5, column=0, sticky="w", pady=10)
        self.entry_latitude = ctk.CTkEntry(container, width=360)
        self.entry_latitude.insert(0, str(self.config["latitude"]))
        self.entry_latitude.grid(row=5, column=1, sticky="ew", pady=10)

        ctk.CTkLabel(container, text=self.t("longitude")).grid(row=6, column=0, sticky="w", pady=10)
        self.entry_longitude = ctk.CTkEntry(container, width=360)
        self.entry_longitude.insert(0, str(self.config["longitude"]))
        self.entry_longitude.grid(row=6, column=1, sticky="ew", pady=10)

        ctk.CTkLabel(
            container,
            text=self.t("find_site"),
            font=("Segoe UI", 12, "bold"),
            text_color=COLOR_ACCENT
        ).grid(row=7, column=0, sticky="nw", pady=(12, 8))

        location_tools = ctk.CTkFrame(
            container,
            fg_color="transparent"
        )
        location_tools.grid(row=7, column=1, sticky="ew", pady=(12, 8))
        location_tools.grid_columnconfigure(0, weight=1)

        self.entry_location_search = ctk.CTkEntry(
            location_tools,
            placeholder_text=self.t("search_placeholder")
        )
        self.entry_location_search.grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(0, 8)
        )
        self.entry_location_search.bind(
            "<Return>",
            lambda _event: self.search_site_location()
        )

        self.btn_search_location = ctk.CTkButton(
            location_tools,
            text=self.t("search_place"),
            fg_color="#333842",
            hover_color="#454B57",
            text_color=COLOR_TEXT_MAIN,
            command=self.search_site_location
        )
        self.btn_search_location.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=(0, 5)
        )

        self.btn_detect_location = ctk.CTkButton(
            location_tools,
            text=self.t("detect_location"),
            fg_color="#23272F",
            hover_color="#333842",
            text_color=COLOR_TEXT_MAIN,
            command=self.detect_approximate_location
        )
        self.btn_detect_location.grid(
            row=1,
            column=1,
            sticky="ew",
            padx=(5, 0)
        )

        self.lbl_location_status = ctk.CTkLabel(
            container,
            text=self.t("location_help"),
            font=("Segoe UI", 10),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=650
        )
        self.lbl_location_status.grid(
            row=8,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(0, 8)
        )

        map_frame = ctk.CTkFrame(
            container,
            fg_color=COLOR_BG,
            corner_radius=8,
            border_color=COLOR_CARD_BORDER,
            border_width=1
        )
        map_frame.grid(
            row=9,
            column=0,
            columnspan=2,
            sticky="nsew",
            pady=(0, 12)
        )

        if tkintermapview is not None:
            self.map_widget = tkintermapview.TkinterMapView(
                map_frame,
                width=780,
                height=300,
                corner_radius=8
            )
            self.map_widget.pack(fill="both", expand=True, padx=2, pady=2)
            latitude = float(self.config["latitude"])
            longitude = float(self.config["longitude"])
            self.map_widget.set_position(latitude, longitude)
            self.map_widget.set_zoom(12)
            self.location_marker = self.map_widget.set_marker(
                latitude,
                longitude,
                text=self.config.get("site_name", self.t("monitoring_site"))
            )
            self.map_widget.add_left_click_map_command(
                self.on_map_location_click
            )
        else:
            self.map_widget = None
            ctk.CTkLabel(
                map_frame,
                text=(
                    self.t("map_optional")
                ),
                font=("Consolas", 12),
                text_color=COLOR_TEXT_MUTED,
                justify="center"
            ).pack(fill="both", expand=True, padx=20, pady=35)

        ctk.CTkLabel(container, text=self.t("gemini_model")).grid(row=10, column=0, sticky="w", pady=10)
        self.entry_gemini_model = ctk.CTkEntry(container, width=360)
        self.entry_gemini_model.insert(0, str(self.config["gemini_model"]))
        self.entry_gemini_model.grid(row=10, column=1, sticky="ew", pady=10)

        ctk.CTkButton(
            container,
            text=self.t("save_settings"),
            fg_color="#333842",
            hover_color="#454B57",
            text_color=COLOR_TEXT_MAIN,
            command=self.action_save_settings
        ).grid(row=11, column=0, columnspan=2, pady=20)

        ctk.CTkButton(
            container,
            text=self.t("export_csv"),
            fg_color="#23272F",
            hover_color="#333842",
            text_color=COLOR_TEXT_MAIN,
            command=self.action_export_csv
        ).grid(row=12, column=0, columnspan=2, pady=5)

    def _set_location_fields(
        self,
        latitude: float,
        longitude: float,
        label: str,
        center_map: bool = True
    ):
        """Updates coordinate entries and the optional embedded map marker."""
        latitude = max(-90.0, min(90.0, float(latitude)))
        longitude = max(-180.0, min(180.0, float(longitude)))

        self.entry_latitude.delete(0, "end")
        self.entry_latitude.insert(0, f"{latitude:.6f}")
        self.entry_longitude.delete(0, "end")
        self.entry_longitude.insert(0, f"{longitude:.6f}")
        self.lbl_location_status.configure(
            text=(
                f"{label}  •  {latitude:.6f}, {longitude:.6f}  •  "
                f"{self.t('save_for_weather')}"
            ),
            text_color=COLOR_GREEN
        )

        if self.map_widget is not None:
            if center_map:
                self.map_widget.set_position(latitude, longitude)
                self.map_widget.set_zoom(13)
            if self.location_marker is not None:
                try:
                    self.location_marker.delete()
                except Exception:
                    pass
            marker_text = (
                self.entry_site.get().strip()
                or label
                or self.t("monitoring_site")
            )
            self.location_marker = self.map_widget.set_marker(
                latitude,
                longitude,
                text=marker_text
            )

    def on_map_location_click(self, coordinates):
        """Uses a left-clicked OpenStreetMap point as the monitoring site."""
        if not coordinates or len(coordinates) < 2:
            return
        self._set_location_fields(
            coordinates[0],
            coordinates[1],
            self.t("map_selected"),
            center_map=False
        )

    def _set_location_lookup_state(self, active: bool, status: str):
        self.location_lookup_in_progress = active
        button_state = "disabled" if active else "normal"
        self.btn_search_location.configure(state=button_state)
        self.btn_detect_location.configure(state=button_state)
        self.lbl_location_status.configure(
            text=status,
            text_color=COLOR_TEXT_MUTED if active else COLOR_ORANGE
        )

    def search_site_location(self):
        """Finds a named place using Open-Meteo's free geocoding endpoint."""
        if self.location_lookup_in_progress:
            return
        query = self.entry_location_search.get().strip()
        if len(query) < 2:
            self.lbl_location_status.configure(
                text=self.t("enter_place"),
                text_color=COLOR_ORANGE
            )
            return

        self._set_location_lookup_state(
            True,
            self.t("searching_for").format(query=query)
        )

        def worker():
            try:
                response = requests.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={
                        "name": query,
                        "count": 1,
                        "language": LANGUAGE_API_CODES.get(
                            str(self.config.get("language", "English")),
                            "en"
                        ),
                        "format": "json"
                    },
                    timeout=8
                )
                response.raise_for_status()
                results = response.json().get("results") or []
                if not results:
                    raise ValueError(self.t("no_place"))
                place = results[0]
                parts = [
                    place.get("name"),
                    place.get("admin1"),
                    place.get("country")
                ]
                label = ", ".join(str(part) for part in parts if part)
                self.after(
                    0,
                    lambda: self._finish_location_lookup(
                        place["latitude"],
                        place["longitude"],
                        self.t("place_found").format(label=label)
                    )
                )
            except Exception:
                message = self.t("search_failed")
                self.after(
                    0,
                    lambda msg=message: self._fail_location_lookup(msg)
                )

        threading.Thread(target=worker, daemon=True).start()

    def detect_approximate_location(self):
        """
        Estimates the laptop's city-level location from its public IP.
        This is not GPS and may be inaccurate on VPNs or mobile networks.
        """
        if self.location_lookup_in_progress:
            return
        self._set_location_lookup_state(
            True,
            self.t("detecting_location")
        )

        def worker():
            try:
                response = requests.get("https://ipwho.is/", timeout=8)
                response.raise_for_status()
                data = response.json()
                if not data.get("success", False):
                    raise ValueError(self.t("detection_failed"))
                parts = [
                    data.get("city"),
                    data.get("region"),
                    data.get("country")
                ]
                label = ", ".join(str(part) for part in parts if part)
                self.after(
                    0,
                    lambda: self._finish_location_lookup(
                        data["latitude"],
                        data["longitude"],
                        self.t("approximate_location").format(label=label)
                    )
                )
            except Exception:
                message = self.t("detection_failed")
                self.after(
                    0,
                    lambda msg=message: self._fail_location_lookup(msg)
                )

        threading.Thread(target=worker, daemon=True).start()

    def _finish_location_lookup(
        self,
        latitude: float,
        longitude: float,
        label: str
    ):
        self.location_lookup_in_progress = False
        self.btn_search_location.configure(state="normal")
        self.btn_detect_location.configure(state="normal")
        self._set_location_fields(latitude, longitude, label)

    def _fail_location_lookup(self, message: str):
        self.location_lookup_in_progress = False
        self.btn_search_location.configure(state="normal")
        self.btn_detect_location.configure(state="normal")
        self.lbl_location_status.configure(
            text=self.t("location_unavailable").format(message=message),
            text_color=COLOR_ORANGE
        )

    def build_status_bar(self):
        self.status_bar = ctk.CTkFrame(
            self,
            fg_color=COLOR_CARD,
            height=35,
            corner_radius=0
        )
        self.status_bar.pack(fill="x", side="bottom")

        self.lbl_last_update = ctk.CTkLabel(
            self.status_bar,
            text=f"{self.t('last_update')}: {self.t('never')}",
            font=("Segoe UI", 10),
            text_color=COLOR_TEXT_MUTED
        )
        self.lbl_last_update.pack(side="left", padx=15)

        self.lbl_latency = ctk.CTkLabel(
            self.status_bar,
            text=f"{self.t('latency')}: -- ms",
            font=("Segoe UI", 10),
            text_color=COLOR_TEXT_MUTED
        )
        self.lbl_latency.pack(side="left", padx=15)

        self.lbl_firmware = ctk.CTkLabel(
            self.status_bar,
            text=f"{self.t('firmware')}: v1.0.0",
            font=("Segoe UI", 10),
            text_color=COLOR_TEXT_MUTED
        )
        self.lbl_firmware.pack(side="right", padx=15)

    # --------------------------------------
    # ASYNC TELEMETRY WORKER
    # --------------------------------------
    def poll_esp32(self):
        while True:
            start_time = time.time()
            try:
                response = requests.get(self.config["esp32_ip"], timeout=2.0)
                latency = (time.time() - start_time) * 1000.0
                
                if response.status_code == 200:
                    data = response.json()
                    self.is_connected = True
                    self.last_latency = latency
                    self.process_telemetry(data)
                else:
                    self.is_connected = False
            except Exception:
                self.is_connected = False

            sleep_duration = self.config.get("refresh_interval_ms", 1000) / 1000.0
            time.sleep(max(0.2, sleep_duration))

    def process_telemetry(self, data: Dict[str, Any]):
        try:
            data = dict(data)
            raw_soil = float(data.get("soil", 0))
            temp = float(data.get("temperature", 0))
            hum = float(data.get("humidity", 0))
            dry = float(self.config["dry_calibration"])
            wet = float(self.config["wet_calibration"])
        except (TypeError, ValueError):
            print("Telemetry ignored: sensor fields must be numeric.")
            return

        ssi = self.matrix_engine.calculate_ssi(raw_soil, dry, wet)
        data["ssi"] = ssi
        data["temperature"] = temp
        data["humidity"] = hum
        data["timestamp"] = time.time()

        saturation_warning = self.matrix_engine.calculate_swi(ssi, hum)
        cold_wet = self.matrix_engine.calculate_cwi(temp, ssi)

        provisional_history = self.data_history + [data]
        moisture_rate = self.matrix_engine.calculate_moisture_change_rate(
            provisional_history,
            float(self.config.get("refresh_interval_ms", 1000)) / 1000.0
        )

        data["saturation_warning"] = saturation_warning
        data["cold_wet"] = cold_wet
        data["moisture_rate"] = moisture_rate

        self.data_history.append(data)
        if len(self.data_history) > self.max_history:
            self.data_history.pop(0)

        is_anomaly = self.matrix_engine.detect_anomalies(self.data_history)
        data["is_anomaly"] = is_anomaly
        priority = self.matrix_engine.calculate_priority(
            ssi,
            saturation_warning,
            cold_wet,
            is_anomaly
        )
        data["priority"] = priority

        try:
            with open(self.csv_file, "a", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    temp,
                    hum,
                    raw_soil,
                    f"{ssi:.2f}",
                    f"{saturation_warning:.2f}",
                    f"{cold_wet:.2f}",
                    f"{moisture_rate:.2f}",
                    f"{priority:.2f}",
                    is_anomaly
                ])
        except Exception as e:
            print(f"CSV Logging Error: {e}")

    # --------------------------------------
    # UI LOOP REFRESH
    # --------------------------------------
    def update_ui_loop(self):
        self.clock_label.configure(text=datetime.now().strftime("%H:%M:%S"))

        if self.is_connected:
            self.status_indicator.configure(
                text=f"● {self.t('online')}",
                text_color=COLOR_TEXT_MAIN
            )
            self.notified_disconnect = False
        else:
            self.status_indicator.configure(
                text=f"● {self.t('disconnected')}",
                text_color=COLOR_TEXT_MUTED
            )
            if not self.notified_disconnect:
                self.notified_disconnect = True
                messagebox.showwarning(
                    self.t("connection_title"),
                    self.t("connection_message")
                )

        if self.data_history:
            latest = self.data_history[-1]
            
            temp = latest.get("temperature", -999)
            hum = latest.get("humidity", -999)
            ssi = latest.get("ssi", 0.0)

            self.temp_val_label.configure(text=f"{temp:.1f} °C" if temp != -999 else "ERR")
            self.hum_val_label.configure(text=f"{hum:.1f} %" if hum != -999 else "ERR")
            self.gauge.set_value(ssi)

            saturation_warning = latest.get("saturation_warning", 0.0)
            cold_wet = latest.get("cold_wet", 0.0)
            moisture_rate = latest.get("moisture_rate", 0.0)
            priority = latest.get("priority", 0.0)
            is_anomaly = latest.get("is_anomaly", False)

            self.lbl_matrix_swi.configure(
                text=f"1. {self.t('saturation_warning')}: {saturation_warning:.1f} / 100"
            )
            self.lbl_matrix_cwi.configure(
                text=f"2. {self.t('cold_wet_condition')}: {cold_wet:.1f} / 100"
            )
            self.lbl_matrix_rate.configure(
                text=f"3. {self.t('moisture_change_rate')}: {moisture_rate:.2f} %/min"
            )

            if len(self.data_history) < 21:
                anomaly_str = (
                    f"{self.t('calibrating')} "
                    f"({len(self.data_history)}/21)"
                )
                anomaly_color = COLOR_TEXT_MUTED
            elif is_anomaly:
                anomaly_str = self.t("unusual_pattern")
                anomaly_color = COLOR_RED
            else:
                anomaly_str = self.t("normal_pattern")
                anomaly_color = COLOR_GREEN

            self.lbl_matrix_ml_anomaly.configure(
                text=f"4. {self.t('ai_anomaly')}: {anomaly_str}",
                text_color=anomaly_color
            )

            forecast = self.matrix_engine.predict_future_ssi(
                self.data_history,
                minutes_ahead=5.0
            )
            if self.matrix_engine.last_forecast_ready:
                slope = self.matrix_engine.last_forecast_slope
                if slope > 0.5:
                    direction = self.t("rising")
                elif slope < -0.5:
                    direction = self.t("falling")
                else:
                    direction = self.t("stable")
                forecast_text = f"{forecast:.1f}% ({direction})"
            else:
                forecast_text = self.t("calibrating")

            self.lbl_matrix_forecast.configure(
                text=f"5. {self.t('five_min_forecast')}: {forecast_text}"
            )

            priority_color = (
                COLOR_GREEN if priority < 45.0
                else COLOR_ORANGE if priority < 70.0
                else COLOR_RED
            )
            self.lbl_matrix_priority.configure(
                text=f"6. {self.t('monitoring_priority')}: {priority:.1f} / 100",
                text_color=priority_color
            )

            self.lbl_last_update.configure(
                text=f"{self.t('last_update')}: {datetime.now().strftime('%H:%M:%S')}"
            )
            self.lbl_latency.configure(
                text=f"{self.t('latency')}: {self.last_latency:.1f} ms"
            )

            self.update_graph()

        self.after(1000, self.update_ui_loop)

    def update_graph(self):
        if not self.data_history:
            return

        self.ax.clear()
        self.ax.set_facecolor(COLOR_CARD)
        
        times = list(range(len(self.data_history)))
        ssis = [d.get("ssi", 0) for d in self.data_history]
        warnings = [
            d.get("saturation_warning", 0)
            for d in self.data_history
        ]
        priorities = [
            d.get("priority", 0)
            for d in self.data_history
        ]

        self.ax.plot(
            times,
            ssis,
            color="#FFFFFF",
            label=self.t("soil_moisture_index"),
            linewidth=1.8
        )
        self.ax.plot(
            times,
            warnings,
            color=COLOR_ORANGE,
            label=self.t("saturation_warning"),
            linewidth=1.5,
            linestyle="--"
        )
        self.ax.plot(
            times,
            priorities,
            color=COLOR_RED,
            label=self.t("monitoring_priority"),
            linewidth=2.0
        )

        self.ax.legend(loc="upper left", facecolor=COLOR_CARD, edgecolor=COLOR_CARD_BORDER, labelcolor=COLOR_TEXT_MAIN)
        self.ax.tick_params(colors=COLOR_TEXT_MUTED, labelsize=8)
        self.ax.grid(True, color="#252830", linestyle="--", alpha=0.5)

        self.canvas.draw_idle()

    # --------------------------------------
    # ACTION HANDLERS
    # --------------------------------------
    def action_generate_report(self):
        if not self.data_history:
            messagebox.showwarning(
                self.t("no_sensor_title"),
                self.t("no_sensor_message")
            )
            return

        site_name = self.config.get("site_name", "SoilSense Demo Site")
        history_snapshot = [dict(item) for item in self.data_history]

        self.btn_generate_report.configure(
            text=self.t("generating"),
            state="disabled"
        )
        self.txt_report_view.delete("1.0", "end")
        self.txt_report_view.insert(
            "1.0",
            self.t("analyzing")
        )

        def worker():
            report_text = self.report_gen.generate_report(
                history_snapshot,
                site_name
            )
            self.after(
                0,
                lambda: self._display_generated_report(report_text)
            )

        threading.Thread(target=worker, daemon=True).start()

    def _display_generated_report(self, report_text: str):
        self.txt_report_view.delete("1.0", "end")
        self.txt_report_view.insert("1.0", report_text)
        self.btn_generate_report.configure(
            text=self.t("generate_report"),
            state="normal"
        )

    def action_export_report(self):
        report_text = self.txt_report_view.get("1.0", "end").strip()
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[(self.t("text_files"), "*.txt")],
            initialfile=f"SoilSense_AI_Report_{int(time.time())}.txt"
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(report_text)
                messagebox.showinfo(
                    self.t("export_complete"),
                    self.t("report_saved").format(path=path)
                )
            except Exception as e:
                messagebox.showerror(
                    self.t("export_failed"),
                    self.t("error_occurred").format(error=e)
                )

    def action_language_change(self, display_name: str):
        """Applies a new language immediately across the complete dashboard."""
        selected_language = LANGUAGE_FROM_DISPLAY.get(
            display_name,
            "English"
        )
        if selected_language == self.config.get("language", "English"):
            return

        self.config["language"] = selected_language
        self.save_config()
        self.after(30, self.rebuild_dashboard_for_language)

    def action_save_settings(self):
        try:
            self.config["site_name"] = self.entry_site.get().strip()
            self.config["esp32_ip"] = self.entry_ip.get().strip()
            self.config["dry_calibration"] = int(self.entry_dry.get().strip())
            self.config["wet_calibration"] = int(self.entry_wet.get().strip())
            self.config["latitude"] = float(
                self.entry_latitude.get().strip()
            )
            self.config["longitude"] = float(
                self.entry_longitude.get().strip()
            )
            if not -90.0 <= self.config["latitude"] <= 90.0:
                raise ValueError("Latitude must be between -90 and 90.")
            if not -180.0 <= self.config["longitude"] <= 180.0:
                raise ValueError("Longitude must be between -180 and 180.")
            self.config["gemini_model"] = (
                self.entry_gemini_model.get().strip()
                or "gemini-2.5-flash"
            )
            self.config["language"] = LANGUAGE_FROM_DISPLAY.get(
                self.language_var.get(),
                "English"
            )
            
            self.save_config()
            messagebox.showinfo(
                self.t("saved_title"),
                self.t("saved_message")
            )
            self.after(100, self.refresh_weather_panel)
        except ValueError as exc:
            messagebox.showerror(
                self.t("error"),
                self.t("validation_error").format(error=exc)
            )

    def action_export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[(self.t("csv_files"), "*.csv")],
            initialfile=f"SoilSense_Log_{int(time.time())}.csv"
        )
        if path:
            try:
                with open(self.csv_file, "r") as src, open(path, "w", newline="") as dst:
                    dst.write(src.read())
                messagebox.showinfo(
                    self.t("export_complete"),
                    self.t("csv_saved").format(path=path)
                )
            except Exception as e:
                messagebox.showerror(
                    self.t("error"),
                    self.t("csv_failed").format(error=e)
                )


# ==========================================
# ENTRY POINT
# ==========================================
if __name__ == "__main__":
    app = SoilSenseApp()
    app.mainloop()
