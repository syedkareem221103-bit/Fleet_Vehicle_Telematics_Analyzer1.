import json
from typing import Any, Dict

import streamlit.components.v1 as components


def render_3d_fluid_pipeline(stats: Dict[str, Any] | None = None, height: int = 500) -> None:
    """
    Render an interactive Three.js (r128) 3D Glowing Fluid Data-Stream Pipeline
    with 5 translucent glass reactor nodes along an S-curve, an Alert Quarantine
    quarantine branch, 220+ glowing liquid droplets, floating HUD labels,
    mouse-drag orbit/zoom, node click inspection, and camera/speed controls.
    """
    stats = stats or {}
    payload = {
        "total_vehicles": int(stats.get("total_vehicles", 3)),
        "fit_vehicles": int(stats.get("fit_vehicles", 2)),
        "unfit_vehicles": int(stats.get("unfit_vehicles", 1)),
        "active_trips": int(stats.get("active_trips", 1)),
        "total_trips": int(stats.get("total_trips", 3)),
        "gps_pings": str(stats.get("gps_pings", "32,065")),
        "vector_time": str(stats.get("vector_time", "0.19s")),
        "open_alerts": int(stats.get("open_alerts", 1)),
        "anomalies": str(stats.get("anomalies", "461")),
        "clusters": int(stats.get("clusters", 8)),
    }
    config_json = json.dumps(payload)

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
          background: radial-gradient(circle at 50% 42%, #0e172e 0%, #060913 76%);
          color: #F8FAFC;
          font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
          overflow: hidden;
          border-radius: 14px;
          border: 1px solid rgba(0, 245, 212, 0.24);
          height: {height}px;
          position: relative;
          user-select: none;
        }}
        #stage {{
          width: 100%;
          height: 100%;
          position: relative;
          cursor: grab;
        }}
        #stage:active {{ cursor: grabbing; }}

        .hud-topbar {{
          position: absolute;
          top: 10px;
          left: 12px;
          right: 12px;
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 8px;
          flex-wrap: wrap;
          z-index: 20;
          pointer-events: none;
        }}
        .hud-brand {{
          pointer-events: auto;
          background: rgba(6, 9, 19, 0.80);
          backdrop-filter: blur(12px);
          border: 1px solid rgba(0, 245, 212, 0.28);
          border-radius: 10px;
          padding: 6px 11px;
        }}
        .hud-brand-title {{
          font-family: 'JetBrains Mono', monospace;
          font-size: 11px;
          font-weight: 800;
          letter-spacing: 0.10em;
          color: #00F5D4;
        }}
        .hud-brand-sub {{
          font-size: 10.5px;
          color: #94A3B8;
          margin-top: 1px;
        }}
        .hud-controls {{
          pointer-events: auto;
          display: flex;
          align-items: center;
          gap: 6px;
          flex-wrap: wrap;
          background: rgba(6, 9, 19, 0.82);
          backdrop-filter: blur(12px);
          border: 1px solid rgba(56, 189, 248, 0.25);
          border-radius: 10px;
          padding: 5px 8px;
        }}
        .ctrl-group {{
          display: flex;
          align-items: center;
          gap: 4px;
        }}
        .ctrl-label {{
          font-family: 'JetBrains Mono', monospace;
          font-size: 9.5px;
          color: #64748B;
          letter-spacing: 0.08em;
          margin-right: 2px;
        }}
        .hud-btn {{
          background: rgba(15, 23, 42, 0.85);
          color: #CBD5E1;
          border: 1px solid rgba(148, 163, 184, 0.24);
          border-radius: 6px;
          padding: 3px 8px;
          font-size: 10.5px;
          font-weight: 600;
          cursor: pointer;
          transition: all 0.18s ease;
        }}
        .hud-btn:hover {{
          border-color: #00F5D4;
          color: #00F5D4;
        }}
        .hud-btn.active {{
          background: rgba(0, 245, 212, 0.16);
          border-color: #00F5D4;
          color: #00F5D4;
          box-shadow: 0 0 10px rgba(0, 245, 212, 0.22);
        }}

        #labels-layer {{
          position: absolute;
          inset: 0;
          pointer-events: none;
          z-index: 12;
        }}
        .node-badge {{
          position: absolute;
          pointer-events: auto;
          cursor: pointer;
          transform: translate(-50%, -100%);
          background: rgba(6, 9, 19, 0.84);
          backdrop-filter: blur(10px);
          border-radius: 9px;
          padding: 4px 8px;
          white-space: nowrap;
          box-shadow: 0 6px 18px rgba(0, 0, 0, 0.65);
          transition: transform 0.15s ease, box-shadow 0.15s ease;
        }}
        .node-badge:hover {{
          transform: translate(-50%, -106%) scale(1.04);
        }}
        .node-badge.selected {{
          box-shadow: 0 0 18px rgba(0, 245, 212, 0.42);
        }}
        .nb-title {{
          font-family: 'JetBrains Mono', monospace;
          font-size: 9.5px;
          font-weight: 800;
          letter-spacing: 0.06em;
        }}
        .nb-metric {{
          font-size: 10px;
          color: #E2E8F0;
          font-weight: 600;
          margin-top: 1px;
        }}

        .hud-inspector {{
          position: absolute;
          bottom: 10px;
          left: 12px;
          max-width: 350px;
          background: rgba(6, 9, 19, 0.86);
          backdrop-filter: blur(14px);
          border: 1px solid rgba(0, 245, 212, 0.30);
          border-radius: 10px;
          padding: 8px 12px;
          z-index: 20;
          pointer-events: auto;
        }}
        .insp-head {{
          font-family: 'JetBrains Mono', monospace;
          font-size: 10.5px;
          font-weight: 800;
          letter-spacing: 0.08em;
          margin-bottom: 3px;
        }}
        .insp-body {{
          font-size: 11px;
          color: #CBD5E1;
          line-height: 1.4;
        }}

        .hud-hint {{
          position: absolute;
          bottom: 12px;
          right: 14px;
          font-size: 10px;
          color: #64748B;
          background: rgba(6, 9, 19, 0.72);
          padding: 4px 9px;
          border-radius: 7px;
          border: 1px solid rgba(148, 163, 184, 0.16);
          pointer-events: none;
          z-index: 15;
        }}

        #tooltip {{
          position: absolute;
          display: none;
          pointer-events: none;
          z-index: 30;
          background: rgba(6, 9, 19, 0.94);
          border: 1px solid #00F5D4;
          border-radius: 8px;
          padding: 6px 10px;
          font-size: 10.5px;
          color: #F8FAFC;
          max-width: 220px;
          box-shadow: 0 8px 24px rgba(0,0,0,0.7);
        }}
      </style>
    </head>
    <body>
      <div id="stage">
        <div class="hud-topbar">
          <div class="hud-brand">
            <div class="hud-brand-title">3D FLUID TELEMETRY PIPELINE</div>
            <div class="hud-brand-sub">Live Spatial Data-Stream • S-Curve Glass Reactors</div>
          </div>
          <div class="hud-controls">
            <div class="ctrl-group">
              <span class="ctrl-label">FLOW</span>
              <button class="hud-btn active" id="spd-1x">1x</button>
              <button class="hud-btn" id="spd-2x">2x Surge</button>
            </div>
            <div class="ctrl-group" style="margin-left:4px;">
              <span class="ctrl-label">CAM</span>
              <button class="hud-btn active" id="cam-iso">Isometric</button>
              <button class="hud-btn" id="cam-side">Side</button>
              <button class="hud-btn" id="cam-top">Top</button>
            </div>
          </div>
        </div>

        <div id="labels-layer"></div>
        <div id="tooltip"></div>

        <div class="hud-inspector" id="inspector">
          <div class="insp-head" id="insp-title" style="color:#00F5D4;">NODE 01 // RAW INGESTION</div>
          <div class="insp-body" id="insp-desc"></div>
        </div>

        <div class="hud-hint">Drag to Orbit • Scroll to Zoom • Click Node to Inspect</div>
      </div>

      <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js"></script>
      <script>
        const STATS = {config_json};
        const stage = document.getElementById('stage');
        const labelsLayer = document.getElementById('labels-layer');
        const tooltip = document.getElementById('tooltip');
        const inspTitle = document.getElementById('insp-title');
        const inspDesc = document.getElementById('insp-desc');

        const NODES_META = [
          {{
            id: 'node1',
            tag: 'NODE 01 // RAW INGESTION',
            short: '01 RAW INGEST',
            metric: STATS.gps_pings + ' Pings',
            color: '#00F5D4',
            hex: 0x00F5D4,
            pos: [-7.0, 1.35, -1.3],
            detail: 'Ingesting ' + STATS.gps_pings + ' raw GPS & fuel sensor pings + custom CSV schema uploads into intake cylinder.'
          }},
          {{
            id: 'node2',
            tag: 'NODE 02 // VECTOR ENGINE',
            short: '02 VECTOR ENGINE',
            metric: STATS.vector_time + ' Haversine',
            color: '#38BDF8',
            hex: 0x38BDF8,
            pos: [-3.5, 0.95, 1.45],
            detail: 'Spinning NumPy Haversine turbine computing distance, speed & stop durations across 30K+ rows in ' + STATS.vector_time + '.'
          }},
          {{
            id: 'node3',
            tag: 'NODE 03 // ML ANOMALY & K-MEANS',
            short: '03 ML ANOMALY',
            metric: STATS.anomalies + ' Spikes • ' + STATS.clusters + ' Zones',
            color: '#8B5CF6',
            hex: 0x8B5CF6,
            pos: [0.0, 1.30, -0.35],
            detail: 'IsolationForest & KMeans chamber separating clean telemetry from ' + STATS.anomalies + ' fuel spikes across ' + STATS.clusters + ' hotspot clusters.'
          }},
          {{
            id: 'node4',
            tag: 'NODE 04 // DIJKSTRA DISPATCH',
            short: '04 DIJKSTRA ROUTE',
            metric: STATS.fit_vehicles + ' Fit / ' + STATS.unfit_vehicles + ' Unfit',
            color: '#FFB703',
            hex: 0xFFB703,
            pos: [3.5, 0.95, -1.55],
            detail: 'Shortest-path highway corridor solver & fitness gate (' + STATS.fit_vehicles + ' Fit / ' + STATS.unfit_vehicles + ' Unfit units).'
          }},
          {{
            id: 'node5',
            tag: 'NODE 05 // COMMAND & COCKPIT',
            short: '05 COMMAND HUD',
            metric: STATS.active_trips + ' Active Trips',
            color: '#10B981',
            hex: 0x10B981,
            pos: [7.0, 1.45, 1.15],
            detail: 'Holographic Owner Tactical HUD & Driver Ready-to-Go shield driving ' + STATS.active_trips + ' active corridors (' + STATS.total_trips + ' total).'
          }},
          {{
            id: 'quarantine',
            tag: 'QUARANTINE // ALERT BRANCH',
            short: 'ALERT QUARANTINE',
            metric: STATS.open_alerts + ' Open Alerts',
            color: '#FF0055',
            hex: 0xFF0055,
            pos: [0.25, 2.75, 2.55],
            detail: 'Anomaly & maintenance quarantine node holding ' + STATS.open_alerts + ' open maintenance alerts & diverted spike droplets.'
          }}
        ];

        function selectNode(meta) {{
          inspTitle.style.color = meta.color;
          inspTitle.textContent = meta.tag;
          inspDesc.textContent = meta.detail;
          badgeEntries.forEach(b => {{
            b.el.classList.toggle('selected', b.meta.id === meta.id);
          }});
          selectedNodeId = meta.id;
        }}

        let selectedNodeId = 'node1';
        let badgeEntries = [];

        if (typeof THREE === 'undefined') {{
          inspTitle.textContent = '3D PIPELINE // WEBGL OFFLINE';
          inspDesc.textContent = 'Three.js CDN unavailable; live stats: ' + STATS.gps_pings + ' pings, ' + STATS.active_trips + ' active trips.';
        }} else {{
          const width = stage.clientWidth || 720;
          const height = stage.clientHeight || {height};

          const scene = new THREE.Scene();
          scene.fog = new THREE.FogExp2(0x060913, 0.030);

          const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 120);
          let spherical = {{ radius: 16.5, theta: 0.42, phi: 1.06 }};
          let targetSpherical = {{ radius: 16.5, theta: 0.42, phi: 1.06 }};
          let autoOrbit = true;

          function applyCamera() {{
            const sp = Math.sin(spherical.phi);
            camera.position.set(
              spherical.radius * sp * Math.sin(spherical.theta),
              spherical.radius * Math.cos(spherical.phi) + 1.0,
              spherical.radius * sp * Math.cos(spherical.theta)
            );
            camera.lookAt(0, 1.15, 0);
          }}
          applyCamera();

          const renderer = new THREE.WebGLRenderer({{ antialias: true, alpha: true }});
          renderer.setSize(width, height);
          renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
          stage.appendChild(renderer.domElement);

          // Volumetric-style lighting
          scene.add(new THREE.AmbientLight(0x94a3b8, 0.75));
          const l1 = new THREE.PointLight(0x00f5d4, 2.2, 35);
          l1.position.set(-7, 5, 4);
          scene.add(l1);
          const l2 = new THREE.PointLight(0x8b5cf6, 2.2, 35);
          l2.position.set(0, 6, -4);
          scene.add(l2);
          const l3 = new THREE.PointLight(0x10b981, 2.0, 35);
          l3.position.set(7, 5, 4);
          scene.add(l3);

          // Perspective Grid Floor
          const grid = new THREE.GridHelper(28, 36, 0x00f5d4, 0x162036);
          grid.position.y = -0.35;
          grid.material.opacity = 0.28;
          grid.material.transparent = true;
          scene.add(grid);

          // S-Curve Main Conduit (Nodes 1..5)
          const mainPoints = NODES_META.slice(0, 5).map(n => new THREE.Vector3(...n.pos));
          const mainCurve = new THREE.CatmullRomCurve3(mainPoints, false, 'catmullrom', 0.5);

          // Translucent Glass Conduit + Wireframe Rim
          const mainTubeGeo = new THREE.TubeGeometry(mainCurve, 130, 0.25, 18, false);
          const glassPipeMat = new THREE.MeshPhysicalMaterial({{
            color: 0x38bdf8,
            emissive: 0x071a2b,
            transparent: true,
            opacity: 0.20,
            roughness: 0.12,
            metalness: 0.15,
            clearcoat: 1.0,
            clearcoatRoughness: 0.1,
            depthWrite: false
          }});
          scene.add(new THREE.Mesh(mainTubeGeo, glassPipeMat));

          const mainRimGeo = new THREE.TubeGeometry(mainCurve, 90, 0.265, 10, false);
          const rimWireMat = new THREE.MeshBasicMaterial({{
            color: 0x00f5d4,
            wireframe: true,
            transparent: true,
            opacity: 0.11
          }});
          scene.add(new THREE.Mesh(mainRimGeo, rimWireMat));

          // Secondary Anomaly Quarantine Conduit (Node 3 -> Quarantine)
          const n3Pos = new THREE.Vector3(...NODES_META[2].pos);
          const qPos = new THREE.Vector3(...NODES_META[5].pos);
          const qMid = new THREE.Vector3(0.15, 2.25, 1.15);
          const qCurve = new THREE.CatmullRomCurve3([n3Pos, qMid, qPos]);
          const qTubeGeo = new THREE.TubeGeometry(qCurve, 44, 0.14, 12, false);
          const qPipeMat = new THREE.MeshPhysicalMaterial({{
            color: 0xff0055,
            emissive: 0x3a0016,
            transparent: true,
            opacity: 0.24,
            roughness: 0.15,
            clearcoat: 0.9,
            depthWrite: false
          }});
          scene.add(new THREE.Mesh(qTubeGeo, qPipeMat));

          // Helper for glass reactor shells + inner glowing cores
          const interactiveMeshes = [];
          const animatedParts = [];

          function addGlowRing(parent, radius, colorHex) {{
            const ring = new THREE.Mesh(
              new THREE.TorusGeometry(radius, 0.032, 12, 42),
              new THREE.MeshBasicMaterial({{ color: colorHex, transparent: true, opacity: 0.72 }})
            );
            ring.rotation.x = Math.PI / 2;
            ring.position.y = -0.82;
            parent.add(ring);
            return ring;
          }}

          NODES_META.forEach((meta, idx) => {{
            const grp = new THREE.Group();
            grp.position.set(...meta.pos);
            scene.add(grp);

            const glassMat = new THREE.MeshPhysicalMaterial({{
              color: meta.hex,
              emissive: meta.hex,
              emissiveIntensity: 0.16,
              transparent: true,
              opacity: 0.24,
              roughness: 0.12,
              metalness: 0.1,
              clearcoat: 1.0,
              depthWrite: false
            }});

            let shellGeo;
            let coreGeo;
            if (idx === 0) {{
              shellGeo = new THREE.CylinderGeometry(0.68, 0.68, 1.35, 24, 1, false);
              coreGeo = new THREE.CylinderGeometry(0.32, 0.32, 0.95, 16);
            }} else if (idx === 1) {{
              shellGeo = new THREE.CylinderGeometry(0.72, 0.72, 1.15, 24);
              coreGeo = new THREE.OctahedronGeometry(0.48, 0);
            }} else if (idx === 2) {{
              shellGeo = new THREE.CylinderGeometry(0.74, 0.74, 1.35, 6);
              coreGeo = new THREE.OctahedronGeometry(0.45, 1);
            }} else if (idx === 3) {{
              shellGeo = new THREE.TorusGeometry(0.62, 0.18, 16, 36);
              coreGeo = new THREE.TorusKnotGeometry(0.30, 0.09, 48, 8);
            }} else if (idx === 4) {{
              shellGeo = new THREE.IcosahedronGeometry(0.78, 0);
              coreGeo = new THREE.OctahedronGeometry(0.42, 0);
            }} else {{
              shellGeo = new THREE.OctahedronGeometry(0.55, 0);
              coreGeo = new THREE.SphereGeometry(0.26, 16, 16);
            }}

            const shellMesh = new THREE.Mesh(shellGeo, glassMat);
            shellMesh.userData = {{ meta }};
            grp.add(shellMesh);
            interactiveMeshes.push(shellMesh);

            const wire = new THREE.LineSegments(
              new THREE.EdgesGeometry(shellGeo),
              new THREE.LineBasicMaterial({{ color: meta.hex, transparent: true, opacity: 0.88 }})
            );
            grp.add(wire);

            const coreMat = new THREE.MeshBasicMaterial({{
              color: meta.hex,
              transparent: true,
              opacity: 0.85
            }});
            const coreMesh = new THREE.Mesh(coreGeo, coreMat);
            grp.add(coreMesh);

            const baseRing = addGlowRing(grp, idx === 5 ? 0.62 : 0.92, meta.hex);
            animatedParts.push({{ grp, shellMesh, coreMesh, baseRing, idx, meta }});
          }});

          // 190+ Main Glowing Liquid Energy Droplets + 34 Quarantine Anomaly Droplets
          const MAIN_DROPLETS = 196;
          const ANOMALY_DROPLETS = 34;

          const dropletGeo = new THREE.SphereGeometry(0.085, 10, 10);
          const stageColors = [
            new THREE.Color(0x00F5D4),
            new THREE.Color(0x38BDF8),
            new THREE.Color(0x8B5CF6),
            new THREE.Color(0xFFB703),
            new THREE.Color(0x10B981)
          ];

          const mainDroplets = [];
          for (let i = 0; i < MAIN_DROPLETS; i++) {{
            const mat = new THREE.MeshBasicMaterial({{
              color: 0x00F5D4,
              transparent: true,
              opacity: 0.92,
              blending: THREE.AdditiveBlending
            }});
            const m = new THREE.Mesh(dropletGeo, mat);
            scene.add(m);
            mainDroplets.push({{
              mesh: m,
              t: (i / MAIN_DROPLETS) + Math.random() * 0.004,
              speed: 0.075 + Math.random() * 0.035,
              radialOffset: new THREE.Vector3(
                (Math.random() - 0.5) * 0.16,
                (Math.random() - 0.5) * 0.16,
                (Math.random() - 0.5) * 0.16
              ),
              phase: Math.random() * Math.PI * 2
            }});
          }}

          const anomalyGeo = new THREE.SphereGeometry(0.075, 10, 10);
          const anomalyDroplets = [];
          for (let i = 0; i < ANOMALY_DROPLETS; i++) {{
            const isCrimson = i % 2 === 0;
            const mat = new THREE.MeshBasicMaterial({{
              color: isCrimson ? 0xFF0055 : 0xFFB703,
              transparent: true,
              opacity: 0.94,
              blending: THREE.AdditiveBlending
            }});
            const m = new THREE.Mesh(anomalyGeo, mat);
            scene.add(m);
            anomalyDroplets.push({{
              mesh: m,
              t: i / ANOMALY_DROPLETS,
              speed: 0.22 + Math.random() * 0.08,
              jitter: (Math.random() - 0.5) * 0.08
            }});
          }}

          // Create floating HTML HUD badges
          badgeEntries = NODES_META.map(meta => {{
            const el = document.createElement('div');
            el.className = 'node-badge';
            el.style.border = '1px solid ' + meta.color;
            el.innerHTML =
              '<div class="nb-title" style="color:' + meta.color + ';">' + meta.short + '</div>' +
              '<div class="nb-metric">' + meta.metric + '</div>';
            el.addEventListener('click', (e) => {{
              e.stopPropagation();
              selectNode(meta);
            }});
            el.addEventListener('mouseenter', (e) => {{
              tooltip.style.display = 'block';
              tooltip.style.borderColor = meta.color;
              tooltip.innerHTML = '<b style="color:' + meta.color + ';">' + meta.tag + '</b><br/>' + meta.detail;
            }});
            el.addEventListener('mousemove', (e) => {{
              const rect = stage.getBoundingClientRect();
              tooltip.style.left = Math.min(rect.width - 230, e.clientX - rect.left + 12) + 'px';
              tooltip.style.top = Math.max(48, e.clientY - rect.top - 14) + 'px';
            }});
            el.addEventListener('mouseleave', () => {{
              tooltip.style.display = 'none';
            }});
            labelsLayer.appendChild(el);
            return {{ el, meta, anchor: new THREE.Vector3(meta.pos[0], meta.pos[1] + 0.95, meta.pos[2]) }};
          }});

          selectNode(NODES_META[0]);

          // Controls: Speed & Camera Presets
          let flowMultiplier = 1.0;
          const btn1x = document.getElementById('spd-1x');
          const btn2x = document.getElementById('spd-2x');
          btn1x.addEventListener('click', () => {{
            flowMultiplier = 1.0;
            btn1x.classList.add('active');
            btn2x.classList.remove('active');
          }});
          btn2x.addEventListener('click', () => {{
            flowMultiplier = 2.2;
            btn2x.classList.add('active');
            btn1x.classList.remove('active');
          }});

          const camBtns = {{
            iso: document.getElementById('cam-iso'),
            side: document.getElementById('cam-side'),
            top: document.getElementById('cam-top')
          }};
          function setCamPreset(name, radius, theta, phi) {{
            targetSpherical = {{ radius, theta, phi }};
            autoOrbit = (name === 'iso');
            Object.entries(camBtns).forEach(([k, b]) => b.classList.toggle('active', k === name));
          }}
          camBtns.iso.addEventListener('click', () => setCamPreset('iso', 16.5, 0.42, 1.06));
          camBtns.side.addEventListener('click', () => setCamPreset('side', 16.8, 0.02, 1.38));
          camBtns.top.addEventListener('click', () => setCamPreset('top', 17.5, 0.0, 0.34));

          // Mouse Orbit + Raycast Click + Hover
          const raycaster = new THREE.Raycaster();
          const mouse = new THREE.Vector2();
          let isDragging = false;
          let downX = 0, downY = 0, prevX = 0, prevY = 0;

          stage.addEventListener('pointerdown', (e) => {{
            if (e.target.closest('.hud-controls') || e.target.closest('.node-badge') || e.target.closest('.hud-inspector')) return;
            isDragging = true;
            autoOrbit = false;
            downX = prevX = e.clientX;
            downY = prevY = e.clientY;
          }});

          window.addEventListener('pointerup', (e) => {{
            if (!isDragging) return;
            const moved = Math.hypot(e.clientX - downX, e.clientY - downY);
            isDragging = false;
            if (moved < 5) {{
              const rect = renderer.domElement.getBoundingClientRect();
              mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
              mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
              raycaster.setFromCamera(mouse, camera);
              const hits = raycaster.intersectObjects(interactiveMeshes, false);
              if (hits.length > 0 && hits[0].object.userData.meta) {{
                selectNode(hits[0].object.userData.meta);
              }}
            }}
          }});

          window.addEventListener('pointermove', (e) => {{
            const rect = renderer.domElement.getBoundingClientRect();
            if (isDragging) {{
              const dx = e.clientX - prevX;
              const dy = e.clientY - prevY;
              prevX = e.clientX;
              prevY = e.clientY;
              targetSpherical.theta -= dx * 0.008;
              targetSpherical.phi = Math.max(0.25, Math.min(1.48, targetSpherical.phi - dy * 0.006));
              spherical.theta = targetSpherical.theta;
              spherical.phi = targetSpherical.phi;
              applyCamera();
              return;
            }}
            mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
            mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
            raycaster.setFromCamera(mouse, camera);
            const hits = raycaster.intersectObjects(interactiveMeshes, false);
            if (hits.length > 0 && hits[0].object.userData.meta && !e.target.closest('.node-badge')) {{
              const m = hits[0].object.userData.meta;
              tooltip.style.display = 'block';
              tooltip.style.borderColor = m.color;
              tooltip.innerHTML = '<b style="color:' + m.color + ';">' + m.tag + '</b><br/>' + m.detail;
              tooltip.style.left = Math.min(rect.width - 230, e.clientX - rect.left + 12) + 'px';
              tooltip.style.top = Math.max(48, e.clientY - rect.top - 14) + 'px';
            }} else if (!e.target.closest('.node-badge')) {{
              tooltip.style.display = 'none';
            }}
          }});

          stage.addEventListener('wheel', (e) => {{
            e.preventDefault();
            targetSpherical.radius = Math.max(9.5, Math.min(26.0, targetSpherical.radius + e.deltaY * 0.008));
            spherical.radius = targetSpherical.radius;
            applyCamera();
          }}, {{ passive: false }});

          let lastTime = performance.now();
          let elapsed = 0;

          function sampleStageColor(t, outColor) {{
            const scaled = Math.max(0, Math.min(3.999, t * 4));
            const i = Math.floor(scaled);
            const f = scaled - i;
            outColor.copy(stageColors[i]).lerp(stageColors[i + 1], f);
          }}

          const tmpColor = new THREE.Color();

          function animate(now) {{
            requestAnimationFrame(animate);
            const dt = Math.min(0.05, (now - lastTime) / 1000);
            lastTime = now;
            elapsed += dt;

            if (autoOrbit && !isDragging) {{
              targetSpherical.theta += dt * 0.14;
            }}
            spherical.radius += (targetSpherical.radius - spherical.radius) * 0.12;
            spherical.theta += (targetSpherical.theta - spherical.theta) * 0.12;
            spherical.phi += (targetSpherical.phi - spherical.phi) * 0.12;
            applyCamera();

            // Animate 3D Reactor Nodes
            animatedParts.forEach(({{ grp, shellMesh, coreMesh, baseRing, idx, meta }}) => {{
              const isSel = meta.id === selectedNodeId;
              const speedBoost = idx === 1 ? 2.6 : 1.0;
              coreMesh.rotation.y += dt * 1.4 * flowMultiplier * speedBoost;
              coreMesh.rotation.x += dt * 0.6 * flowMultiplier;
              if (idx === 3) {{
                shellMesh.rotation.y += dt * 0.8;
              }}
              const pulse = 1.0 + 0.055 * Math.sin(elapsed * 3.2 + idx);
              coreMesh.scale.setScalar(isSel ? pulse * 1.18 : pulse);
              shellMesh.material.emissiveIntensity = isSel ? 0.38 : 0.14;
              baseRing.rotation.z += dt * (idx % 2 === 0 ? 0.7 : -0.7);
            }});

            // Animate Main Liquid Droplets along S-Curve
            mainDroplets.forEach(d => {{
              d.t = (d.t + dt * d.speed * flowMultiplier) % 1.0;
              const p = mainCurve.getPointAt(d.t);
              const swirl = Math.sin(elapsed * 5.0 + d.phase) * 0.04;
              d.mesh.position.set(
                p.x + d.radialOffset.x,
                p.y + d.radialOffset.y + swirl,
                p.z + d.radialOffset.z
              );
              sampleStageColor(d.t, tmpColor);
              d.mesh.material.color.copy(tmpColor);
            }});

            // Animate Anomaly Quarantine Droplets
            anomalyDroplets.forEach(a => {{
              a.t = (a.t + dt * a.speed * flowMultiplier) % 1.0;
              const p = qCurve.getPointAt(a.t);
              a.mesh.position.set(p.x + a.jitter, p.y, p.z + a.jitter);
            }});

            // Update floating HTML HUD labels
            const w = stage.clientWidth || width;
            const h = stage.clientHeight || height;
            badgeEntries.forEach(({{ el, anchor }}) => {{
              const v = anchor.clone().project(camera);
              if (v.z > 1) {{
                el.style.display = 'none';
              }} else {{
                el.style.display = 'block';
                el.style.left = ((v.x * 0.5 + 0.5) * w) + 'px';
                el.style.top = ((-v.y * 0.5 + 0.5) * h) + 'px';
              }}
            }});

            renderer.render(scene, camera);
          }}
          requestAnimationFrame(animate);

          window.addEventListener('resize', () => {{
            const nw = stage.clientWidth;
            const nh = stage.clientHeight;
            if (nw && nh) {{
              camera.aspect = nw / nh;
              camera.updateProjectionMatrix();
              renderer.setSize(nw, nh);
            }}
          }});
        }}
      </script>
    </body>
    </html>
    """
    components.html(html_code, height=height + 6)
