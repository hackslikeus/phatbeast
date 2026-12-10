import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
import json
from flask import Flask, Response, jsonify, redirect, render_template_string, request, url_for

app = Flask(__name__)

# Name of the stored playlist currently loaded in the MPD queue by this app
loaded_playlist = None
# Station label selected in Card #2 so we always have a clean station fallback name
selected_station_hint = ""
CAVA_CONF = os.path.expanduser("~/.config/cava/web_vu.conf")
NUM_BARS = 16

# In-memory caches so track art and station logos are fetched at most once
art_cache = {}
station_logo_cache = {}
MAX_CACHE_SIZE = 200

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<title>PhatBeast</title>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://www.w3schools.com/w3css/6/w3.css">
<link rel="stylesheet" href="https://www.w3schools.com/lib/w3-theme-black.css">
<link href='https://fonts.googleapis.com/css?family=Bungee Shade' rel='stylesheet'>
<link rel="stylesheet" href="https://fonts.googleapis.com/css?family=Roboto">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/4.3.0/css/font-awesome.min.css">
<style>
  html, body {
    height: 100%;
    margin: 0;
    display: flex;
    flex-direction: column;
    background-color: #121212;
    color: #fff;
    font-family: 'Roboto', sans-serif;
  }

  .jumbotron-main {
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 16px 24px;
    position: relative;
  }

  .header-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 16px;
  }

  .phase-indicator {
    display: flex;
    justify-content: center;
    gap: 10px;
    margin-bottom: 14px;
  }

  .phase-dot {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: #444;
    transition: background 0.3s, transform 0.3s;
  }

  .phase-dot.active {
    background: #00e676;
    transform: scale(1.25);
  }

  .carousel-wrapper {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 16px;
    width: 100%;
    max-width: 1100px;
    margin: 0 auto;
  }

  .nav-arrow {
    background: #222;
    color: #fff;
    border: 1px solid #444;
    border-radius: 50%;
    width: 52px;
    height: 52px;
    font-size: 22px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    transition: background 0.2s, opacity 0.2s, transform 0.15s;
  }

  .nav-arrow:hover:not(:disabled) {
    background: #3a3a3a;
    transform: scale(1.08);
  }

  .nav-arrow:disabled {
    opacity: 0.22;
    cursor: not-allowed;
  }

  .carousel-slide {
    display: none;
    width: 100%;
    animation: fadeIn 0.3s ease;
  }

  .carousel-slide.active {
    display: block;
  }

  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: translateY(0); }
  }

  .card-pair {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
    gap: 24px;
    width: 100%;
  }

  .beast-card {
    background: #1e1e1e;
    border: 1px solid #333;
    border-radius: 12px;
    padding: 24px;
    min-height: 310px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    text-align: center;
    box-shadow: 0 8px 20px rgba(0,0,0,0.45);
  }

  .beast-card h4 {
    margin: 0 0 12px 0;
    letter-spacing: 1px;
    text-transform: uppercase;
    font-size: 16px;
    color: #ddd;
  }

  .beast-select {
    width: 100%;
    background: #141414;
    color: #f1f1f1;
    border: 1px solid #444;
    border-radius: 8px;
    padding: 8px;
    font-size: 15px;
    outline: none;
  }

  .beast-select option {
    padding: 6px;
  }

  .beast-select option:checked {
    background: #00e676;
    color: #000;
    font-weight: bold;
  }

  .album-art-frame {
    width: 210px;
    height: 210px;
    border-radius: 10px;
    background: #111;
    border: 1px solid #333;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    margin: auto;
  }

  .album-art-frame img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  footer.beast-footer {
    background: #0b0b0b;
    border-top: 1px solid #2a2a2a;
    padding: 12px 20px;
    text-align: center;
  }

  #status {
    font-size: 13px;
    color: #00e676;
    min-height: 18px;
  }

  #mpdStatus {
    font-size: 15px;
    font-weight: 500;
    color: #f5f5f5;
    margin-top: 2px;
    white-space: pre-line;
  }
</style>
</head>
<body>

