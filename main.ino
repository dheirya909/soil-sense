/**
 * SoilSense AI - Brutalist Hindi / English Editorial Edition
 * Board: ESP32-C3 SuperMini
 * Framework: Arduino IDE
 *
 * Features:
 * - SoftAP Wi-Fi ("SoilSense" / "12345678") at http://192.168.4.1
 * - Live JSON API at GET /data
 * - Brutalist Dark Editorial Dashboard stored in Flash (PROGMEM)
 * - Instant Hindi (Devanagari) / English toggle saved in localStorage
 * - Real-time Canvas graphs for Soil Moisture (%) & Temp/Humidity
 * - Interactive ADC calibration drawer & CSV log export
 * - Live hardware diagnostics (Uptime, Connected Clients, Free Heap)
 */

#include <WiFi.h>
#include <WebServer.h>
#include <DHT.h>
#include "esp_wifi.h"

// Hardware Pin Definitions
#define DHTPIN 4          // GPIO4 connected to DHT11 Data Pin
#define DHTTYPE DHT11     // Sensor model DHT11
#define SOIL_PIN 0        // GPIO0 connected to Capacitive Soil Sensor Analog Out (AO)
#define HEARTBEAT_LED_PIN 8

// Default Soil Sensor Calibration (Can also be overridden in Web UI)
const int DEFAULT_SOIL_DRY = 3500;
const int DEFAULT_SOIL_WET = 1500;

// Network Access Point Configuration
const char *ssid = "SoilSense";
const char *password = "12345678";

IPAddress local_IP(192, 168, 4, 1);
IPAddress gateway(192, 168, 4, 1);
IPAddress subnet(255, 255, 255, 0);

DHT dht(DHTPIN, DHTTYPE);
WebServer server(80);

// Global Telemetry Variables
float currentTemperature = -999.0;
float currentHumidity = -999.0;
int currentRawSoil = 0;
int currentSoilPercent = 0;
unsigned long lastSensorReadTime = 0;
const unsigned long SENSOR_READ_INTERVAL = 2000;

