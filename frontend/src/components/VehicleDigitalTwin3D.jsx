import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';

const STATUS_COLORS = {
  Healthy: '#38BDF8',
  Warning: '#FFB703',
  Critical: '#FF3B5C',
};

function colorFor(status) {
  return STATUS_COLORS[status] || '#38BDF8';
}

export default function VehicleDigitalTwin3D({
  vehicle = {},
  height = 480,
  showDataStream = true,
  titlePrefix = '3D VEHICLE DESIGN WITH DATA',
}) {
  const wrapRef = useRef(null);
  const svgRef = useRef(null);
  const calloutRef = useRef(null);
  const flowRef = useRef(1.0);
  const camPresetRef = useRef(null);

  const [flowMode, setFlowMode] = useState('1x');
  const [camMode, setCamMode] = useState('iso');

  const engineStatus = vehicle.engine_status || 'Healthy';
  const tireStatus = vehicle.tire_status || 'Healthy';
  const brakeStatus = vehicle.brake_status || 'Healthy';
  const batteryStatus = vehicle.battery_status || 'Healthy';
  const overallHealth = vehicle.overall_health || 'Fit';
  const chassisColor = overallHealth === 'Fit' ? '#38BDF8' : '#00F5D4';

  const fuelPct = Number(vehicle.current_fuel_pct ?? 84).toFixed(1);
  const odoKm = Math.round(Number(vehicle.odometer_km ?? 42810)).toLocaleString();
  const engineTemp = Math.round(Number(vehicle.engine_temp_c ?? 85));
  const tirePsi = Math.round(Number(vehicle.tire_psi ?? 105));

  const engineLabel =
    `ENGINE CORE // ${engineTemp}°C` +
    (engineStatus !== 'Healthy' ? ` [${engineStatus.toUpperCase()}]` : '');
  const tireLabel =
    `REAR AXLE TIRE // ${tireStatus.toUpperCase()}\n${tirePsi} PSI` +
    (tireStatus !== 'Healthy' ? ' // PRESSURE DROP' : ' // NOMINAL');

  useEffect(() => {
    const wrap = wrapRef.current;
    const svgEl = svgRef.current;
    const calloutLayer = calloutRef.current;
    if (!wrap || !svgEl || !calloutLayer) return undefined;

    calloutLayer.innerHTML = '';
    svgEl.innerHTML = '';

    const width = wrap.clientWidth || 760;
    const h = wrap.clientHeight || height;

    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x060913, 0.032);

    const camera = new THREE.PerspectiveCamera(38, width / h, 0.1, 100);
    const spherical = { radius: 11.4, theta: 0.78, phi: 1.12 };
    let targetSpherical = { radius: 11.4, theta: 0.78, phi: 1.12 };
    let autoRotate = true;

    function updateCamera() {
      const sinPhi = Math.sin(spherical.phi);
      camera.position.set(
        spherical.radius * sinPhi * Math.sin(spherical.theta),
        spherical.radius * Math.cos(spherical.phi) + 0.65,
        spherical.radius * sinPhi * Math.cos(spherical.theta)
      );
      camera.lookAt(0.2, 1.05, 0);
    }
    updateCamera();

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(width, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    wrap.appendChild(renderer.domElement);

    // Lighting
    scene.add(new THREE.AmbientLight(0x94a3b8, 0.75));
    const cyanLight = new THREE.PointLight(0x38bdf8, 2.4, 32);
    cyanLight.position.set(6, 7, 6);
    scene.add(cyanLight);
    const rimLight = new THREE.PointLight(0x00f5d4, 1.8, 32);
    rimLight.position.set(-6, 5, -5);
    scene.add(rimLight);
    const alertLight = new THREE.PointLight(
      tireStatus === 'Healthy' ? 0x38bdf8 : 0xff3b5c,
      tireStatus === 'Healthy' ? 1.0 : 2.6,
      12
    );
    alertLight.position.set(-2.2, 1.2, 2.2);
    scene.add(alertLight);

    const grid = new THREE.GridHelper(22, 32, 0x1e3a5f, 0x0f1b2e);
    grid.position.y = -0.02;
    grid.material.opacity = 0.32;
    grid.material.transparent = true;
    scene.add(grid);

    const radarRing = new THREE.Mesh(
      new THREE.RingGeometry(4.65, 4.74, 72),
      new THREE.MeshBasicMaterial({
        color: 0x38bdf8,
        side: THREE.DoubleSide,
        transparent: true,
        opacity: 0.32,
      })
    );
    radarRing.rotation.x = -Math.PI / 2;
    radarRing.position.y = 0.01;
    scene.add(radarRing);

    function makeHoloPart(geo, hexColor, opacity = 0.16, wireOpacity = 0.85, emissiveInt = 0.24) {
      const group = new THREE.Group();
      const mat = new THREE.MeshPhongMaterial({
        color: hexColor,
        emissive: hexColor,
        emissiveIntensity: emissiveInt,
        transparent: true,
        opacity,
        shininess: 95,
        depthWrite: false,
      });
      group.add(new THREE.Mesh(geo, mat));

      const edges = new THREE.EdgesGeometry(geo);
      const line = new THREE.LineSegments(
        edges,
        new THREE.LineBasicMaterial({ color: hexColor, transparent: true, opacity: wireOpacity })
      );
      group.add(line);
      return { group, mat };
    }

    const truck = new THREE.Group();
    scene.add(truck);

    const engCol = colorFor(engineStatus);
    const tireCol = colorFor(tireStatus);
    const brakeCol = colorFor(brakeStatus);
    const battCol = colorFor(batteryStatus);

    // 1. Chassis Rails & Bumper
    [-0.68, 0.68].forEach((rz) => {
      const rail = makeHoloPart(new THREE.BoxGeometry(7.0, 0.16, 0.14), chassisColor, 0.24, 0.9);
      rail.group.position.set(-0.2, 0.66, rz);
      truck.add(rail.group);
    });
    const rearBumper = makeHoloPart(new THREE.BoxGeometry(0.16, 0.22, 1.95), chassisColor, 0.22, 0.9);
    rearBumper.group.position.set(-3.72, 0.62, 0);
    truck.add(rearBumper.group);

    // Fuel Tank & Battery Box
    const tankGeo = new THREE.CylinderGeometry(0.30, 0.30, 1.25, 20);
    tankGeo.rotateZ(Math.PI / 2);
    const fuelTank = makeHoloPart(tankGeo, '#00F5D4', 0.24, 0.92);
    fuelTank.group.position.set(0.25, 0.62, 0.88);
    truck.add(fuelTank.group);

    const battery = makeHoloPart(new THREE.BoxGeometry(0.78, 0.38, 0.38), battCol, 0.42, 0.95);
    battery.group.position.set(0.35, 0.66, -0.88);
    truck.add(battery.group);

    // 2. Cargo Box & Ribs
    const cargo = makeHoloPart(new THREE.BoxGeometry(4.55, 2.25, 2.15), chassisColor, 0.10, 0.78, 0.18);
    cargo.group.position.set(-1.35, 1.98, 0);
    truck.add(cargo.group);

    for (let rx = -3.1; rx <= 0.4; rx += 0.88) {
      const rib = makeHoloPart(new THREE.BoxGeometry(0.05, 2.26, 2.17), chassisColor, 0.05, 0.28);
      rib.group.position.set(rx, 1.98, 0);
      truck.add(rib.group);
    }

    // 3. Cab + Roof Fairing + Windshield + Grille + Headlights + Mirrors
    const cabMain = makeHoloPart(new THREE.BoxGeometry(1.85, 1.92, 2.04), chassisColor, 0.14, 0.92, 0.22);
    cabMain.group.position.set(2.02, 1.72, 0);
    truck.add(cabMain.group);

    const fairingGeo = new THREE.CylinderGeometry(0.18, 0.95, 1.55, 4);
    fairingGeo.rotateY(Math.PI / 4);
    fairingGeo.scale(1.15, 0.55, 1.35);
    const fairing = makeHoloPart(fairingGeo, chassisColor, 0.14, 0.85);
    fairing.group.position.set(1.82, 2.86, 0);
    truck.add(fairing.group);

    const windshield = makeHoloPart(new THREE.BoxGeometry(0.06, 0.78, 1.82), '#e0f2fe', 0.18, 0.95);
    windshield.group.position.set(2.94, 2.12, 0);
    windshield.group.rotation.z = 0.08;
    truck.add(windshield.group);

    for (let gy = 1.15; gy <= 1.55; gy += 0.13) {
      const slat = makeHoloPart(new THREE.BoxGeometry(0.05, 0.05, 1.25), '#bae6fd', 0.35, 0.9);
      slat.group.position.set(2.96, gy, 0);
      truck.add(slat.group);
    }
    const frontBumper = makeHoloPart(new THREE.BoxGeometry(0.32, 0.34, 2.08), chassisColor, 0.22, 0.95);
    frontBumper.group.position.set(2.88, 0.76, 0);
    truck.add(frontBumper.group);
    [-0.78, 0.78].forEach((hz) => {
      const hlight = makeHoloPart(new THREE.BoxGeometry(0.08, 0.16, 0.32), '#e0f2fe', 0.65, 1.0);
      hlight.group.position.set(3.02, 0.80, hz);
      truck.add(hlight.group);
    });
    [-1.14, 1.14].forEach((mz) => {
      const mirror = makeHoloPart(new THREE.BoxGeometry(0.14, 0.42, 0.10), chassisColor, 0.25, 0.9);
      mirror.group.position.set(2.75, 2.05, mz);
      truck.add(mirror.group);
    });

    // 4. Engine Core
    const engineGroup = new THREE.Group();
    engineGroup.position.set(2.26, 1.16, 0);
    truck.add(engineGroup);

    const engineBlock = makeHoloPart(new THREE.BoxGeometry(0.95, 0.62, 0.72), engCol, 0.46, 1.0, 0.45);
    engineGroup.add(engineBlock.group);

    const valveCover = makeHoloPart(new THREE.BoxGeometry(0.84, 0.18, 0.52), engCol, 0.55, 1.0, 0.55);
    valveCover.group.position.set(0, 0.40, 0);
    engineGroup.add(valveCover.group);

    const fanGeo = new THREE.CylinderGeometry(0.28, 0.28, 0.12, 18);
    fanGeo.rotateZ(Math.PI / 2);
    const engineFan = makeHoloPart(fanGeo, engCol, 0.55, 1.0, 0.5);
    engineFan.group.position.set(0.54, 0.02, 0);
    engineGroup.add(engineFan.group);

    // 5. Wheels, Tandem Dual Axles & Brake Calipers
    const rearWheelMats = [];
    function buildWheelAssembly(wx, wy, wz, wheelColor, isDual) {
      const offsets = isDual ? [0, wz > 0 ? -0.28 : 0.28] : [0];
      offsets.forEach((dz) => {
        const tireGeo = new THREE.CylinderGeometry(0.54, 0.54, 0.24, 28);
        tireGeo.rotateX(Math.PI / 2);
        const tire = makeHoloPart(tireGeo, wheelColor, 0.36, 0.96, 0.35);
        tire.group.position.set(wx, wy, wz + dz);
        truck.add(tire.group);

        const hubGeo = new THREE.CylinderGeometry(0.27, 0.27, 0.26, 16);
        hubGeo.rotateX(Math.PI / 2);
        const hub = makeHoloPart(hubGeo, wheelColor, 0.28, 0.95, 0.4);
        hub.group.position.set(wx, wy, wz + dz);
        truck.add(hub.group);

        if (isDual) rearWheelMats.push(tire.mat);
      });

      const cal = makeHoloPart(new THREE.BoxGeometry(0.22, 0.28, 0.26), brakeCol, 0.52, 0.95);
      cal.group.position.set(wx, wy, wz * 0.78);
      truck.add(cal.group);
    }

    const frontTireColor = tireStatus === 'Critical' ? chassisColor : tireCol;
    buildWheelAssembly(2.22, 0.54, 0.98, frontTireColor, false);
    buildWheelAssembly(2.22, 0.54, -0.98, frontTireColor, false);
    buildWheelAssembly(-1.45, 0.54, 1.02, tireCol, true);
    buildWheelAssembly(-1.45, 0.54, -1.02, tireCol, true);
    buildWheelAssembly(-2.68, 0.54, 1.02, tireCol, true);
    buildWheelAssembly(-2.68, 0.54, -1.02, tireCol, true);

    // 6. Data-Stream Particles
    const flowParticles = [];
    let streamCurve = null;
    if (showDataStream) {
      streamCurve = new THREE.CatmullRomCurve3(
        [
          new THREE.Vector3(-4.2, 0.35, 1.55),
          new THREE.Vector3(-2.1, 0.55, 1.65),
          new THREE.Vector3(0.4, 0.68, 1.55),
          new THREE.Vector3(2.4, 1.2, 1.35),
          new THREE.Vector3(3.4, 1.45, 0.0),
          new THREE.Vector3(2.4, 1.2, -1.35),
          new THREE.Vector3(0.4, 0.68, -1.55),
          new THREE.Vector3(-2.1, 0.55, -1.65),
        ],
        true
      );

      const streamTube = new THREE.Mesh(
        new THREE.TubeGeometry(streamCurve, 96, 0.035, 8, true),
        new THREE.MeshBasicMaterial({ color: 0x00f5d4, transparent: true, opacity: 0.22 })
      );
      scene.add(streamTube);

      const pGeo = new THREE.SphereGeometry(0.065, 8, 8);
      for (let i = 0; i < 64; i += 1) {
        const pCol =
          i % 5 === 0 && tireStatus !== 'Healthy' ? 0xff3b5c : i % 2 === 0 ? 0x00f5d4 : 0x38bdf8;
        const pMat = new THREE.MeshBasicMaterial({ color: pCol, transparent: true, opacity: 0.92 });
        const pMesh = new THREE.Mesh(pGeo, pMat);
        scene.add(pMesh);
        flowParticles.push({ mesh: pMesh, t: i / 64, speed: 0.11 + (i % 4) * 0.02 });
      }
    }

    // 7. Leader-Line Callouts
    const calloutDefs = [
      {
        text: engineLabel,
        color: engCol,
        anchor3D: new THREE.Vector3(2.45, 1.65, 0.25),
        offsetX: 68,
        offsetY: -78,
      },
      {
        text: tireLabel,
        color: tireCol,
        anchor3D: new THREE.Vector3(-2.05, 0.58, 1.05),
        offsetX: -88,
        offsetY: 56,
      },
    ];

    const calloutEls = calloutDefs.map((def) => {
      const box = document.createElement('div');
      box.style.position = 'absolute';
      box.style.pointerEvents = 'none';
      box.style.background = 'rgba(6, 9, 19, 0.86)';
      box.style.backdropFilter = 'blur(8px)';
      box.style.borderRadius = '7px';
      box.style.padding = '4px 9px';
      box.style.fontFamily = "'JetBrains Mono', monospace";
      box.style.fontSize = '10.5px';
      box.style.fontWeight = '700';
      box.style.lineHeight = '1.3';
      box.style.whiteSpace = 'nowrap';
      box.style.boxShadow = '0 4px 16px rgba(0,0,0,0.65)';
      box.style.border = `1px solid ${def.color}`;
      box.style.color = def.color;
      def.text.split('\n').forEach((line, idx) => {
        if (idx > 0) box.appendChild(document.createElement('br'));
        box.appendChild(document.createTextNode(line));
      });
      calloutLayer.appendChild(box);

      const poly = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
      poly.setAttribute('fill', 'none');
      poly.setAttribute('stroke', def.color);
      poly.setAttribute('stroke-width', '1.6');
      poly.setAttribute('stroke-opacity', '0.88');
      svgEl.appendChild(poly);

      const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      dot.setAttribute('r', '4');
      dot.setAttribute('fill', def.color);
      svgEl.appendChild(dot);

      return { def, box, poly, dot };
    });

    camPresetRef.current = (name) => {
      if (name === 'iso') {
        targetSpherical = { radius: 11.4, theta: 0.78, phi: 1.12 };
        autoRotate = true;
      } else if (name === 'side') {
        targetSpherical = { radius: 11.6, theta: 0.02, phi: 1.42 };
        autoRotate = false;
      } else {
        targetSpherical = { radius: 12.6, theta: 0.0, phi: 0.30 };
        autoRotate = false;
      }
      setCamMode(name);
    };

    let isDragging = false;
    let prevX = 0;
    let prevY = 0;

    const onPointerDown = (e) => {
      if (e.target.closest('.twin-hud-controls')) return;
      isDragging = true;
      autoRotate = false;
      prevX = e.clientX;
      prevY = e.clientY;
    };
    const onPointerUp = () => {
      isDragging = false;
    };
    const onPointerMove = (e) => {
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
    };
    const onWheel = (e) => {
      e.preventDefault();
      targetSpherical.radius = Math.max(6.8, Math.min(17.5, targetSpherical.radius + e.deltaY * 0.007));
      spherical.radius = targetSpherical.radius;
      updateCamera();
    };
    const onResize = () => {
      const nw = wrap.clientWidth;
      const nh = wrap.clientHeight;
      if (nw && nh) {
        camera.aspect = nw / nh;
        camera.updateProjectionMatrix();
        renderer.setSize(nw, nh);
      }
    };

    wrap.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointerup', onPointerUp);
    window.addEventListener('pointermove', onPointerMove);
    wrap.addEventListener('wheel', onWheel, { passive: false });
    window.addEventListener('resize', onResize);

    let animId = 0;
    let lastTime = performance.now();
    let elapsed = 0;

    function animate(now) {
      animId = requestAnimationFrame(animate);
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;
      elapsed += dt;

      const mult = flowRef.current;
      if (autoRotate && !isDragging) {
        targetSpherical.theta += dt * 0.18 * mult;
      }
      spherical.radius += (targetSpherical.radius - spherical.radius) * 0.12;
      spherical.theta += (targetSpherical.theta - spherical.theta) * 0.12;
      spherical.phi += (targetSpherical.phi - spherical.phi) * 0.12;
      updateCamera();

      engineFan.group.rotation.x += dt * 6.5 * mult;
      radarRing.rotation.z += dt * 0.35 * mult;

      const pulse = 0.25 + 0.22 * Math.sin(elapsed * 4.5);
      engineBlock.mat.emissiveIntensity = engineStatus === 'Healthy' ? 0.38 : 0.55 + pulse;
      if (tireStatus !== 'Healthy') {
        rearWheelMats.forEach((m) => {
          m.emissiveIntensity = 0.45 + pulse;
        });
      }

      if (flowParticles.length > 0 && streamCurve) {
        flowParticles.forEach((fp) => {
          fp.t = (fp.t + dt * fp.speed * mult) % 1.0;
          fp.mesh.position.copy(streamCurve.getPointAt(fp.t));
        });
      }

      const cw = wrap.clientWidth || width;
      const ch = wrap.clientHeight || h;
      calloutEls.forEach(({ def, box, poly, dot }) => {
        const v = def.anchor3D.clone().project(camera);
        if (v.z > 1) {
          box.style.display = 'none';
          poly.style.display = 'none';
          dot.style.display = 'none';
        } else {
          box.style.display = 'block';
          poly.style.display = 'block';
          dot.style.display = 'block';

          const ax = (v.x * 0.5 + 0.5) * cw;
          const ay = (-v.y * 0.5 + 0.5) * ch;
          const elbowX = Math.max(16, Math.min(cw - 16, ax + def.offsetX * 0.45));
          const elbowY = Math.max(66, Math.min(ch - 46, ay + def.offsetY));
          const endX = Math.max(18, Math.min(cw - 160, ax + def.offsetX));

          dot.setAttribute('cx', ax.toFixed(1));
          dot.setAttribute('cy', ay.toFixed(1));
          poly.setAttribute(
            'points',
            `${ax.toFixed(1)},${ay.toFixed(1)} ${elbowX.toFixed(1)},${elbowY.toFixed(1)} ${endX.toFixed(1)},${elbowY.toFixed(1)}`
          );
          box.style.left = `${def.offsetX >= 0 ? endX + 4 : Math.max(10, endX - 155)}px`;
          box.style.top = `${elbowY - 16}px`;
        }
      });

      renderer.render(scene, camera);
    }

    animId = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(animId);
      wrap.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('pointermove', onPointerMove);
      wrap.removeEventListener('wheel', onWheel);
      window.removeEventListener('resize', onResize);
      if (renderer.domElement.parentNode === wrap) {
        wrap.removeChild(renderer.domElement);
      }
      renderer.dispose();
    };
  }, [
    engineStatus,
    tireStatus,
    brakeStatus,
    batteryStatus,
    overallHealth,
    chassisColor,
    engineLabel,
    tireLabel,
    height,
    showDataStream,
  ]);

  const handleFlow = (mode) => {
    flowRef.current = mode === '2x' ? 2.4 : 1.0;
    setFlowMode(mode);
  };

  const handleCam = (preset) => {
    if (camPresetRef.current) camPresetRef.current(preset);
  };

  const readinessColor = overallHealth === 'Fit' ? '#00F5D4' : '#FF3B5C';

  return (
    <div
      ref={wrapRef}
      style={{
        height,
        position: 'relative',
        borderRadius: 14,
        border: '1px solid rgba(56, 189, 248, 0.28)',
        background: 'radial-gradient(circle at 50% 45%, #0c182c 0%, #060913 78%)',
        color: '#F8FAFC',
        overflow: 'hidden',
        cursor: 'grab',
        userSelect: 'none',
      }}
    >
      <div
        style={{
          position: 'absolute',
          top: 10,
          left: 12,
          right: 12,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 8,
          flexWrap: 'wrap',
          zIndex: 20,
          pointerEvents: 'none',
        }}
      >
        <div
          style={{
            pointerEvents: 'auto',
            background: 'rgba(6, 9, 19, 0.82)',
            backdropFilter: 'blur(12px)',
            border: '1px solid rgba(56, 189, 248, 0.30)',
            borderRadius: 10,
            padding: '6px 11px',
          }}
        >
          <div className="mono-font" style={{ fontWeight: 800, letterSpacing: '0.08em', color: '#00F5D4', fontSize: 11 }}>
            {titlePrefix} // {vehicle.reg_no || 'KA-51-EF-9012'}
          </div>
          <div style={{ color: '#CBD5E1', fontSize: 10.5, marginTop: 2 }}>
            {vehicle.model || 'Heavy Telematics Carrier'} ({vehicle.vehicle_type || 'Heavy Truck'}) • Fuel {fuelPct}% • {odoKm} km
          </div>
        </div>

        <div
          className="twin-hud-controls"
          style={{
            pointerEvents: 'auto',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            flexWrap: 'wrap',
            background: 'rgba(6, 9, 19, 0.84)',
            backdropFilter: 'blur(12px)',
            border: '1px solid rgba(56, 189, 248, 0.28)',
            borderRadius: 10,
            padding: '5px 9px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span className="mono-font" style={{ fontSize: 9.5, color: '#64748B', letterSpacing: '0.08em' }}>
              FLOW
            </span>
            <button
              type="button"
              onClick={() => handleFlow('1x')}
              style={{
                background: flowMode === '1x' ? 'rgba(0, 245, 212, 0.16)' : 'rgba(15, 23, 42, 0.88)',
                color: flowMode === '1x' ? '#00F5D4' : '#CBD5E1',
                border: `1px solid ${flowMode === '1x' ? '#00F5D4' : 'rgba(148,163,184,0.24)'}`,
                borderRadius: 6,
                padding: '3px 8px',
                fontSize: 10.5,
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              1x
            </button>
            <button
              type="button"
              onClick={() => handleFlow('2x')}
              style={{
                background: flowMode === '2x' ? 'rgba(0, 245, 212, 0.16)' : 'rgba(15, 23, 42, 0.88)',
                color: flowMode === '2x' ? '#00F5D4' : '#CBD5E1',
                border: `1px solid ${flowMode === '2x' ? '#00F5D4' : 'rgba(148,163,184,0.24)'}`,
                borderRadius: 6,
                padding: '3px 8px',
                fontSize: 10.5,
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              2x Surge
            </button>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span className="mono-font" style={{ fontSize: 9.5, color: '#64748B', letterSpacing: '0.08em' }}>
              CAM
            </span>
            {[
              { id: 'iso', label: 'Isometric' },
              { id: 'side', label: 'Side' },
              { id: 'top', label: 'Top' },
            ].map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => handleCam(c.id)}
                style={{
                  background: camMode === c.id ? 'rgba(0, 245, 212, 0.16)' : 'rgba(15, 23, 42, 0.88)',
                  color: camMode === c.id ? '#00F5D4' : '#CBD5E1',
                  border: `1px solid ${camMode === c.id ? '#00F5D4' : 'rgba(148,163,184,0.24)'}`,
                  borderRadius: 6,
                  padding: '3px 8px',
                  fontSize: 10.5,
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                {c.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <svg
        ref={svgRef}
        style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none', zIndex: 11 }}
      />
      <div
        ref={calloutRef}
        style={{ position: 'absolute', inset: 0, pointerEvents: 'none', zIndex: 12 }}
      />

      <div
        style={{
          position: 'absolute',
          bottom: 10,
          left: 12,
          right: 12,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 6,
          pointerEvents: 'none',
          zIndex: 15,
          fontSize: 10.5,
          color: '#94A3B8',
        }}
      >
        <div
          style={{
            display: 'flex',
            gap: 10,
            flexWrap: 'wrap',
            alignItems: 'center',
            background: 'rgba(6, 9, 19, 0.80)',
            padding: '4px 10px',
            borderRadius: 8,
            border: '1px solid rgba(148, 163, 184, 0.20)',
          }}
        >
          <span>
            <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: '#38BDF8', marginRight: 4 }} />
            Nominal
          </span>
          <span>
            <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: '#FFB703', marginRight: 4 }} />
            Warning
          </span>
          <span>
            <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: '#FF3B5C', marginRight: 4 }} />
            Critical
          </span>
          <span
            className="mono-font"
            style={{
              padding: '2px 9px',
              borderRadius: 999,
              fontWeight: 700,
              fontSize: 10,
              letterSpacing: '0.08em',
              background: 'rgba(6, 9, 19, 0.86)',
              border: `1px solid ${readinessColor}`,
              color: readinessColor,
            }}
          >
            READINESS: {overallHealth.toUpperCase()}
          </span>
        </div>
        <div
          style={{
            background: 'rgba(6, 9, 19, 0.78)',
            padding: '4px 9px',
            borderRadius: 7,
            border: '1px solid rgba(148, 163, 184, 0.16)',
          }}
        >
          Drag to Orbit • Scroll to Zoom
        </div>
      </div>
    </div>
  );
}