<nav class="w3-sidebar w3-bar-block w3-card w3-top w3-xlarge w3-animate-left w3-theme-d2" style="display:none;z-index:4;width:280px;max-width:80%;" id="mySidebar">
  <button onclick="w3_close()" class="w3-bar-item w3-button w3-large w3-theme-l1 w3-right-align">Close &times;</button>
  
  <div class="w3-container w3-padding-12">
    <h4><i class="fa fa-power-off"></i> System Power</h4>
    <p class="w3-small">Select an action for audio playing Pi:</p>
    
    <form action="/control/shutdown" method="post" class="w3-margin-bottom">
      <button type="submit" class="w3-button w3-block w3-red w3-round w3-padding-large">
        <i class="fa fa-power-off"></i> Shutdown
      </button>
    </form>
    
    <form action="/control/reboot" method="post" class="w3-margin-bottom">
      <button type="submit" class="w3-button w3-block w3-amber w3-round w3-padding-large">
        <i class="fa fa-refresh"></i> Reboot
      </button>
    </form>
    
    <button type="button" onclick="w3_close()" class="w3-button w3-block w3-grey w3-round w3-padding-large">
      Cancel
    </button>
  </div>
</nav>

<div class="w3-overlay w3-animate-opacity" onclick="w3_close()" style="cursor:pointer" id="myOverlay"></div>

<div class="header-bar w3-theme">
  <i onclick="w3_open()" class="fa fa-bars w3-xlarge w3-button w3-theme"></i>
  <div class="w3-center">
    <h1 class="w3-xlarge" style="margin:0;"><font face="Bungee Shade">PHATBEAsT</font></h1>
  </div>
  <div style="width:48px;"></div>
</div>

<main class="jumbotron-main" id="myHeader">
  <div class="w3-center" style="margin-bottom: 10px;">
    <p id="phasePrompt" style="margin:0 0 8px 0; color:#bbb; font-size:15px;">What do you feel like listening to?</p>
    <div class="phase-indicator">
      <span class="phase-dot active" id="dot0"></span>
      <span class="phase-dot" id="dot1"></span>
      <span class="phase-dot" id="dot2"></span>
    </div>
  </div>

  <div class="carousel-wrapper">
    <button id="prevSlideBtn" class="nav-arrow" onclick="turnCarousel(-1)" disabled title="Previous Phase">
      <i class="fa fa-chevron-left"></i>
    </button>

    <!-- PHASE 1: Playlists & Stations -->
    <div class="carousel-slide active" id="slide0">
      <div class="card-pair">
        <div class="beast-card">
          <h4>1. Choose Genre / Playlist</h4>
          <select id="playlistBox" class="beast-select" size="8" onchange="loadPlaylistItems(true)" onclick="loadPlaylistItems(false)">
            {% for pl in playlists %}
            <option value="{{ pl }}">{{ pl }}</option>
            {% endfor %}
          </select>
          <div style="height:36px; display:flex; align-items:center; color:#888; font-size:13px;">
            Tap a playlist to view stations
          </div>
        </div>

        <div class="beast-card">
          <h4>2. Choose Station / Track</h4>
          <select id="itemBox" class="beast-select" size="7"></select>
          <button class="w3-btn w3-green w3-hover-light-grey w3-round-large w3-block" onclick="playSelection()" style="font-weight:900; margin-top:10px;">
            ▶ PLAY SELECTION
          </button>
        </div>
      </div>
    </div>

    <!-- PHASE 2: Player & Volume Controls -->
    <div class="carousel-slide" id="slide1">
      <div class="card-pair">
        <div class="beast-card">
          <h4>Player Controls</h4>
          <i class="fa fa-desktop w3-text-theme" style="font-size:72px; margin:16px 0;"></i>
          <div style="width:100%;">
            <a class="w3-button w3-small w3-theme-l2 w3-hover-light-grey w3-round" onclick="control('prev')">⏪ PREV</a>
            <a class="w3-button w3-small w3-green w3-hover-light-grey w3-round" onclick="control('toggle')">⏯ PLAY / PAUSE</a>
            <a class="w3-button w3-small w3-theme-l2 w3-hover-light-gray w3-round" onclick="control('next')">⏩ NEXT</a>
          </div>
        </div>

        <div class="beast-card">
          <h4>Volume Controls</h4>
          <i class="fa fa-volume-up w3-text-theme" style="font-size:72px; margin:16px 0;"></i>
          <div style="width:100%;">
            <a class="w3-button w3-small w3-theme-l2 w3-hover-dark-gray w3-round" onclick="control('vol_down')">🔉 Volume -10</a>
            <a class="w3-button w3-small w3-theme-l2 w3-hover-light-gray w3-round" onclick="control('vol_up')">🔊 Volume +10</a>
          </div>
        </div>
      </div>
    </div>

    <!-- PHASE 3: Cava Stream & Album Art -->
    <div class="carousel-slide" id="slide2">
      <div class="card-pair">
        <div class="beast-card">
          <h4>Audio Visualizer</h4>
          <canvas id="cavaCanvas" width="320" height="210" style="width:100%;max-width:340px;height:210px;background:#111;border-radius:10px;border:1px solid #333;margin:auto;"></canvas>
        </div>

        <div class="beast-card">
          <h4 id="artCardTitle">Now Playing Art</h4>
          <div class="album-art-frame" id="albumArtFrame">
            <i class="fa fa-music" style="font-size:64px; color:#444;"></i>
          </div>
        </div>
      </div>
    </div>

    <button id="nextSlideBtn" class="nav-arrow" onclick="turnCarousel(1)" disabled title="Next Phase">
      <i class="fa fa-chevron-right"></i>
    </button>
  </div>