// Embedded Brutalist Hindi/English Editorial Web App (Stored in Flash)
const char INDEX_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="hi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>मृदा // SOILSENSE AI</title>
  <style>
    :root {
      --bg: #050505;
      --surface: #0c0c0c;
      --line: #2a2a2a;
      --line-bright: #e5e5e5;
      --ink: #f4f4f0;
      --muted: #7a7a75;
      --acid: #d4ff00;
      --alert: #ff3300;
      --cyan: #00e5ff;
      --mono: "SF Mono", "Courier New", Courier, monospace;
      --sans: "Noto Sans Devanagari", "Nirmala UI", "Kohinoor Devanagari", system-ui, -apple-system, sans-serif;
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      border-radius: 0 !important;
      -webkit-tap-highlight-color: transparent;
    }

    body {
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      min-height: 100vh;
      overflow-x: hidden;
      line-height: 1.25;
      background-image: linear-gradient(var(--line) 1px, transparent 1px),
                        linear-gradient(90deg, var(--line) 1px, transparent 1px);
      background-size: 40px 40px;
      background-position: -1px -1px;
    }

    .shell {
      max-width: 520px;
      margin: 0 auto;
      background: var(--bg);
      border-left: 1px solid var(--line-bright);
      border-right: 1px solid var(--line-bright);
      min-height: 100vh;
      position: relative;
    }

    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 8px 12px;
      border-bottom: 1px solid var(--line-bright);
      font-family: var(--mono);
      font-size: 11px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      background: var(--surface);
      gap: 8px;
    }

    .status-live {
      display: flex;
      align-items: center;
      gap: 6px;
      color: var(--acid);
      font-weight: 700;
    }

    .lang-toggle {
      background: #000;
      color: var(--acid);
      border: 1px solid var(--acid);
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      padding: 3px 8px;
      cursor: pointer;
      letter-spacing: 0.08em;
      display: inline-flex;
      flex-direction: row;
      align-items: center;
      gap: 4px;
      margin-left: auto;
      line-height: 1;
    }

    .lang-toggle:hover,
    .lang-toggle:active {
      background: var(--acid);
      color: #000;
    }

    .blink-sq {
      width: 8px;
      height: 8px;
      background: var(--acid);
      display: inline-block;
      animation: blink 1s steps(1) infinite;
    }

    @keyframes blink {
      50% { opacity: 0; }
    }

    .masthead {
      display: grid;
      grid-template-columns: 1fr 44px;
      border-bottom: 2px solid var(--line-bright);
    }

    .mast-left {
      padding: 16px 14px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }

    .issue-tag {
      font-family: var(--mono);
      font-size: 10px;
      color: var(--muted);
      letter-spacing: 0.12em;
      margin-bottom: 6px;
    }

    .brand-hi {
      font-size: 46px;
      font-weight: 900;
      line-height: 0.95;
      letter-spacing: -0.02em;
      color: var(--ink);
    }

    .brand-sub {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      margin-top: 8px;
      border-top: 1px solid var(--line);
      padding-top: 6px;
    }

    .brand-en {
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.15em;
    }

    .vertical-rail {
      border-left: 1px solid var(--line-bright);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 10px 0;
      background: var(--acid);
      color: #000;
      writing-mode: vertical-rl;
      text-orientation: mixed;
      font-size: 12px;
      font-weight: 800;
      letter-spacing: 0.25em;
    }

    .ticker {
      border-bottom: 1px solid var(--line-bright);
      overflow: hidden;
      white-space: nowrap;
      padding: 6px 0;
      font-family: var(--mono);
      font-size: 11px;
      background: #111;
      color: var(--ink);
    }
    .ticker-inner {
      display: inline-block;
      animation: scroll 18s linear infinite;
    }
    @keyframes scroll {
      0% { transform: translateX(0); }
      100% { transform: translateX(-50%); }
    }

    .hero-block {
      border-bottom: 1px solid var(--line-bright);
      display: grid;
      grid-template-columns: 1fr 126px;
    }

    .hero-main {
      padding: 16px 14px;
    }

    .sec-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 10px;
    }

    .sec-hi {
      font-size: 15px;
      font-weight: 800;
    }

    .sec-idx {
      font-family: var(--mono);
      font-size: 10px;
      color: var(--muted);
    }

    .big-num {
      font-family: var(--mono);
      font-size: 70px;
      font-weight: 900;
      line-height: 0.9;
      color: var(--acid);
      letter-spacing: -0.04em;
    }

    .big-unit {
      font-size: 22px;
      color: var(--ink);
      margin-left: 4px;
    }

    .hero-side {
      border-left: 1px solid var(--line-bright);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }

    .state-box {
      padding: 12px 8px;
      text-align: center;
      border-bottom: 1px solid var(--line);
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: center;
      transition: background-color 0.2s, color 0.2s;
    }

    .state-hi {
      font-size: 20px;
      font-weight: 900;
      margin-bottom: 4px;
    }

    .state-en {
      font-family: var(--mono);
      font-size: 10px;
      letter-spacing: 0.08em;
      font-weight: 700;
    }

    .raw-box {
      padding: 8px;
      font-family: var(--mono);
      font-size: 11px;
      text-align: center;
      background: var(--surface);
    }

    .meter-wrap {
      border-bottom: 1px solid var(--line-bright);
      padding: 10px 14px;
      background: var(--surface);
    }

    .meter-track {
      height: 18px;
      border: 1px solid var(--line-bright);
      background: #000;
      position: relative;
      display: flex;
    }

    .meter-fill {
      height: 100%;
      width: 0%;
      background: var(--acid);
      transition: width 0.35s linear, background-color 0.2s;
    }

    .meter-marks {
      display: flex;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 9px;
      color: var(--muted);
      margin-top: 4px;
    }

    .dual-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      border-bottom: 1px solid var(--line-bright);
    }

    .metric-cell {
      padding: 14px;
    }

    .metric-cell:first-child {
      border-right: 1px solid var(--line-bright);
    }

    .mid-num {
      font-family: var(--mono);
      font-size: 36px;
      font-weight: 800;
      line-height: 1.05;
      margin: 8px 0 6px;
    }

    .temp-val { color: var(--alert); }
    .hum-val { color: var(--cyan); }

    .mini-stats {
      display: flex;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 10px;
      color: var(--muted);
      border-top: 1px solid var(--line);
      padding-top: 6px;
    }

    .chart-section {
      border-bottom: 1px solid var(--line-bright);
      padding: 14px;
    }

    .chart-legend {
      display: flex;
      gap: 12px;
      font-family: var(--mono);
      font-size: 10px;
      margin-bottom: 8px;
    }

    .leg-item { display: flex; align-items: center; gap: 5px; }
    .sq-lime { width: 8px; height: 8px; background: var(--acid); }
    .sq-red { width: 8px; height: 8px; background: var(--alert); }
    .sq-cyan { width: 8px; height: 8px; background: var(--cyan); }

    canvas {
      width: 100%;
      height: 130px;
      display: block;
      border: 1px solid var(--line);
      background: #020202;
    }

    .actions {
      display: grid;
      grid-template-columns: 1fr 1fr;
      border-bottom: 1px solid var(--line-bright);
    }

    button {
      appearance: none;
      background: var(--bg);
      color: var(--ink);
      border: none;
      padding: 14px 10px;
      font-family: var(--sans);
      font-size: 13px;
      font-weight: 800;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 2px;
      transition: background 0.1s, color 0.1s;
    }

    button:active {
      background: var(--acid);
      color: #000;
    }

    button .sub {
      font-family: var(--mono);
      font-size: 9px;
      letter-spacing: 0.1em;
      opacity: 0.7;
    }

    .btn-left {
      border-right: 1px solid var(--line-bright);
    }

    .drawer {
      display: none;
      border-bottom: 1px solid var(--line-bright);
      padding: 14px;
      background: var(--surface);
    }

    .drawer.open { display: block; }

    .cal-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin: 10px 0;
    }

    .cal-field label {
      display: block;
      font-family: var(--mono);
      font-size: 10px;
      color: var(--muted);
      margin-bottom: 4px;
    }

    .cal-field input {
      width: 100%;
      background: #000;
      border: 1px solid var(--line-bright);
      color: var(--acid);
      font-family: var(--mono);
      font-size: 16px;
      padding: 8px;
    }

    .btn-save {
      width: 100%;
      background: var(--acid);
      color: #000;
      border: 1px solid var(--acid);
      padding: 10px;
      font-weight: 900;
    }

    .diag-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      border-bottom: 1px solid var(--line-bright);
      font-family: var(--mono);
    }

    .diag-cell {
      padding: 10px 8px;
      text-align: center;
      border-right: 1px solid var(--line);
    }
    .diag-cell:last-child { border-right: none; }
    .diag-k { font-size: 9px; color: var(--muted); display: block; }
    .diag-v { font-size: 13px; font-weight: 700; margin-top: 2px; display: block; }

    .colophon {
      padding: 12px 14px;
      font-family: var(--mono);
      font-size: 10px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
    }
  </style>
