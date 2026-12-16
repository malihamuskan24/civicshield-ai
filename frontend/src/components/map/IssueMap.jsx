import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";

const STATUS_COLORS = {
  open: "#ef4444",
  in_progress: "#f59e0b",
  resolved: "#10b981",
  duplicate: "#64748b",
  rejected: "#94a3b8",
};

export default function IssueMap({ issues = [], center = [17.3850, 78.4867], zoom = 12 }) {
  return (
    <div className="h-[520px] w-full overflow-hidden rounded-xl border border-slate-200 shadow-sm">
      <MapContainer center={center} zoom={zoom} scrollWheelZoom={true}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {issues.map((issue) => (
          <CircleMarker
            key={issue.id}
            center={[issue.latitude, issue.longitude]}
            radius={9}
            pathOptions={{
              color: "#ffffff",
              weight: 2,
              fillColor: STATUS_COLORS[issue.status] || "#2563eb",
              fillOpacity: 0.9,
            }}
          >
            <Popup>
              <div className="space-y-1 text-sm">
                <p className="font-semibold text-slate-900">{issue.title}</p>
                <p className="text-xs text-slate-600">
                  {issue.category} · <span className="uppercase">{issue.status}</span>
                </p>
                {issue.tracking_code && (
                  <p className="font-mono text-xs text-blue-600">{issue.tracking_code}</p>
                )}
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