</main>

<footer class="beast-footer">
  <div id="status"></div>
  <div id="mpdStatus">Checking MPD status...</div>
</footer>

<script>
    function w3_open() {
        document.getElementById("mySidebar").style.display = "block";
        document.getElementById("myOverlay").style.display = "block";
    }

    function w3_close() {
        document.getElementById("mySidebar").style.display = "none";
        document.getElementById("myOverlay").style.display = "none";
    }

    var currentSlide = 0;
    var hasStartedPlayback = false;
    var phasePrompts = [
        "What do you feel like listening to?",
        "Your selection is a great choice — control and navigate playback.",
        "Sit back and enjoy the visuals while you listen."
    ];

    function updateCarouselUI() {
        for (var i = 0; i < 3; i++) {
            document.getElementById('slide' + i).classList.toggle('active', i === currentSlide);
            document.getElementById('dot' + i).classList.toggle('active', i === currentSlide);
        }
        document.getElementById('phasePrompt').textContent = phasePrompts[currentSlide];

        var prevBtn = document.getElementById('prevSlideBtn');
        var nextBtn = document.getElementById('nextSlideBtn');

        if (currentSlide === 0) {
            prevBtn.disabled = true;
            nextBtn.disabled = !hasStartedPlayback;
        } else {
            prevBtn.disabled = false;
            nextBtn.disabled = false;
        }
    }

    function turnCarousel(direction) {
        if (currentSlide === 0 && direction === 1 && !hasStartedPlayback) return;
        if (currentSlide === 0 && direction === -1) return;
        currentSlide = (currentSlide + direction + 3) % 3;
        updateCarouselUI();
    }

    var playlistBox = document.getElementById('playlistBox');
    var itemBox = document.getElementById('itemBox');
    var statusLine = document.getElementById('status');
    var lastLoadedPlaylistName = null;
    var activeFetchController = null;

    function setStatus(msg) { statusLine.textContent = msg; }

    function post(url, body) {
        return fetch(url, {
            method: 'POST',
            headers: {'Content-Type': 'application/json', 'X-Requested-With': 'fetch'},
            body: JSON.stringify(body || {})
        }).then(function(r) { return r.json(); });
    }

    function control(action) {
        post('/control/' + action).then(function(d) {
            setStatus(d.ok ? '' : d.message);
            refreshStatusSoon();
        }).catch(function() { setStatus('Could not reach the server.'); });
    }

    function loadPlaylistItems(forceReload) {
        var name = playlistBox.value;
        if (!name) return;
        if (!forceReload && name === lastLoadedPlaylistName && itemBox.options.length > 0) {
            return;
        }
        lastLoadedPlaylistName = name;

        if (activeFetchController) {
            activeFetchController.abort();
        }
        activeFetchController = new AbortController();

        itemBox.innerHTML = '';
        setStatus('Loading items for "' + name + '"...');
        fetch('/api/playlist_items?name=' + encodeURIComponent(name), {
            signal: activeFetchController.signal
        })
            .then(function(r) { return r.json(); })
            .then(function(d) {
                if (!d.ok) { setStatus(d.message); return; }
                itemBox.innerHTML = '';
                d.items.forEach(function(item) {
                    var opt = document.createElement('option');
                    opt.value = item.pos;
                    opt.textContent = item.label;
                    itemBox.appendChild(opt);
                });
                if (itemBox.options.length > 0) { itemBox.selectedIndex = 0; }
                setStatus(d.items.length + ' item(s) in "' + name + '"');
            })
            .catch(function(err) {
                if (err.name !== 'AbortError') {
                    setStatus('Could not read playlist items.');
                }
            });
    }

    playlistBox.addEventListener('change', function() { loadPlaylistItems(true); });
    playlistBox.addEventListener('click', function() { loadPlaylistItems(false); });
    playlistBox.addEventListener('keyup', function() { loadPlaylistItems(false); });

    function playSelection() {
        if (!playlistBox.value) { setStatus('Select a playlist first.'); return; }
        if (!itemBox.value) { setStatus('Select a playlist item first.'); return; }
        var selectedLabel = itemBox.options[itemBox.selectedIndex].textContent;
        post('/control/play', {
            playlist: playlistBox.value,
            position: itemBox.value,
            station_label: selectedLabel
        }).then(function(d) {
            setStatus(d.message);
            if (d.ok) {
                hasStartedPlayback = true;
                updateCarouselUI();
            }
            refreshStatusSoon();
        }).catch(function() { setStatus('Could not reach the server.'); });
    }

    var mpdStatusBox = document.getElementById('mpdStatus');
    var albumArtFrame = document.getElementById('albumArtFrame');
    var artCardTitle = document.getElementById('artCardTitle');
    var lastArtUrl = null;
    var statusTimer = null;

    function showPlaceholderIcon() {
        albumArtFrame.innerHTML = '<i class="fa fa-music" style="font-size:64px; color:#444;"></i>';
    }

    function updateAlbumArt(url, artType, fallbackUrl) {
        artCardTitle.textContent = (artType === 'station') ? 'Station Logo' : 'Now Playing Art';
        var effectiveKey = (url || '') + '|' + (fallbackUrl || '');
        if (effectiveKey === lastArtUrl) return;
        lastArtUrl = effectiveKey;
        albumArtFrame.innerHTML = '';

        if (url) {
            var img = document.createElement('img');
            img.src = url;
            img.alt = 'Cover Art';
            img.style.objectFit = (artType === 'station') ? 'contain' : 'cover';
            img.style.padding = (artType === 'station') ? '12px' : '0';
            img.onerror = function() {
                // If primary art/logo fails to load in browser, try fallbackUrl before showing icon
                if (fallbackUrl && fallbackUrl !== url) {
                    artCardTitle.textContent = 'Station Logo';
                    var fbImg = document.createElement('img');
                    fbImg.src = fallbackUrl;
                    fbImg.alt = 'Station Logo';
                    fbImg.style.objectFit = 'contain';
                    fbImg.style.padding = '12px';
                    fbImg.onerror = showPlaceholderIcon;
                    albumArtFrame.innerHTML = '';
                    albumArtFrame.appendChild(fbImg);
                } else {
                    showPlaceholderIcon();
                }
            };
            albumArtFrame.appendChild(img);
        } else {
            showPlaceholderIcon();
        }
    }

    function refreshStatus() {
        clearTimeout(statusTimer);
        fetch('/api/status')
            .then(function(r) { return r.json(); })
            .then(function(d) {
                mpdStatusBox.textContent = d.display;
                updateAlbumArt(d.art_url || null, d.art_type || 'track', d.fallback_url || null);
                if (d.is_playing && !hasStartedPlayback) {
                    hasStartedPlayback = true;
                    updateCarouselUI();
                }
            })
            .catch(function() { mpdStatusBox.textContent = 'Could not reach the server.'; })
            .finally(function() { statusTimer = setTimeout(refreshStatus, 10000); });
    }

    function refreshStatusSoon() {
        clearTimeout(statusTimer);
        statusTimer = setTimeout(refreshStatus, 1200);
    }

    var canvas = document.getElementById('cavaCanvas');
    var ctx = canvas.getContext('2d');
    var grad = ctx.createLinearGradient(0, canvas.height, 0, 0);
    grad.addColorStop(0.0, '#00e676');
    grad.addColorStop(0.65, '#ffea00');
    grad.addColorStop(1.0, '#ff1744');

    function drawBars(levels) {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        var count = levels.length;
        var gap = 5;
        var barWidth = (canvas.width - gap * (count + 1)) / count;

        ctx.fillStyle = grad;
        for (var i = 0; i < count; i++) {
            var val = levels[i] / 255.0;
            var barHeight = Math.max(3, val * (canvas.height - 14));
            var x = gap + i * (barWidth + gap);
            var y = canvas.height - barHeight;
            ctx.fillRect(x, y, barWidth, barHeight);
        }
    }

    drawBars(new Array(16).fill(0));

    setTimeout(function() {
        var evtSource = new EventSource('/api/cava_stream');
        evtSource.onmessage = function(e) {
            var levels = e.data.split(',').map(Number);
            drawBars(levels);
        };
        evtSource.onerror = function() {
            drawBars(new Array(16).fill(0));
        };
    }, 500);

    updateCarouselUI();
    if (playlistBox.options.length > 0) {
        playlistBox.selectedIndex = 0;
        loadPlaylistItems(true);
    }
    refreshStatus();
