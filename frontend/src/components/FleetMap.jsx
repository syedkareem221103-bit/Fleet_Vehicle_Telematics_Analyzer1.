import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function vehicleColor(status, health) {
  if (health === 'Unfit' || status === 'Maintenance') return '#FF3B5C';
  if (status === 'Active') return '#00F5D4';
  return '#FFB703';
}

export default function FleetMap({
  mode = 'radar',
  vehicles = [],
  trips = [],
  routeArc = null,
  points = [],
  pointColor = '#0284C7',
  valueKey = 'metric',
  valueLabel = 'Value',
  height = 420,
}) {
  const mapElRef = useRef(null);
  const mapInstanceRef = useRef(null);

  useEffect(() => {
    const el = mapElRef.current;
    if (!el) return undefined;

    if (mapInstanceRef.current) {
      mapInstanceRef.current.remove();
      mapInstanceRef.current = null;
    }

    const map = L.map(el, {
      zoomControl: true,
      attributionControl: false,
    }).setView([15.3, 76.8], 5);

    mapInstanceRef.current = map;

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap',
      maxZoom: 18,
    }).addTo(map);

    const bounds = [];

    if (mode === 'radar') {
      vehicles.forEach((v) => {
        const lat = Number(v.lat);
        const lon = Number(v.lon);
        if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
        bounds.push([lat, lon]);
        const col = vehicleColor(v.operational_status, v.overall_health);

        L.circleMarker([lat, lon], {
          radius: 16,
          color: col,
          weight: 1,
          fillColor: col,
          fillOpacity: 0.16,
        }).addTo(map);

        L.circleMarker([lat, lon], {
          radius: 7,
          color: '#FFFFFF',
          weight: 1.5,
          fillColor: col,
          fillOpacity: 0.95,
        })
          .bindPopup(
            `<div style="font-family:Inter,sans-serif;font-size:12px;">
              <b>${escapeHtml(v.reg_no)}</b> (${escapeHtml(v.vehicle_type)})<br/>
              Model: ${escapeHtml(v.model)}<br/>
              Driver: ${escapeHtml(v.assigned_driver || 'Unassigned')}<br/>
              Status: <b>${escapeHtml(v.operational_status)}</b> | Health: <b>${escapeHtml(v.overall_health)}</b><br/>
              Fuel: ${escapeHtml(v.current_fuel_pct)}%
            </div>`
          )
          .addTo(map);
      });

      trips
        .filter((t) => t.trip_status === 'Assigned' || t.trip_status === 'In_Progress')
        .forEach((t) => {
          const oLat = Number(t.origin_lat);
          const oLon = Number(t.origin_lon);
          const dLat = Number(t.dest_lat);
          const dLon = Number(t.dest_lon);
          if (![oLat, oLon, dLat, dLon].every(Number.isFinite)) return;
          bounds.push([oLat, oLon], [dLat, dLon]);

          const midLat = (oLat + dLat) / 2 + Math.abs(oLon - dLon) * 0.12;
          const midLon = (oLon + dLon) / 2;

          L.polyline(
            [
              [oLat, oLon],
              [midLat, midLon],
              [dLat, dLon],
            ],
            {
              color: '#00F5D4',
              weight: 3.2,
              opacity: 0.9,
              dashArray: '6 5',
            }
          )
            .bindTooltip(
              `${escapeHtml(t.origin_name)} → ${escapeHtml(t.dest_name)} (${escapeHtml(t.vehicle_reg_no)})`
            )
            .addTo(map);
        });
    } else if (mode === 'route' && routeArc) {
      const oLat = Number(routeArc.origin_lat);
      const oLon = Number(routeArc.origin_lon);
      const dLat = Number(routeArc.dest_lat);
      const dLon = Number(routeArc.dest_lon);
      if ([oLat, oLon, dLat, dLon].every(Number.isFinite)) {
        bounds.push([oLat, oLon], [dLat, dLon]);

        const pathCoords =
          Array.isArray(routeArc.waypoints) && routeArc.waypoints.length >= 2
            ? routeArc.waypoints.map((w) => [Number(w.lat), Number(w.lon)])
            : [
                [oLat, oLon],
                [dLat, dLon],
              ];

        L.polyline(pathCoords, {
          color: '#00F5D4',
          weight: 4,
          opacity: 0.95,
        }).addTo(map);

        L.circleMarker([oLat, oLon], {
          radius: 9,
          color: '#FFFFFF',
          weight: 2,
          fillColor: '#00F5D4',
          fillOpacity: 1,
        })
          .bindPopup(`<b>Origin:</b> ${escapeHtml(routeArc.origin_name)}`)
          .addTo(map);

        L.circleMarker([dLat, dLon], {
          radius: 9,
          color: '#FFFFFF',
          weight: 2,
          fillColor: '#0EA5E9',
          fillOpacity: 1,
        })
          .bindPopup(`<b>Destination:</b> ${escapeHtml(routeArc.dest_name)}`)
          .addTo(map);
      }
    } else if (mode === 'points' && points.length > 0) {
      const maxVal = Math.max(
        1,
        ...points.map((p) => Number(p[valueKey] || 0)).filter(Number.isFinite)
      );
      points.forEach((p) => {
        const lat = Number(p.lat ?? p.vehicle_gps_latitude);
        const lon = Number(p.lon ?? p.vehicle_gps_longitude);
        if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
        bounds.push([lat, lon]);
        const val = Number(p[valueKey] ?? 1) || 0;
        const radius = 5 + Math.min(12, (Math.max(val, 0) / maxVal) * 12);
        const label = p.Vehicle_ID || p.label || 'Point';

        L.circleMarker([lat, lon], {
          radius,
          color: pointColor,
          weight: 1,
          fillColor: pointColor,
          fillOpacity: 0.72,
        })
          .bindPopup(
            `<div style="font-family:Inter,sans-serif;font-size:12px;">
              <b>${escapeHtml(label)}</b><br/>
              ${escapeHtml(valueLabel)}: ${escapeHtml(typeof val === 'number' ? val.toFixed(2) : val)}
            </div>`
          )
          .addTo(map);
      });
    }

    if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [32, 32], maxZoom: 11 });
    } else if (bounds.length === 1) {
      map.setView(bounds[0], 7);
    }

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, [mode, vehicles, trips, routeArc, points, pointColor, valueKey, valueLabel]);

  return (
    <div
      className="fleet-dark-map"
      style={{
        borderRadius: 14,
        overflow: 'hidden',
        border: '1px solid rgba(2, 132, 199, 0.28)',
        boxShadow: '0 8px 24px rgba(15, 23, 42, 0.12)',
        background: '#0b1220',
      }}
    >
      <div ref={mapElRef} style={{ width: '100%', height }} />
    </div>
  );
}
