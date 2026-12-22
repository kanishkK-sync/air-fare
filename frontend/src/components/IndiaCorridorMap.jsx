import { useEffect, useMemo, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { MapPin, RotateCcw } from 'lucide-react';

const EMPTY_TILE_PNG =
  'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=';

// Lightweight India mainland outline so the map stays legible even offline
const INDIA_OUTLINE_GEOJSON = {
  type: 'Feature',
  geometry: {
    type: 'Polygon',
    coordinates: [[
      [68.2, 23.7], [69.0, 22.3], [70.5, 20.8], [72.6, 20.5], [72.8, 19.0],
      [73.3, 17.0], [74.1, 15.0], [75.0, 12.8], [76.2, 10.0], [77.5, 8.1],
      [78.2, 8.8], [79.8, 10.4], [80.3, 13.1], [80.1, 15.5], [82.2, 16.9],
      [84.8, 19.1], [86.9, 20.7], [88.2, 21.7], [89.0, 22.5], [88.9, 25.2],
      [91.5, 25.2], [93.5, 26.8], [96.0, 28.0], [95.0, 29.2], [92.0, 27.9],
      [88.8, 27.8], [86.5, 26.7], [83.2, 27.5], [80.0, 29.9], [78.6, 31.4],
      [77.0, 33.8], [74.8, 34.8], [73.9, 32.8], [74.6, 30.8], [71.2, 27.5],
      [70.2, 25.1], [68.2, 23.7],
    ]],
  },
};

const RISK_STYLES = {
  normal: { color: '#0067d9', label: 'Normal', pillClass: 'bg-[#eff6ff] text-[#0052b3]' },
  elevated: { color: '#d97706', label: 'Elevated (CV > 4%)', pillClass: 'bg-[#fffbeb] text-[#9a5200]' },
  surge: { color: '#d92d53', label: 'Surge (> +10% / >2σ)', pillClass: 'bg-[#fff1f2] text-[#b8143a]' },
};

function buildCurvedArc(lat1, lng1, lat2, lng2, steps = 24) {
  const midLat = (lat1 + lat2) / 2;
  const midLng = (lng1 + lng2) / 2;
  const dLat = lat2 - lat1;
  const dLng = lng2 - lng1;
  const norm = Math.hypot(dLat, dLng) || 1;
  const offset = norm * 0.14;
  // Gentle perpendicular control point so hub-spoke corridors separate cleanly
  const ctrlLat = midLat + (-dLng / norm) * offset;
  const ctrlLng = midLng + (dLat / norm) * offset;

  const pts = [];
  for (let i = 0; i <= steps; i += 1) {
    const t = i / steps;
    const oneMinus = 1 - t;
    const lat = oneMinus * oneMinus * lat1 + 2 * oneMinus * t * ctrlLat + t * t * lat2;
    const lng = oneMinus * oneMinus * lng1 + 2 * oneMinus * t * ctrlLng + t * t * lng2;
    pts.push([lat, lng]);
  }
  return pts;
}

export default function IndiaCorridorMap({ corridors = [], selectedRoute, onSelectRoute }) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const layerGroupRef = useRef(null);

  const uniqueAirports = useMemo(() => {
    const map = new Map();
    for (const c of corridors) {
      if (!map.has(c.origin_code)) {
        map.set(c.origin_code, { code: c.origin_code, city: c.origin_city, lat: c.origin_lat, lng: c.origin_lng });
      }
      if (!map.has(c.dest_code)) {
        map.set(c.dest_code, { code: c.dest_code, city: c.dest_city, lat: c.dest_lat, lng: c.dest_lng });
      }
    }
    return Array.from(map.values());
  }, [corridors]);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return undefined;

    const map = L.map(mapContainerRef.current, {
      center: [21.3, 79.2],
      zoom: 5,
      minZoom: 4,
      maxZoom: 8,
      scrollWheelZoom: false,
      zoomControl: true,
    });

    // Offline-safe CartoDB Positron light tiles
    L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
      attribution: '© OpenStreetMap · CARTO',
      subdomains: 'abcd',
      maxZoom: 12,
      errorTileUrl: EMPTY_TILE_PNG,
    }).addTo(map);

    L.geoJSON(INDIA_OUTLINE_GEOJSON, {
      style: {
        color: '#cbd5e1',
        weight: 1.5,
        fillColor: '#ffffff',
        fillOpacity: 0.45,
      },
      interactive: false,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  // Re-render corridors & airports when data or selection changes
  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group) return;
    group.clearLayers();

    for (const c of corridors) {
      const style = RISK_STYLES[c.risk_level] || RISK_STYLES.normal;
      const isSelected = selectedRoute === c.route_code;
      const baseWeight = 2.4 + c.basket_weight * 14 + (c.risk_level === 'surge' ? 1.2 : 0);
      const arcPoints = buildCurvedArc(c.origin_lat, c.origin_lng, c.dest_lat, c.dest_lng);

      if (isSelected) {
        L.polyline(arcPoints, {
          color: style.color,
          weight: baseWeight + 6,
          opacity: 0.25,
          interactive: false,
        }).addTo(group);
      }

      const line = L.polyline(arcPoints, {
        color: style.color,
        weight: isSelected ? baseWeight + 1.5 : baseWeight,
        opacity: selectedRoute && selectedRoute !== 'NATIONAL' && !isSelected ? 0.35 : 0.88,
        lineCap: 'round',
        className: `corridor-line-${c.route_code}`,
      }).addTo(group);

      const tooltipHtml = `
        <div style="min-width:175px;font-size:12px;line-height:1.45;">
          <div style="font-weight:700;color:#181a1f;">${c.route_code} · ${c.origin_city} → ${c.dest_city}</div>
          <div style="margin-top:4px;color:#555c68;">Median Fare: <strong style="color:#181a1f;">₹${c.median_fare_inr.toLocaleString('en-IN')}</strong></div>
          <div style="color:#555c68;">CPI Index: <strong style="color:#181a1f;">${c.index_value.toFixed(2)}</strong> (${c.delta_7d_pct >= 0 ? '+' : ''}${c.delta_7d_pct.toFixed(2)}% 7d)</div>
          <div style="color:#555c68;">Volatility (CV): <strong style="color:#181a1f;">${c.volatility_cv.toFixed(2)}%</strong></div>
        </div>
      `;
      line.bindTooltip(tooltipHtml, { sticky: true, className: 'vayu-map-tooltip' });
      line.on('click', () => {
        onSelectRoute(selectedRoute === c.route_code ? 'NATIONAL' : c.route_code);
      });
    }

    for (const ap of uniqueAirports) {
      const marker = L.circleMarker([ap.lat, ap.lng], {
        radius: 5.5,
        color: '#181a1f',
        weight: 1.5,
        fillColor: '#ffffff',
        fillOpacity: 1,
      }).addTo(group);

      marker.bindTooltip(`<strong>${ap.code}</strong> · ${ap.city}`, {
        direction: 'top',
        offset: [0, -6],
        className: 'vayu-map-tooltip',
      });
    }
  }, [corridors, uniqueAirports, selectedRoute, onSelectRoute]);

  return (
    <section className="glass-card p-6" aria-label="Interactive India aviation corridor map">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <MapPin className="h-4 w-4 text-[#0052b3]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[#181a1f]">
              India Domestic Aviation Corridor Map
            </h2>
            {selectedRoute && selectedRoute !== 'NATIONAL' && (
              <button
                type="button"
                onClick={() => onSelectRoute('NATIONAL')}
                className="inline-flex items-center gap-1 rounded-full bg-[#0067d9] px-2.5 py-0.5 text-xs font-semibold text-white transition hover:bg-[#0052b3]"
              >
                <RotateCcw className="h-3 w-3" aria-hidden="true" />
                Reset to National Basket ({selectedRoute})
              </button>
            )}
          </div>
          <p className="text-xs text-[#555c68]">
            Hover any corridor for live fare &amp; CV stats; click to filter the Airfare CPI Trajectory chart
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#eff6ff] px-2.5 py-1 text-[#0052b3]">
            <span className="h-2 w-2 rounded-full bg-[#0067d9]" aria-hidden="true" />
            Normal
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#fffbeb] px-2.5 py-1 text-[#9a5200]">
            <span className="h-2 w-2 rounded-full bg-[#d97706]" aria-hidden="true" />
            Elevated (CV &gt; 4%)
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#fff1f2] px-2.5 py-1 text-[#b8143a]">
            <span className="h-2 w-2 rounded-full bg-[#d92d53]" aria-hidden="true" />
            Surge (&gt; +10% / &gt;2σ)
          </span>
        </div>
      </div>

      <div
        ref={mapContainerRef}
        data-testid="india-corridor-map"
        aria-label="Leaflet map of 10 Indian aviation corridors"
        className="mt-4 h-[420px] w-full overflow-hidden rounded-2xl border border-[#e2e5ea]"
      />

      {/* Keyboard-accessible corridor selector strip synchronized with the Leaflet map */}
      <div className="mt-3.5 flex flex-wrap items-center gap-2" role="group" aria-label="Quick select aviation corridor">
        {corridors.map((c) => {
          const isSelected = selectedRoute === c.route_code;
          const style = RISK_STYLES[c.risk_level] || RISK_STYLES.normal;
          return (
            <button
              key={c.route_code}
              type="button"
              data-testid={`map-corridor-chip-${c.route_code}`}
              onClick={() => onSelectRoute(isSelected ? 'NATIONAL' : c.route_code)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold transition ${
                isSelected
                  ? 'border-[#0067d9] bg-[#0067d9] text-white shadow-xs'
                  : 'border-[#e2e5ea] bg-white/90 text-[#181a1f] hover:bg-[#f3f4f6]'
              }`}
            >
              <span
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: isSelected ? '#ffffff' : style.color }}
                aria-hidden="true"
              />
              <span>{c.route_code}</span>
              <span className={`tabular-nums text-[11px] ${isSelected ? 'text-white/90' : 'text-[#555c68]'}`}>
                {c.index_value.toFixed(1)}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