</head>
<body>
  <div class="shell">
    <div class="topbar">
      <span id="topVer">संस्करण 02 // ESP32-C3</span>
      <button class="lang-toggle" id="langBtn" onclick="toggleLang()" title="Switch Language">EN / हि</button>
      <span class="status-live" id="connStatus"><span class="blink-sq" id="connDot"></span> LIVE</span>
    </div>

    <header class="masthead">
      <div class="mast-left">
        <div class="issue-tag" id="issueTag">मृदा पर्यावरण निगरानी प्रणाली • NODE 192.168.4.1</div>
        <h1 class="brand-hi" id="brandTitle">मृदा सेंसर</h1>
        <div class="brand-sub">
          <span class="brand-en">SOILSENSE AI</span>
          <span class="issue-tag" id="clock">--:--:--</span>
        </div>
      </div>
      <div class="vertical-rail" id="verticalRail">डेटा विश्लेषण • लाइव</div>
    </header>

    <div class="ticker">
      <div class="ticker-inner" id="tickerInner">
        [ 01 ] मिट्टी की नमी • [ 02 ] तापमान • [ 03 ] आर्द्रता • [ 04 ] ESP32-C3 SUPERMINI • [ 05 ] वास्तविक समय डेटा &nbsp;&nbsp;&nbsp;
        [ 01 ] मिट्टी की नमी • [ 02 ] तापमान • [ 03 ] आर्द्रता • [ 04 ] ESP32-C3 SUPERMINI • [ 05 ] वास्तविक समय डेटा &nbsp;&nbsp;&nbsp;
      </div>
    </div>

    <section class="hero-block">
      <div class="hero-main">
        <div class="sec-head">
          <span class="sec-hi" id="secSoil">०१ / मिट्टी की नमी</span>
          <span class="sec-idx">SOIL_MOISTURE</span>
        </div>
        <div class="big-num"><span id="soilPct">--</span><span class="big-unit">%</span></div>
      </div>
      <div class="hero-side">
        <div class="state-box" id="stateBox">
          <div class="state-hi" id="stateHi">प्रतीक्षा</div>
          <div class="state-en" id="stateEn">READING</div>
        </div>
        <div class="raw-box">
          ADC: <strong id="soilRaw">----</strong>
        </div>
      </div>
    </section>

    <div class="meter-wrap">
      <div class="meter-track"><div class="meter-fill" id="soilBar"></div></div>
      <div class="meter-marks">
        <span id="markDry">0% सूखी</span>
        <span>30%</span>
        <span>70%</span>
        <span id="markWet">100% गीली</span>
      </div>
    </div>

    <section class="dual-grid">
      <div class="metric-cell">
        <div class="sec-head">
          <span class="sec-hi" id="secTemp">०२ / तापमान</span>
          <span class="sec-idx">DHT11</span>
        </div>
        <div class="mid-num temp-val"><span id="temp">--</span>°C</div>
        <div class="mini-stats">
          <span>MIN <span id="tMin">--</span></span>
          <span>MAX <span id="tMax">--</span></span>
        </div>
      </div>

      <div class="metric-cell">
        <div class="sec-head">
          <span class="sec-hi" id="secHum">०३ / आर्द्रता</span>
          <span class="sec-idx">REL_HUM</span>
        </div>
        <div class="mid-num hum-val"><span id="hum">--</span>%</div>
        <div class="mini-stats">
          <span>MIN <span id="hMin">--</span></span>
          <span>MAX <span id="hMax">--</span></span>
        </div>
      </div>
    </section>

    <section class="chart-section">
      <div class="sec-head">
        <span class="sec-hi" id="secSoilGraph">०४ / नमी ग्राफ</span>
        <span class="sec-idx">HISTORY (30 PTS)</span>
      </div>
      <div class="chart-legend">
        <span class="leg-item"><span class="sq-lime"></span> SOIL %</span>
        <span class="leg-item" style="margin-left:auto; color:var(--muted);">AVG: <span id="sAvg">--</span>%</span>
      </div>
      <canvas id="soilCanvas"></canvas>
    </section>

    <section class="chart-section">
      <div class="sec-head">
        <span class="sec-hi" id="secEnvGraph">०५ / जलवायु ग्राफ</span>
        <span class="sec-idx">TEMP / HUM</span>
      </div>
      <div class="chart-legend">
        <span class="leg-item"><span class="sq-red"></span> TEMP °C</span>
        <span class="leg-item"><span class="sq-cyan"></span> HUM %</span>
      </div>
      <canvas id="envCanvas"></canvas>
    </section>

    <section class="actions">
      <button class="btn-left" onclick="exportCSV()">
        <span id="btnExportMain">डेटा निर्यात करें</span>
        <span class="sub" id="btnExportSub">EXPORT CSV</span>
      </button>
      <button onclick="toggleDrawer()">
        <span id="btnCalMain">सेंसर कैलिब्रेशन</span>
        <span class="sub" id="btnCalSub">CALIBRATE ADC</span>
      </button>
    </section>

    <section class="drawer" id="calDrawer">
      <div class="sec-head">
        <span class="sec-hi" id="calTitle">कैलिब्रेशन सेटिंग्स</span>
        <span class="sec-idx">LOCAL OVERRIDE</span>
      </div>
      <div class="cal-grid">
        <div class="cal-field">
          <label id="lblCalDry">सूखी हवा (DRY ADC)</label>
          <input type="number" id="calDry" value="3500">
        </div>
        <div class="cal-field">
          <label id="lblCalWet">पानी में (WET ADC)</label>
          <input type="number" id="calWet" value="1500">
        </div>
      </div>
      <button class="btn-save" id="btnSaveCal" onclick="saveCal()">सहेजें / SAVE</button>
    </section>

    <section class="diag-grid">
      <div class="diag-cell">
        <span class="diag-k">UPTIME</span>
        <span class="diag-v" id="uptime">00:00</span>
      </div>
      <div class="diag-cell">
        <span class="diag-k">CLIENTS</span>
        <span class="diag-v" id="clients">1</span>
      </div>
      <div class="diag-cell">
        <span class="diag-k">FREE HEAP</span>
        <span class="diag-v" id="heap">-- KB</span>
      </div>
    </section>

    <footer class="colophon">
      <span id="colLoc">दिल्ली // IST</span>
      <span><span id="colSamples">नमूने</span>: <span id="sampleCount">0</span></span>
    </footer>
  </div>

  <script>
    const MAX_PTS = 30;
    const history = { soil: [], temp: [], hum: [], logs: [] };
    let calDry = parseInt(localStorage.getItem('ss_dry'), 10) || 3500;
    let calWet = parseInt(localStorage.getItem('ss_wet'), 10) || 1500;
    let currentLang = localStorage.getItem('ss_lang') || 'hi';
    let lastSoilPct = null;
    let tMin = Infinity, tMax = -Infinity, hMin = Infinity, hMax = -Infinity;

    const I18N = {
      hi: {
        topVer: 'संस्करण 02 // ESP32-C3',
        langBtn: 'EN / हि',
        issueTag: 'मृदा पर्यावरण निगरानी प्रणाली • NODE 192.168.4.1',
        brandTitle: 'मृदा सेंसर',
        verticalRail: 'डेटा विश्लेषण • लाइव',
        ticker: '[ 01 ] मिट्टी की नमी • [ 02 ] तापमान • [ 03 ] आर्द्रता • [ 04 ] ESP32-C3 SUPERMINI • [ 05 ] वास्तविक समय डेटा &nbsp;&nbsp;&nbsp; [ 01 ] मिट्टी की नमी • [ 02 ] तापमान • [ 03 ] आर्द्रता • [ 04 ] ESP32-C3 SUPERMINI • [ 05 ] वास्तविक समय डेटा &nbsp;&nbsp;&nbsp;',
        secSoil: '०१ / मिट्टी की नमी',
        markDry: '0% सूखी',
        markWet: '100% गीली',
        secTemp: '०२ / तापमान',
        secHum: '०३ / आर्द्रता',
        secSoilGraph: '०४ / नमी ग्राफ',
        secEnvGraph: '०५ / जलवायु ग्राफ',
        btnExportMain: 'डेटा निर्यात करें',
        btnExportSub: 'EXPORT CSV',
        btnCalMain: 'सेंसर कैलिब्रेशन',
        btnCalSub: 'CALIBRATE ADC',
        calTitle: 'कैलिब्रेशन सेटिंग्स',
        lblCalDry: 'सूखी हवा (DRY ADC)',
        lblCalWet: 'पानी में (WET ADC)',
        btnSaveCal: 'सहेजें / SAVE',
        colLoc: 'दिल्ली // IST',
        colSamples: 'नमूने',
        stateDry: 'सूखी',
        stateOpt: 'उत्तम',
        stateWet: 'गीली'
      },
      en: {
        topVer: 'REV 02 // ESP32-C3',
        langBtn: 'हि / EN',
        issueTag: 'SOIL ENVIRONMENT MONITOR • NODE 192.168.4.1',
        brandTitle: 'SOILSENSE',
        verticalRail: 'TELEMETRY • LIVE',
        ticker: '[ 01 ] SOIL MOISTURE • [ 02 ] TEMPERATURE • [ 03 ] HUMIDITY • [ 04 ] ESP32-C3 SUPERMINI • [ 05 ] REAL-TIME TELEMETRY &nbsp;&nbsp;&nbsp; [ 01 ] SOIL MOISTURE • [ 02 ] TEMPERATURE • [ 03 ] HUMIDITY • [ 04 ] ESP32-C3 SUPERMINI • [ 05 ] REAL-TIME TELEMETRY &nbsp;&nbsp;&nbsp;',
        secSoil: '01 / SOIL MOISTURE',
        markDry: '0% DRY',
        markWet: '100% WET',
        secTemp: '02 / TEMPERATURE',
        secHum: '03 / HUMIDITY',
        secSoilGraph: '04 / MOISTURE GRAPH',
        secEnvGraph: '05 / CLIMATE GRAPH',
        btnExportMain: 'EXPORT CSV LOG',
        btnExportSub: 'DOWNLOAD DATA',
        btnCalMain: 'SENSOR CALIBRATION',
        btnCalSub: 'ADJUST ADC RANGE',
        calTitle: 'CALIBRATION SETTINGS',
        lblCalDry: 'AIR DRY (ADC VALUE)',
        lblCalWet: 'IN WATER (ADC VALUE)',
        btnSaveCal: 'SAVE CALIBRATION',
        colLoc: 'NEW DELHI // IST',
        colSamples: 'SAMPLES',
        stateDry: 'DRY',
        stateOpt: 'OPTIMAL',
        stateWet: 'WET'
      }
    };

    function applyLanguage() {
      const t = I18N[currentLang];
      document.documentElement.lang = currentLang;
      document.getElementById('topVer').textContent = t.topVer;
      document.getElementById('langBtn').textContent = t.langBtn;
      document.getElementById('issueTag').textContent = t.issueTag;
      document.getElementById('brandTitle').textContent = t.brandTitle;
      document.getElementById('verticalRail').textContent = t.verticalRail;
      document.getElementById('tickerInner').innerHTML = t.ticker;
      document.getElementById('secSoil').textContent = t.secSoil;
      document.getElementById('markDry').textContent = t.markDry;
      document.getElementById('markWet').textContent = t.markWet;
      document.getElementById('secTemp').textContent = t.secTemp;
      document.getElementById('secHum').textContent = t.secHum;
      document.getElementById('secSoilGraph').textContent = t.secSoilGraph;
      document.getElementById('secEnvGraph').textContent = t.secEnvGraph;
      document.getElementById('btnExportMain').textContent = t.btnExportMain;
      document.getElementById('btnExportSub').textContent = t.btnExportSub;
      document.getElementById('btnCalMain').textContent = t.btnCalMain;
      document.getElementById('btnCalSub').textContent = t.btnCalSub;
      document.getElementById('calTitle').textContent = t.calTitle;
      document.getElementById('lblCalDry').textContent = t.lblCalDry;
      document.getElementById('lblCalWet').textContent = t.lblCalWet;
      document.getElementById('btnSaveCal').textContent = t.btnSaveCal;
      document.getElementById('colLoc').textContent = t.colLoc;
      document.getElementById('colSamples').textContent = t.colSamples;
    }

    function toggleLang() {
      currentLang = currentLang === 'hi' ? 'en' : 'hi';
      localStorage.setItem('ss_lang', currentLang);
      applyLanguage();
      if (lastSoilPct !== null) updateStatusBadge(lastSoilPct);
    }

    document.getElementById('calDry').value = calDry;
    document.getElementById('calWet').value = calWet;
    applyLanguage();

    function toggleDrawer() {
      document.getElementById('calDrawer').classList.toggle('open');
    }

    function saveCal() {
      calDry = parseInt(document.getElementById('calDry').value, 10) || 3500;
      calWet = parseInt(document.getElementById('calWet').value, 10) || 1500;
      localStorage.setItem('ss_dry', calDry);
      localStorage.setItem('ss_wet', calWet);
      document.getElementById('calDrawer').classList.remove('open');
      if (lastSoilPct !== null) fetchTelemetry();
    }

    function calcSoilPct(raw) {
      if (calDry === calWet) return 0;
      const pct = ((calDry - raw) / (calDry - calWet)) * 100;
      return Math.max(0, Math.min(100, Math.round(pct)));
    }

    function formatUptime(ms) {
      const s = Math.floor(ms / 1000);
      const m = Math.floor(s / 60);
      const h = Math.floor(m / 60);
      return h > 0 ? `${h}h ${m % 60}m` : `${String(m).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
    }

    function drawChart(canvasId, seriesList, minVal, maxVal) {
      const canvas = document.getElementById(canvasId);
      if (!canvas) return;
      const dpr = window.devicePixelRatio || 1;
      const rect = canvas.getBoundingClientRect();
      canvas.width = rect.width * dpr;
      canvas.height = rect.height * dpr;
      const ctx = canvas.getContext('2d');
      ctx.scale(dpr, dpr);

      const w = rect.width;
      const h = rect.height;
      const pad = 10;

      ctx.strokeStyle = '#1d1d1d';
      ctx.lineWidth = 1;
      for (let i = 0; i <= 4; i++) {
        const y = pad + (i / 4) * (h - pad * 2);
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }

      seriesList.forEach(s => {
        if (s.data.length < 2) return;
        ctx.beginPath();
        ctx.strokeStyle = s.color;
        ctx.lineWidth = 2;

        s.data.forEach((v, i) => {
          const x = (i / (MAX_PTS - 1)) * w;
          const norm = (v - minVal) / (maxVal - minVal || 1);
          const y = (h - pad) - norm * (h - pad * 2);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.stroke();

        if (s.fill) {
          ctx.lineTo(((s.data.length - 1) / (MAX_PTS - 1)) * w, h);
          ctx.lineTo(0, h);
          ctx.closePath();
          ctx.fillStyle = s.fill;
          ctx.fill();
        }
      });
    }

    function exportCSV() {
      if (!history.logs.length) return;
      let csv = "Time,Temperature_C,Humidity_Pct,Soil_Raw,Soil_Pct\n";
      history.logs.forEach(r => {
        csv += `${r.time},${r.temp},${r.hum},${r.raw},${r.pct}\n`;
      });
      const blob = new Blob([csv], { type: 'text/csv' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `soilsense_log_${Date.now()}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    }

    function updateStatusBadge(pct) {
      const t = I18N[currentLang];
      const stateBox = document.getElementById('stateBox');
      const stateHi = document.getElementById('stateHi');
      const stateEn = document.getElementById('stateEn');
      const bar = document.getElementById('soilBar');

      if (pct < 30) {
        stateHi.textContent = t.stateDry;
        stateEn.textContent = currentLang === 'hi' ? 'DRY • WATER' : 'NEEDS WATER';
        stateBox.style.background = '#ff3300';
        stateBox.style.color = '#000';
        bar.style.background = '#ff3300';
      } else if (pct <= 70) {
        stateHi.textContent = t.stateOpt;
        stateEn.textContent = currentLang === 'hi' ? 'OPTIMAL' : 'HEALTHY';
        stateBox.style.background = '#050505';
        stateBox.style.color = '#d4ff00';
        bar.style.background = '#d4ff00';
      } else {
        stateHi.textContent = t.stateWet;
        stateEn.textContent = currentLang === 'hi' ? 'WET' : 'SATURATED';
        stateBox.style.background = '#00e5ff';
        stateBox.style.color = '#000';
        bar.style.background = '#00e5ff';
      }
    }

    async function fetchTelemetry() {
      try {
        const res = await fetch('/data');
        const d = await res.json();

        const pct = calcSoilPct(d.soil);
        lastSoilPct = pct;
        document.getElementById('soilPct').textContent = pct;
        document.getElementById('soilRaw').textContent = d.soil;
        document.getElementById('soilBar').style.width = pct + '%';
        updateStatusBadge(pct);

        const tempValid = d.temperature > -900;
        if (tempValid) {
          document.getElementById('temp').textContent = d.temperature.toFixed(1);
          document.getElementById('hum').textContent = d.humidity.toFixed(1);
          tMin = Math.min(tMin, d.temperature);
          tMax = Math.max(tMax, d.temperature);
          hMin = Math.min(hMin, d.humidity);
          hMax = Math.max(hMax, d.humidity);
          document.getElementById('tMin').textContent = tMin.toFixed(1);
          document.getElementById('tMax').textContent = tMax.toFixed(1);
          document.getElementById('hMin').textContent = hMin.toFixed(0);
          document.getElementById('hMax').textContent = hMax.toFixed(0);
        } else {
          document.getElementById('temp').textContent = '--';
          document.getElementById('hum').textContent = '--';
        }

        document.getElementById('uptime').textContent = formatUptime(d.timestamp);
        document.getElementById('clients').textContent = d.clients ?? 1;
        document.getElementById('heap').textContent = Math.round((d.heap || 0) / 1024) + ' KB';

        const nowStr = new Date().toLocaleTimeString('en-GB', { hour12: false });
        document.getElementById('clock').textContent = nowStr;

        history.soil.push(pct);
        if (history.soil.length > MAX_PTS) history.soil.shift();

        if (tempValid) {
          history.temp.push(d.temperature);
          history.hum.push(d.humidity);
          if (history.temp.length > MAX_PTS) history.temp.shift();
          if (history.hum.length > MAX_PTS) history.hum.shift();
        }

        history.logs.push({
          time: nowStr,
          temp: tempValid ? d.temperature.toFixed(1) : '',
          hum: tempValid ? d.humidity.toFixed(1) : '',
          raw: d.soil,
          pct: pct
        });
        if (history.logs.length > 500) history.logs.shift();
        document.getElementById('sampleCount').textContent = history.logs.length;

        const avg = Math.round(history.soil.reduce((a, b) => a + b, 0) / history.soil.length);
        document.getElementById('sAvg').textContent = avg;

        drawChart('soilCanvas', [
          { data: history.soil, color: '#d4ff00', fill: 'rgba(212,255,0,0.14)' }
        ], 0, 100);

        drawChart('envCanvas', [
          { data: history.temp, color: '#ff3300', fill: null },
          { data: history.hum, color: '#00e5ff', fill: null }
        ], 0, 100);

        document.getElementById('connStatus').style.color = '#d4ff00';
        document.getElementById('connDot').style.background = '#d4ff00';
      } catch (e) {
        document.getElementById('connStatus').style.color = '#ff3300';
        document.getElementById('connDot').style.background = '#ff3300';
      }
    }

    fetchTelemetry();
    setInterval(fetchTelemetry, 2000);
    window.addEventListener('resize', () => {
      drawChart('soilCanvas', [{ data: history.soil, color: '#d4ff00', fill: 'rgba(212,255,0,0.14)' }], 0, 100);
      drawChart('envCanvas', [{ data: history.temp, color: '#ff3300' }, { data: history.hum, color: '#00e5ff' }], 0, 100);
    });
  </script>
