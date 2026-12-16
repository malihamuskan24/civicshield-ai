import { CircleMarker, MapContainer, TileLayer, useMapEvents } from "react-leaflet";

const HYDERABAD_CENTER = [17.3850, 78.4867];
const DEFAULT_ZOOM = 12;

function ClickHandler({ onSelect }) {
  useMapEvents({
    click(event) {
      onSelect(event.latlng.lat, event.latlng.lng);
    },
  });
  return null;
}

export default function LocationPicker({ latitude, longitude, onChange }) {
  const hasSelection = typeof latitude === "number" && typeof longitude === "number";

  return (
    <div className="space-y-2">
      <div className="h-72 w-full overflow-hidden rounded-xl border border-slate-300 shadow-sm">
        <MapContainer center={HYDERABAD_CENTER} zoom={DEFAULT_ZOOM} scrollWheelZoom={true}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <ClickHandler onSelect={onChange} />
          {hasSelection && (
            <CircleMarker
              center={[latitude, longitude]}
              radius={10}
              pathOptions={{
                color: "#ffffff",
                weight: 2.5,
                fillColor: "#2563eb",
                fillOpacity: 0.95,
              }}
            />
          )}
        </MapContainer>
      </div>

      <p className="text-xs text-slate-600">
        {hasSelection ? (
          <span>
            Selected pin:{" "}
            <span className="font-mono font-medium text-slate-900">
              {latitude.toFixed(5)}, {longitude.toFixed(5)}
            </span>{" "}
            (click anywhere on the map to adjust)
          </span>
        ) : (
          "Click anywhere on the Hyderabad map to mark the exact issue location."
        )}
      </p>
    </div>
  );
}
