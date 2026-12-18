import html
import json
from typing import Any, Dict

import streamlit.components.v1 as components


STATUS_COLORS = {
    "Healthy": "#38BDF8",   # Holographic Ice Cyan/Blue
    "Warning": "#FFB703",   # Solar Amber
    "Critical": "#FF3B5C",  # Crimson Pulse
}


def _color_for(status: str) -> str:
    return STATUS_COLORS.get(status, "#38BDF8")


def render_vehicle_digital_twin(
    vehicle: Dict[str, Any],
    height: int = 500,
    show_data_stream: bool = True,
    title_prefix: str = "3D VEHICLE DESIGN WITH DATA",
) -> None:
    """
    Render an interactive Three.js (r128) Holographic Commercial Truck Digital Twin
    modeled after the reference blueprint:
      - Aerodynamic cab with roof fairing, grille slats, mirrors, headlights
      - Detailed visible 3D Engine Core + Fuel Tank + Tandem Rear Dual-Wheel Axles
      - Glowing SVG angled leader-line HUD callouts (e.g., ENGINE CORE, REAR AXLE TIRE)
      - FLOW [1x / 2x Surge] and CAM [Isometric / Side / Top] controls
      - Flowing holographic telemetry data-stream particles around chassis
    """
    engine_status = vehicle.get("engine_status", "Healthy")
    tire_status = vehicle.get("tire_status", "Healthy")
    brake_status = vehicle.get("brake_status", "Healthy")
    battery_status = vehicle.get("battery_status", "Healthy")
    overall_health = vehicle.get("overall_health", "Fit")

    chassis_color = "#38BDF8" if overall_health == "Fit" else "#00F5D4"
    tire_alert_text = (
        f"REAR AXLE TIRE // {tire_status.upper()}<br/>{round(float(vehicle.get('tire_psi', 105.0)), 0):.0f} PSI"
        + (" // PRESSURE DROP" if tire_status != "Healthy" else " // NOMINAL")
    )
    engine_text = (
        f"ENGINE CORE // {round(float(vehicle.get('engine_temp_c', 85.0)), 0):.0f}°C"
        + (f" [{engine_status.upper()}]" if engine_status != "Healthy" else "")
    )

    payload = {
        "reg_no": vehicle.get("reg_no", "KA-51-EF-9012"),
        "model": vehicle.get("model", "Heavy Telematics Carrier"),
        "vehicle_type": vehicle.get("vehicle_type", "Heavy Truck"),
        "overall_health": overall_health,
        "op_status": vehicle.get("operational_status", "Active"),
        "fuel_pct": round(float(vehicle.get("current_fuel_pct", 84.0)), 1),
        "odometer_km": round(float(vehicle.get("odometer_km", 42810.0)), 1),
        "engine_temp_c": round(float(vehicle.get("engine_temp_c", 88.0)), 1),
        "tire_psi": round(float(vehicle.get("tire_psi", 74.0)), 1),
        "show_data_stream": bool(show_data_stream),
        "colors": {
            "engine": _color_for(engine_status),
            "tires": _color_for(tire_status),
            "brakes": _color_for(brake_status),
            "battery": _color_for(battery_status),
            "chassis": chassis_color,
        },
        "statuses": {
            "engine": engine_status,
            "tires": tire_status,
            "brakes": brake_status,
            "battery": battery_status,
        },
        "labels": {
            "engine": engine_text,
            "tire": tire_alert_text,
        },
    }

    config_json = json.dumps(payload)
    reg_escaped = html.escape(str(payload["reg_no"]))
    model_escaped = html.escape(str(payload["model"]))
    vtype_escaped = html.escape(str(payload["vehicle_type"]))
    health_escaped = html.escape(str(overall_health))
    title_escaped = html.escape(title_prefix)

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <meta name="viewport" content="width=device-width, initial-scale=1.0" />
      <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
          background: radial-gradient(circle at 50% 45%, #0c182c 0%, #060913 78%);
          color: #F8FAFC;
          font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
          overflow: hidden;
          border-radius: 14px;
          border: 1px solid rgba(56, 189, 248, 0.28);
          height: {height}px;
          position: relative;
          user-select: none;
        }}
        #canvas-wrap {{
          width: 100%;
          height: 100%;
          position: relative;
          cursor: grab;
        }}
        #canvas-wrap:active {{ cursor: grabbing; }}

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
        .hud-badge {{
          pointer-events: auto;
          background: rgba(6, 9, 19, 0.82);
          backdrop-filter: blur(12px);
          border: 1px solid rgba(56, 189, 248, 0.30);
          border-radius: 10px;
          padding: 6px 11px;
        }}
        .hud-title {{
          font-family: 'JetBrains Mono', monospace;
          font-weight: 800;
          letter-spacing: 0.08em;
          color: #00F5D4;
          font-size: 11px;
        }}
        .hud-sub {{ color: #CBD5E1; font-size: 10.5px; margin-top: 2px; }}

        .hud-controls {{
          pointer-events: auto;
          display: flex;
          align-items: center;
          gap: 8px;
          flex-wrap: wrap;
          background: rgba(6, 9, 19, 0.84);
          backdrop-filter: blur(12px);
          border: 1px solid rgba(56, 189, 248, 0.28);
          border-radius: 10px;
          padding: 5px 9px;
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
          background: rgba(15, 23, 42, 0.88);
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

        #leader-svg {{
          position: absolute;
          inset: 0;
          width: 100%;
          height: 100%;
          pointer-events: none;
          z-index: 11;
        }}
        #callouts {{
          position: absolute;
          inset: 0;
          pointer-events: none;
          z-index: 12;
        }}
        .callout {{
          position: absolute;
          pointer-events: none;
          background: rgba(6, 9, 19, 0.86);
          backdrop-filter: blur(8px);
          border-radius: 7px;
          padding: 4px 9px;
          font-family: 'JetBrains Mono', monospace;
          font-size: 10.5px;
          font-weight: 700;
          line-height: 1.3;
          white-space: nowrap;
          box-shadow: 0 4px 16px rgba(0,0,0,0.65);
        }}

        .hud-bottom {{
          position: absolute;
          bottom: 10px;
          left: 12px;
          right: 12px;
          display: flex;
          justify-content: space-between;
          align-items: center;
          flex-wrap: wrap;
          gap: 6px;
          pointer-events: none;
          z-index: 15;
          font-size: 10.5px;
          color: #94A3B8;
        }}
        .legend {{
          display: flex;
          gap: 10px;
          flex-wrap: wrap;
          background: rgba(6, 9, 19, 0.80);
          padding: 4px 10px;
          border-radius: 8px;
          border: 1px solid rgba(148, 163, 184, 0.20);
        }}
        .dot {{
          display: inline-block;
          width: 8px;
          height: 8px;
          border-radius: 50%;
          margin-right: 4px;
        }}
        .pill {{
          padding: 3px 9px;
          border-radius: 999px;
          font-family: 'JetBrains Mono', monospace;
          font-weight: 700;
          font-size: 10px;
          letter-spacing: 0.08em;
          background: rgba(6, 9, 19, 0.86);
          border: 1px solid {('#00F5D4' if overall_health == 'Fit' else '#FF3B5C')};
          color: {('#00F5D4' if overall_health == 'Fit' else '#FF3B5C')};
        }}
        @media (max-width: 600px) {{
          .hud-sub {{ display: none; }}
          .callout {{ font-size: 9px; padding: 3px 6px; }}
        }}
      </style>
    </head>
    <body>
      <div id="canvas-wrap">
        <div class="hud-topbar">
          <div class="hud-badge">
            <div class="hud-title">{title_escaped} // {reg_escaped}</div>
            <div class="hud-sub">{model_escaped} ({vtype_escaped}) • Fuel {payload['fuel_pct']}% • {payload['odometer_km']:,.0f} km</div>
          </div>

          <div class="hud-controls">
            <div class="ctrl-group">
              <span class="ctrl-label">FLOW</span>
              <button class="hud-btn active" id="flow-1x">1x</button>
              <button class="hud-btn" id="flow-2x">2x Surge</button>
            </div>
            <div class="ctrl-group">
              <span class="ctrl-label">CAM</span>
              <button class="hud-btn active" id="cam-iso">Isometric</button>
              <button class="hud-btn" id="cam-side">Side</button>
              <button class="hud-btn" id="cam-top">Top</button>
            </div>
          </div>
        </div>

        <svg id="leader-svg"></svg>
        <div id="callouts"></div>

        <div class="hud-bottom">
          <div class="legend">
            <span><span class="dot" style="background:#38BDF8;"></span>Nominal</span>
            <span><span class="dot" style="background:#FFB703;"></span>Warning</span>
            <span><span class="dot" style="background:#FF3B5C;"></span>Critical</span>
            <span class="pill">READINESS: {health_escaped.upper()}</span>
          </div>
          <div style="background:rgba(6,9,19,0.78); padding:4px 9px; border-radius:7px; border:1px solid rgba(148,163,184,0.16);">
            Drag to Orbit • Scroll to Zoom
          </div>
        </div>
      </div>

      <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js"></script>
      <script>
        const CFG = {config_json};
        const wrap = document.getElementById('canvas-wrap');
        const calloutLayer = document.getElementById('callouts');
        const leaderSvg = document.getElementById('leader-svg');

        if (typeof THREE === 'undefined') {{
          calloutLayer.innerHTML =
            '<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#38BDF8;font-size:13px;">' +
            '3D Hologram Ready — Engine: ' + CFG.statuses.engine + ' | Tires: ' + CFG.statuses.tires +
            '</div>';
        }} else {{
          const width = wrap.clientWidth || 760;
          const height = wrap.clientHeight || {height};

          const scene = new THREE.Scene();
          scene.fog = new THREE.FogExp2(0x060913, 0.032);

          const camera = new THREE.PerspectiveCamera(38, width / height, 0.1, 100);
          let spherical = {{ radius: 11.4, theta: 0.78, phi: 1.12 }};
          let targetSpherical = {{ radius: 11.4, theta: 0.78, phi: 1.12 }};
          let autoRotate = true;

          function updateCamera() {{
            const sinPhi = Math.sin(spherical.phi);
            camera.position.set(
              spherical.radius * sinPhi * Math.sin(spherical.theta),
              spherical.radius * Math.cos(spherical.phi) + 0.65,
              spherical.radius * sinPhi * Math.cos(spherical.theta)
            );
            camera.lookAt(0.2, 1.05, 0);
          }}
          updateCamera();

          const renderer = new THREE.WebGLRenderer({{ antialias: true, alpha: true }});
          renderer.setSize(width, height);
          renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
          wrap.appendChild(renderer.domElement);

          // Volumetric Blueprint Lighting
          scene.add(new THREE.AmbientLight(0x94a3b8, 0.75));
          const cyanLight = new THREE.PointLight(0x38bdf8, 2.4, 32);
          cyanLight.position.set(6, 7, 6);
          scene.add(cyanLight);
          const rimLight = new THREE.PointLight(0x00f5d4, 1.8, 32);
          rimLight.position.set(-6, 5, -5);
          scene.add(rimLight);
          const alertLight = new THREE.PointLight(
            CFG.statuses.tires === 'Healthy' ? 0x38bdf8 : 0xff3b5c,
            CFG.statuses.tires === 'Healthy' ? 1.0 : 2.6,
            12
          );
          alertLight.position.set(-2.2, 1.2, 2.2);
          scene.add(alertLight);

          // Subtle Perspective Grid & Ground Radar Rings
          const grid = new THREE.GridHelper(22, 32, 0x1e3a5f, 0x0f1b2e);
          grid.position.y = -0.02;
          grid.material.opacity = 0.32;
          grid.material.transparent = true;
          scene.add(grid);

          const radarRing = new THREE.Mesh(
            new THREE.RingGeometry(4.65, 4.74, 72),
            new THREE.MeshBasicMaterial({{ color: 0x38bdf8, side: THREE.DoubleSide, transparent: true, opacity: 0.32 }})
          );
          radarRing.rotation.x = -Math.PI / 2;
          radarRing.position.y = 0.01;
          scene.add(radarRing);

          // Helper for holographic translucent glass + crisp blueprint edge lines
          function makeHoloPart(geo, hexColor, opacity = 0.16, wireOpacity = 0.85, emissiveInt = 0.24) {{
            const group = new THREE.Group();
            const mat = new THREE.MeshPhongMaterial({{
              color: hexColor,
              emissive: hexColor,
              emissiveIntensity: emissiveInt,
              transparent: true,
              opacity: opacity,
              shininess: 95,
              depthWrite: false
            }});
            const mesh = new THREE.Mesh(geo, mat);
            group.add(mesh);

            const edges = new THREE.EdgesGeometry(geo);
            const line = new THREE.LineSegments(
              edges,
              new THREE.LineBasicMaterial({{ color: hexColor, transparent: true, opacity: wireOpacity }})
            );
            group.add(line);
            return {{ group, mat, line }};
          }}

          const truck = new THREE.Group();
          scene.add(truck);

          const holoMain = '#5eead4';
          const holoBlue = CFG.colors.chassis;

          // 1. Long Chassis Frame Rails + Crossmembers + Rear Bumper
          [-0.68, 0.68].forEach(rz => {{
            const rail = makeHoloPart(new THREE.BoxGeometry(7.0, 0.16, 0.14), holoBlue, 0.24, 0.9);
            rail.group.position.set(-0.2, 0.66, rz);
            truck.add(rail.group);
          }});
          const rearBumper = makeHoloPart(new THREE.BoxGeometry(0.16, 0.22, 1.95), holoBlue, 0.22, 0.9);
          rearBumper.group.position.set(-3.72, 0.62, 0);
          truck.add(rearBumper.group);

          // Side Cylindrical Fuel Tank
          const tankGeo = new THREE.CylinderGeometry(0.30, 0.30, 1.25, 20);
          tankGeo.rotateZ(Math.PI / 2);
          const fuelTank = makeHoloPart(tankGeo, '#00F5D4', 0.24, 0.92);
          fuelTank.group.position.set(0.25, 0.62, 0.88);
          truck.add(fuelTank.group);

          // Battery Box (Opposite side rail)
          const battery = makeHoloPart(new THREE.BoxGeometry(0.78, 0.38, 0.38), CFG.colors.battery, 0.42, 0.95);
          battery.group.position.set(0.35, 0.66, -0.88);
          truck.add(battery.group);

          // 2. Detailed Cargo Box Container + Structural Side Ribs
          const cargo = makeHoloPart(new THREE.BoxGeometry(4.55, 2.25, 2.15), holoBlue, 0.10, 0.78, 0.18);
          cargo.group.position.set(-1.35, 1.98, 0);
          truck.add(cargo.group);

          for (let rx = -3.1; rx <= 0.4; rx += 0.88) {{
            const rib = makeHoloPart(new THREE.BoxGeometry(0.05, 2.26, 2.17), holoBlue, 0.05, 0.28);
            rib.group.position.set(rx, 1.98, 0);
            truck.add(rib.group);
          }}

          // 3. Cab-Over Aerodynamic Cab + Windshield + Roof Wind Fairing + Side Mirrors + Grille
          const cabMain = makeHoloPart(new THREE.BoxGeometry(1.85, 1.92, 2.04), holoBlue, 0.14, 0.92, 0.22);
          cabMain.group.position.set(2.02, 1.72, 0);
          truck.add(cabMain.group);

          // Sloped Aerodynamic Roof Deflector (Fairing)
          const fairingGeo = new THREE.CylinderGeometry(0.18, 0.95, 1.55, 4);
          fairingGeo.rotateY(Math.PI / 4);
          fairingGeo.scale(1.15, 0.55, 1.35);
          const fairing = makeHoloPart(fairingGeo, holoBlue, 0.14, 0.85);
          fairing.group.position.set(1.82, 2.86, 0);
          truck.add(fairing.group);

          // Windshield Frame Accent
          const windshield = makeHoloPart(new THREE.BoxGeometry(0.06, 0.78, 1.82), '#e0f2fe', 0.18, 0.95);
          windshield.group.position.set(2.94, 2.12, 0);
          windshield.group.rotation.z = 0.08;
          truck.add(windshield.group);

          // Front Grille Slats + Lower Bumper + Headlights
          for (let gy = 1.15; gy <= 1.55; gy += 0.13) {{
            const slat = makeHoloPart(new THREE.BoxGeometry(0.05, 0.05, 1.25), '#bae6fd', 0.35, 0.9);
            slat.group.position.set(2.96, gy, 0);
            truck.add(slat.group);
          }}
          const frontBumper = makeHoloPart(new THREE.BoxGeometry(0.32, 0.34, 2.08), holoBlue, 0.22, 0.95);
          frontBumper.group.position.set(2.88, 0.76, 0);
          truck.add(frontBumper.group);
          [-0.78, 0.78].forEach(hz => {{
            const hlight = makeHoloPart(new THREE.BoxGeometry(0.08, 0.16, 0.32), '#e0f2fe', 0.65, 1.0);
            hlight.group.position.set(3.02, 0.80, hz);
            truck.add(hlight.group);
          }});

          // Side Wing Mirrors
          [-1.14, 1.14].forEach(mz => {{
            const mirror = makeHoloPart(new THREE.BoxGeometry(0.14, 0.42, 0.10), holoBlue, 0.25, 0.9);
            mirror.group.position.set(2.75, 2.05, mz);
            truck.add(mirror.group);
          }});

          // 4. Detailed Visible 3D Engine Core Inside Lower Cab Bay
          const engineGroup = new THREE.Group();
          engineGroup.position.set(2.26, 1.16, 0);
          truck.add(engineGroup);

          const engineBlock = makeHoloPart(new THREE.BoxGeometry(0.95, 0.62, 0.72), CFG.colors.engine, 0.46, 1.0, 0.45);
          engineGroup.add(engineBlock.group);

          const valveCover = makeHoloPart(new THREE.BoxGeometry(0.84, 0.18, 0.52), CFG.colors.engine, 0.55, 1.0, 0.55);
          valveCover.group.position.set(0, 0.40, 0);
          engineGroup.add(valveCover.group);

          const fanGeo = new THREE.CylinderGeometry(0.28, 0.28, 0.12, 18);
          fanGeo.rotateZ(Math.PI / 2);
          const engineFan = makeHoloPart(fanGeo, CFG.colors.engine, 0.55, 1.0, 0.5);
          engineFan.group.position.set(0.54, 0.02, 0);
          engineGroup.add(engineFan.group);

          // 5. Wheel & Tandem Rear Dual-Wheel Axles (Reference Image 1!)
          const rearWheelMats = [];
          function buildWheelAssembly(wx, wy, wz, wheelColor, isDual) {{
            const offsets = isDual ? [0, wz > 0 ? -0.28 : 0.28] : [0];
            offsets.forEach(dz => {{
              const tireGeo = new THREE.CylinderGeometry(0.54, 0.54, 0.24, 28);
              tireGeo.rotateX(Math.PI / 2);
              const tire = makeHoloPart(tireGeo, wheelColor, 0.36, 0.96, 0.35);
              tire.group.position.set(wx, wy, wz + dz);
              truck.add(tire.group);

              // Alloy Hub Ring
              const hubGeo = new THREE.CylinderGeometry(0.27, 0.27, 0.26, 16);
              hubGeo.rotateX(Math.PI / 2);
              const hub = makeHoloPart(hubGeo, wheelColor, 0.28, 0.95, 0.4);
              hub.group.position.set(wx, wy, wz + dz);
              truck.add(hub.group);

              if (isDual) {{
                rearWheelMats.push(tire.mat);
              }}
            }});

            // Brake Caliper
            const cal = makeHoloPart(new THREE.BoxGeometry(0.22, 0.28, 0.26), CFG.colors.brakes, 0.52, 0.95);
            cal.group.position.set(wx, wy, wz * 0.78);
            truck.add(cal.group);
          }}

          // Front Steer Axle (Healthy cyan/chassis or brake/tire state)
          const frontTireColor = CFG.statuses.tires === 'Critical' ? holoBlue : CFG.colors.tires;
          buildWheelAssembly(2.22, 0.54,  0.98, frontTireColor, false);
          buildWheelAssembly(2.22, 0.54, -0.98, frontTireColor, false);

          // Rear Tandem Dual-Wheel Axles (Highlighted in Crimson/Amber if tire warning/critical!)
          buildWheelAssembly(-1.45, 0.54,  1.02, CFG.colors.tires, true);
          buildWheelAssembly(-1.45, 0.54, -1.02, CFG.colors.tires, true);
          buildWheelAssembly(-2.68, 0.54,  1.02, CFG.colors.tires, true);
          buildWheelAssembly(-2.68, 0.54, -1.02, CFG.colors.tires, true);

          // 6. Glowing Data-Stream Telemetry Packets Flowing Around & Through Truck
          const flowParticles = [];
          let streamCurve = null;
          if (CFG.show_data_stream) {{
            streamCurve = new THREE.CatmullRomCurve3([
              new THREE.Vector3(-4.2, 0.35, 1.55),
              new THREE.Vector3(-2.1, 0.55, 1.65),
              new THREE.Vector3(0.4,  0.68, 1.55),
              new THREE.Vector3(2.4,  1.20, 1.35),
              new THREE.Vector3(3.4,  1.45, 0.0),
              new THREE.Vector3(2.4,  1.20, -1.35),
              new THREE.Vector3(0.4,  0.68, -1.55),
              new THREE.Vector3(-2.1, 0.55, -1.65),
            ], true);

            const streamTube = new THREE.Mesh(
              new THREE.TubeGeometry(streamCurve, 96, 0.035, 8, true),
              new THREE.MeshBasicMaterial({{ color: 0x00f5d4, transparent: true, opacity: 0.22 }})
            );
            scene.add(streamTube);

            const pGeo = new THREE.SphereGeometry(0.065, 8, 8);
            for (let i = 0; i < 64; i++) {{
              const pCol = i % 5 === 0 && CFG.statuses.tires !== 'Healthy' ? 0xff3b5c : (i % 2 === 0 ? 0x00f5d4 : 0x38bdf8);
              const pMat = new THREE.MeshBasicMaterial({{ color: pCol, transparent: true, opacity: 0.92 }});
              const pMesh = new THREE.Mesh(pGeo, pMat);
              scene.add(pMesh);
              flowParticles.push({{ mesh: pMesh, t: i / 64, speed: 0.11 + (i % 4) * 0.02 }});
            }}
          }}

          // 7. Angled Leader-Line 3D HUD Callouts (Reference Image 1 Style!)
          const calloutDefs = [
            {{
              text: CFG.labels.engine,
              color: CFG.colors.engine,
              anchor3D: new THREE.Vector3(2.45, 1.65, 0.25),
              offsetX: 68,
              offsetY: -78
            }},
            {{
              text: CFG.labels.tire,
              color: CFG.colors.tires,
              anchor3D: new THREE.Vector3(-2.05, 0.58, 1.05),
              offsetX: -88,
              offsetY: 56
            }}
          ];

          const calloutEls = calloutDefs.map(def => {{
            const box = document.createElement('div');
            box.className = 'callout';
            box.style.border = '1px solid ' + def.color;
            box.style.color = def.color;
            box.innerHTML = def.text;
            calloutLayer.appendChild(box);

            const poly = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
            poly.setAttribute('fill', 'none');
            poly.setAttribute('stroke', def.color);
            poly.setAttribute('stroke-width', '1.6');
            poly.setAttribute('stroke-opacity', '0.88');
            leaderSvg.appendChild(poly);

            const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
            dot.setAttribute('r', '4');
            dot.setAttribute('fill', def.color);
            leaderSvg.appendChild(dot);

            return {{ def, box, poly, dot }};
          }});

          // Controls: FLOW [1x / 2x Surge] and CAM [Isometric / Side / Top]
          let flowMultiplier = 1.0;
          const b1x = document.getElementById('flow-1x');
          const b2x = document.getElementById('flow-2x');
          b1x.addEventListener('click', () => {{
            flowMultiplier = 1.0;
            b1x.classList.add('active');
            b2x.classList.remove('active');
          }});
          b2x.addEventListener('click', () => {{
            flowMultiplier = 2.4;
            b2x.classList.add('active');
            b1x.classList.remove('active');
          }});

          const camBtns = {{
            iso: document.getElementById('cam-iso'),
            side: document.getElementById('cam-side'),
            top: document.getElementById('cam-top')
          }};
          function setCam(name, r, th, ph) {{
            targetSpherical = {{ radius: r, theta: th, phi: ph }};
            autoRotate = (name === 'iso');
            Object.entries(camBtns).forEach(([k, b]) => b.classList.toggle('active', k === name));
          }}
          camBtns.iso.addEventListener('click', () => setCam('iso', 11.4, 0.78, 1.12));
          camBtns.side.addEventListener('click', () => setCam('side', 11.6, 0.02, 1.42));
          camBtns.top.addEventListener('click', () => setCam('top', 12.6, 0.0, 0.30));

          // Mouse Orbit + Wheel Zoom
          let isDragging = false, prevX = 0, prevY = 0;
          wrap.addEventListener('pointerdown', (e) => {{
            if (e.target.closest('.hud-controls')) return;
            isDragging = true;
            autoRotate = false;
            prevX = e.clientX;
            prevY = e.clientY;
          }});
          window.addEventListener('pointerup', () => {{ isDragging = false; }});
          window.addEventListener('pointermove', (e) => {{
            if (!isDragging) return;
            const dx = e.clientX - prevX;
            const dy = e.clientY - prevY;
            prevX = e.clientX;
            prevY = e.clientY;
            targetSpherical.theta -= dx * 0.008;
            targetSpherical.phi = Math.max(0.25, Math.min(1.48, targetSpherical.phi - dy * 0.006));
            spherical.theta = targetSpherical.theta;
            spherical.phi = targetSpherical.phi;
            updateCamera();
          }});
          wrap.addEventListener('wheel', (e) => {{
            e.preventDefault();
            targetSpherical.radius = Math.max(6.8, Math.min(17.5, targetSpherical.radius + e.deltaY * 0.007));
            spherical.radius = targetSpherical.radius;
            updateCamera();
          }}, {{ passive: false }});

          let lastTime = performance.now();
          let elapsed = 0;

          function animate(now) {{
            requestAnimationFrame(animate);
            const dt = Math.min(0.05, (now - lastTime) / 1000);
            lastTime = now;
            elapsed += dt;

            if (autoRotate && !isDragging) {{
              targetSpherical.theta += dt * 0.18 * flowMultiplier;
            }}
            spherical.radius += (targetSpherical.radius - spherical.radius) * 0.12;
            spherical.theta += (targetSpherical.theta - spherical.theta) * 0.12;
            spherical.phi += (targetSpherical.phi - spherical.phi) * 0.12;
            updateCamera();

            engineFan.group.rotation.x += dt * 6.5 * flowMultiplier;
            radarRing.rotation.z += dt * 0.35 * flowMultiplier;

            const pulse = 0.25 + 0.22 * Math.sin(elapsed * 4.5);
            engineBlock.mat.emissiveIntensity = CFG.statuses.engine === 'Healthy' ? 0.38 : 0.55 + pulse;
            if (CFG.statuses.tires !== 'Healthy') {{
              rearWheelMats.forEach(m => {{ m.emissiveIntensity = 0.45 + pulse; }});
            }}

            if (flowParticles.length > 0 && streamCurve) {{
              flowParticles.forEach(fp => {{
                fp.t = (fp.t + dt * fp.speed * flowMultiplier) % 1.0;
                fp.mesh.position.copy(streamCurve.getPointAt(fp.t));
              }});
            }}

            const w = wrap.clientWidth || width;
            const h = wrap.clientHeight || height;
            calloutEls.forEach(({{ def, box, poly, dot }}) => {{
              const v = def.anchor3D.clone().project(camera);
              if (v.z > 1) {{
                box.style.display = 'none';
                poly.style.display = 'none';
                dot.style.display = 'none';
              }} else {{
                box.style.display = 'block';
                poly.style.display = 'block';
                dot.style.display = 'block';

                const ax = (v.x * 0.5 + 0.5) * w;
                const ay = (-v.y * 0.5 + 0.5) * h;

                const elbowX = Math.max(16, Math.min(w - 16, ax + def.offsetX * 0.45));
                const elbowY = Math.max(66, Math.min(h - 46, ay + def.offsetY));
                const endX = Math.max(18, Math.min(w - 160, ax + def.offsetX));

                dot.setAttribute('cx', ax.toFixed(1));
                dot.setAttribute('cy', ay.toFixed(1));
                poly.setAttribute(
                  'points',
                  `${{ax.toFixed(1)}},${{ay.toFixed(1)}} ${{elbowX.toFixed(1)}},${{elbowY.toFixed(1)}} ${{endX.toFixed(1)}},${{elbowY.toFixed(1)}}`
                );

                box.style.left = (def.offsetX >= 0 ? endX + 4 : Math.max(10, endX - 155)) + 'px';
                box.style.top = (elbowY - 16) + 'px';
              }}
            }});

            renderer.render(scene, camera);
          }}
          requestAnimationFrame(animate);

          window.addEventListener('resize', () => {{
            const nw = wrap.clientWidth;
            const nh = wrap.clientHeight;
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