</body>
</html>
)rawliteral";

// HTTP Route Handler: GET / (Serves Web Dashboard from Flash)
void handleRoot() {
    server.send_P(200, "text/html", INDEX_HTML);
}

// HTTP Route Handler: GET /data (JSON Telemetry Payload)
void handleGetData() {
    server.sendHeader("Access-Control-Allow-Origin", "*");
    
    String jsonResponse = "{";
    jsonResponse += "\"temperature\":" + String(currentTemperature, 1) + ",";
    jsonResponse += "\"humidity\":" + String(currentHumidity, 1) + ",";
    jsonResponse += "\"soil\":" + String(currentRawSoil) + ",";
    jsonResponse += "\"soil_percent\":" + String(currentSoilPercent) + ",";
    jsonResponse += "\"clients\":" + String(WiFi.softAPgetStationNum()) + ",";
    jsonResponse += "\"heap\":" + String(ESP.getFreeHeap()) + ",";
    jsonResponse += "\"timestamp\":" + String(millis());
    jsonResponse += "}";

    server.send(200, "application/json", jsonResponse);
}

// HTTP Route Handler: Fallback 404
void handleNotFound() {
    server.send(404, "text/plain", "404: Route Not Found");
}

void setup() {
    Serial.begin(115200);
    delay(100);
    Serial.println("\n--- SoilSense AI Firmware Initializing ---");

    pinMode(HEARTBEAT_LED_PIN, OUTPUT);
    dht.begin();
    analogReadResolution(12); // ADC resolution 0-4095

    // 1. Full Wi-Fi Subsystem Reset Sequence
    WiFi.disconnect(true);
    WiFi.mode(WIFI_OFF);
    delay(500);

    // 2. Configure Access Point with Optimized Power
    WiFi.mode(WIFI_AP);
    esp_wifi_set_max_tx_power(WIFI_POWER_8_5dBm);
    WiFi.softAPConfig(local_IP, gateway, subnet);
    
    if (WiFi.softAP(ssid, password, 6, 0, 4)) {
        Serial.print("AP Started! SSID: ");
        Serial.println(ssid);
        Serial.print("Dashboard URL: http://");
        Serial.println(WiFi.softAPIP());
    } else {
        Serial.println("Error: Failed to initialize SoftAP!");
    }

    // Attach Server Endpoints
    server.on("/", HTTP_GET, handleRoot);
    server.on("/data", HTTP_GET, handleGetData);
    server.onNotFound(handleNotFound);
    server.begin();
    Serial.println("HTTP Server active on port 80.");
}