</script>
</body>
</html>"""

SIMPLE_COMMANDS = {
    "prev": ["mpc", "prev"],
    "next": ["mpc", "next"],
    "toggle": ["mpc", "toggle"],
    "vol_up": ["mpc", "volume", "+10"],
    "vol_down": ["mpc", "volume", "-10"],
    "shutdown": ["sudo", "shutdown", "-h", "now"],
    "reboot": ["sudo", "reboot", "now"],
}


def run_mpc(args):
    """Run an mpc command and return its stdout as text."""
    result = subprocess.run(["mpc"] + args, check=True, capture_output=True, text=True)
    return result.stdout


def get_playlists():
    """Returns a deduplicated list of stored playlists from 'mpc lsplaylists'."""
    try:
        out = run_mpc(["lsplaylists"])
    except Exception as e:
        print(f"Error listing playlists: {e}")
        return []
    seen = set()
    playlists = []
    for line in out.splitlines():
        clean = line.strip()
        if clean and clean not in seen:
            seen.add(clean)
            playlists.append(clean)
    return playlists


def clear_and_load(name):
    """Clears the current MPD queue and loads the named stored playlist."""
    global loaded_playlist
    if name not in get_playlists():
        raise ValueError(f"Unknown playlist: {name}")
    run_mpc(["clear"])
    run_mpc(["load", name])
    loaded_playlist = name


def _cache_put(cache_dict, key, value):
    if len(cache_dict) >= MAX_CACHE_SIZE:
        cache_dict.pop(next(iter(cache_dict)))
    cache_dict[key] = value


def fetch_track_art(artist, title, album=""):
    """Looks up track/album cover art via iTunes Search API (only caches positive hits)."""
    query_parts = [p for p in (artist, title or album) if p]
    if not query_parts:
        return None
    query = " ".join(query_parts).strip()
    if query in art_cache:
        return art_cache[query]

    try:
        encoded = urllib.parse.quote(query)
        url = f"https://itunes.apple.com/search?term={encoded}&entity=song&limit=1"
        req = urllib.request.Request(url, headers={"User-Agent": "PhatBeastPlayer/1.0"})
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            results = data.get("results", [])
            if results and results[0].get("artworkUrl100"):
                art_url = results[0]["artworkUrl100"].replace("100x100bb", "300x300bb")
                _cache_put(art_cache, query, art_url)
                return art_url
    except Exception as e:
        print(f"Track art lookup error for '{query}': {e}")

    return None


def fetch_station_logo(station_name):
    """Fallback lookup for radio station logos via Radio-Browser API (prefers HTTPS favicons)."""
    if not station_name:
        return None
    clean_name = re.sub(r"\s*\(.*?\)\s*", " ", station_name).strip()
    if not clean_name:
        return None
    if clean_name in station_logo_cache:
        return station_logo_cache[clean_name]

    candidates = [clean_name]
    for sep in (" - ", " – ", " — ", ": "):
        if sep in clean_name:
            short_name = clean_name.split(sep, 1)[0].strip()
            if short_name and short_name not in candidates:
                candidates.append(short_name)

    # Normalize "Soma FM" -> "SomaFM" for better Radio-Browser hits
    if clean_name.lower().startswith("soma fm"):
        tail = re.sub(r"^soma\s*fm\s*[-–—:]?\s*", "", clean_name, flags=re.IGNORECASE).strip()
        if tail:
            candidates.append(f"SomaFM {tail}")
        candidates.append("SomaFM")

    for candidate in candidates:
        try:
            encoded = urllib.parse.quote(candidate)
            url = f"https://all.api.radio-browser.info/json/stations/search?name={encoded}&limit=10&order=clickcount&reverse=true"
            req = urllib.request.Request(url, headers={"User-Agent": "PhatBeastPlayer/1.0"})
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                stations = json.loads(resp.read().decode("utf-8"))
                # Prefer HTTPS logos first so modern browsers never block mixed content
                https_logos = []
                http_logos = []
                for st in stations:
                    favicon = (st.get("favicon") or "").strip()
                    if favicon.startswith("https://"):
                        https_logos.append(favicon)
                    elif favicon.startswith("http://"):
                        http_logos.append(favicon)
                chosen = (https_logos or http_logos or [None])[0]
                if chosen:
                    _cache_put(station_logo_cache, clean_name, chosen)
                    return chosen
        except Exception as e:
            print(f"Station logo lookup error for '{candidate}': {e}")

    return None


@app.route("/")
def index():
    return render_template_string(HTML_PAGE, playlists=get_playlists())


@app.route("/api/cava_stream")
def cava_stream():
    """Streams 16-band cava levels via Server-Sent Events while the client is connected."""
    def generate():
        proc = subprocess.Popen(
            ["cava", "-p", CAVA_CONF],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0
        )
        try:
            while True:
                data = proc.stdout.read(NUM_BARS)
                if not data or len(data) < NUM_BARS:
                    time.sleep(0.02)
                    continue
                payload = ",".join(str(b) for b in data)
                yield f"data: {payload}\n\n"
        except GeneratorExit:
            pass
        finally:
            proc.terminate()
            proc.wait()

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@app.route("/api/playlist_items")
def playlist_items():
    name = request.args.get("name", "")
    try:
        if name not in get_playlists():
            return jsonify(ok=False, message="Unknown playlist.", items=[])
        out = run_mpc(["playlist", name])
        seen = set()
        items = []
        for idx, line in enumerate(out.splitlines(), start=1):
            label = line.strip()
            if label and label not in seen:
                seen.add(label)
                items.append({"pos": idx, "label": label})
        return jsonify(ok=True, items=items)
    except Exception as e:
        print(f"Error reading playlist {name}: {e}")
        return jsonify(ok=False, message="Could not read playlist items.", items=[])


@app.route("/api/status")
def mpd_status():
    """Returns track metadata + cover art, falling back to station logo and 'mpc status'."""
    null_status = "mpc not playing - null status"
    try:
        raw_status = run_mpc(["status"]).strip()
    except Exception as e:
        print(f"Error reading mpc status: {e}")
        return jsonify(display=null_status, is_playing=False, art_url=None, fallback_url=None, art_type="track")

    is_playing = "[playing]" in raw_status or "[paused]" in raw_status
    if not is_playing:
        return jsonify(display=null_status, is_playing=False, art_url=None, fallback_url=None, art_type="track")

    try:
        meta_raw = run_mpc(["current", "-f", "%artist%|||%title%|||%album%|||%name%"]).strip()
    except Exception:
        meta_raw = ""

    parts = meta_raw.split("|||") if meta_raw else []
    artist = parts[0].strip() if len(parts) > 0 else ""
    title = parts[1].strip() if len(parts) > 1 else ""
    album = parts[2].strip() if len(parts) > 2 else ""
    station_name = parts[3].strip() if len(parts) > 3 else ""

    clean_title = re.sub(r"^\[.*?\]\s*", "", title).strip()

    if not artist and " - " in clean_title:
        split_title = clean_title.split(" - ", 1)
        artist = split_title[0].strip()
        title = split_title[1].strip()
    else:
        title = clean_title

    first_line = raw_status.splitlines()[0] if raw_status else ""
    if not station_name and ":" in first_line and not first_line.startswith("["):
        station_name = first_line.split(":", 1)[0].strip()

    if not artist and ":" in first_line and not first_line.startswith("["):
        after_colon = first_line.split(":", 1)[1].strip()
        if " - " in after_colon:
            artist, title = [p.strip() for p in after_colon.split(" - ", 1)]

    # Use the Card #2 selected station label as an extra fallback if stream omits %name%
    effective_station = station_name or selected_station_hint

    track_art_url = fetch_track_art(artist, title, album) if (artist and title) else None
    station_logo_url = fetch_station_logo(effective_station) if effective_station else None

    if track_art_url:
        art_url = track_art_url
        art_type = "track"
        fallback_url = station_logo_url
    elif station_logo_url:
        art_url = station_logo_url
        art_type = "station"
        fallback_url = None
    else:
        art_url = None
        art_type = "track"
        fallback_url = None

    if artist and title:
        meta_line = f"{artist} — {title}"
        if album:
            meta_line += f" ({album})"
        elif effective_station:
            meta_line += f"  |  {effective_station}"
        return jsonify(display=meta_line, is_playing=True, art_url=art_url, fallback_url=fallback_url, art_type=art_type)
    elif title:
        display_text = f"{title}  |  {effective_station}" if effective_station else title
        return jsonify(display=display_text, is_playing=True, art_url=art_url, fallback_url=fallback_url, art_type=art_type)

    return jsonify(display=raw_status, is_playing=True, art_url=art_url, fallback_url=fallback_url, art_type=art_type)


@app.route("/control/<action>", methods=["POST"])
def control(action):
    global loaded_playlist, selected_station_hint
    wants_json = request.headers.get("X-Requested-With") == "fetch"
    data = request.get_json(silent=True) or {}
    ok = True
    message = ""

    try:
        if action in SIMPLE_COMMANDS:
            subprocess.run(SIMPLE_COMMANDS[action], check=True)

        elif action == "load":
            name = data.get("playlist", "")
            clear_and_load(name)
            message = f'Loaded playlist "{name}".'

        elif action == "play":
            name = data.get("playlist", "")
            position = int(data.get("position", 1))
            if data.get("station_label"):
                selected_station_hint = data["station_label"].strip()
            if position < 1:
                raise ValueError("Invalid position")
            if name != loaded_playlist:
                clear_and_load(name)
            run_mpc(["play", str(position)])
            message = f'Playing item {position} of "{name}".'

        else:
            ok = False
            message = f"Unknown action: {action}"
    except Exception as e:
        print(f"Error executing command {action}: {e}")
        ok = False
        message = f"Error executing {action}."

    if wants_json:
        return jsonify(ok=ok, message=message)
    return redirect(url_for("index"))


@app.route('/control/shutdown', methods=['POST'])
def shutdown_pi():
    subprocess.Popen(['sudo', 'shutdown', '-h', 'now'])
    return "Shutting down Raspberry Pi..."


@app.route('/control/reboot', methods=['POST'])
def reboot_pi():
    subprocess.Popen(['sudo', 'reboot', 'now'])
    return "Rebooting Raspberry Pi..."


if __name__ == "__main__":
    print("Server started. Access via http://<dietpi-ip>:5000")
    app.run(host="0.0.0.0", port=5000, threaded=True)