void loop() {
    server.handleClient();

    unsigned long currentMillis = millis();

    // Heartbeat LED Indicator (Blinks every 500ms)
    if ((currentMillis / 500) % 2 == 0) {
        digitalWrite(HEARTBEAT_LED_PIN, LOW);  
    } else {
        digitalWrite(HEARTBEAT_LED_PIN, HIGH); 
    }

    // Periodic Telemetry Collection (every 2 seconds)
    if (currentMillis - lastSensorReadTime >= SENSOR_READ_INTERVAL) {
        lastSensorReadTime = currentMillis;

        float tempRead = dht.readTemperature();
        float humRead = dht.readHumidity();
        int soilRead = analogRead(SOIL_PIN);

        if (isnan(tempRead) || isnan(humRead)) {
            currentTemperature = -999.0;
            currentHumidity = -999.0;
        } else {
            currentTemperature = tempRead;
            currentHumidity = humRead;
        }

        currentRawSoil = soilRead;
        currentSoilPercent = constrain(map(currentRawSoil, DEFAULT_SOIL_DRY, DEFAULT_SOIL_WET, 0, 100), 0, 100);

        Serial.printf("[Telemetry] Temp: %.1f C | Hum: %.1f %% | Soil: %d (%d%%) | Clients: %d | Heap: %u\n", 
                      currentTemperature, currentHumidity, currentRawSoil, currentSoilPercent,
                      WiFi.softAPgetStationNum(), ESP.getFreeHeap());
    }
}
