import { useEffect, useState } from "react";
import { ISSUE_CATEGORIES, submitIssue } from "../../api/publicApi.js";
import LocationPicker from "../map/LocationPicker.jsx";

export default function ReportForm({ onSuccess }) {
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState(ISSUE_CATEGORIES[0]);
  const [description, setDescription] = useState("");
  const [addressText, setAddressText] = useState("");
  const [reporterName, setReporterName] = useState("");
  const [reporterContact, setReporterContact] = useState("");
  const [latitude, setLatitude] = useState(null);
  const [longitude, setLongitude] = useState(null);
  const [photoFile, setPhotoFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!photoFile) {
      setPreviewUrl("");
      return undefined;
    }
    const url = URL.createObjectURL(photoFile);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [photoFile]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (latitude === null || longitude === null) {
      setError("Please click on the Hyderabad map to select the issue location.");
      return;
    }
    if (!photoFile) {
      setError("Please upload a photo of the civic issue.");
      return;
    }

    const formData = new FormData();
    formData.append("title", title.trim());
    formData.append("category", category);
    formData.append("description", description.trim());
    formData.append("latitude", String(latitude));
    formData.append("longitude", String(longitude));
    formData.append("photo", photoFile);

    if (addressText.trim()) formData.append("address_text", addressText.trim());
    if (reporterName.trim()) formData.append("reporter_name", reporterName.trim());
    if (reporterContact.trim()) formData.append("reporter_contact", reporterContact.trim());

    setSubmitting(true);
    try {
      const created = await submitIssue(formData);
      onSuccess(created);
    } catch (err) {
      setError(err.message || "Failed to submit issue. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="issue-title" className="block text-sm font-medium text-slate-700">
            Issue Title <span className="text-red-500">*</span>
          </label>
          <input
            id="issue-title"
            type="text"
            required
            minLength={3}
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Large pothole near Abids Circle"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>

        <div>
          <label htmlFor="issue-category" className="block text-sm font-medium text-slate-700">
            Category <span className="text-red-500">*</span>
          </label>
          <select
            id="issue-category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          >
            {ISSUE_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="issue-address" className="block text-sm font-medium text-slate-700">
            Landmark / Street (optional)
          </label>
          <input
            id="issue-address"
            type="text"
            maxLength={255}
            value={addressText}
            onChange={(e) => setAddressText(e.target.value)}
            placeholder="e.g., Opposite GPO, Abids"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
      </div>

      <div>
        <label htmlFor="issue-description" className="block text-sm font-medium text-slate-700">
          Description <span className="text-red-500">*</span>
        </label>
        <textarea
          id="issue-description"
          required
          minLength={5}
          maxLength={3000}
          rows={4}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Describe the issue clearly so municipal teams can locate and resolve it."
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
        />
      </div>

      <div>
        <label htmlFor="issue-photo" className="block text-sm font-medium text-slate-700">
          Photo Evidence (JPG, PNG, WebP) <span className="text-red-500">*</span>
        </label>
        <input
          id="issue-photo"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          onChange={(e) => setPhotoFile(e.target.files?.[0] || null)}
          className="mt-1 block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-blue-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-blue-700 hover:file:bg-blue-100"
        />
        {previewUrl && (
          <img
            src={previewUrl}
            alt="Selected issue preview"
            className="mt-3 max-h-56 rounded-lg border border-slate-200 object-cover"
          />
        )}
      </div>

      <div>
        <span className="mb-1 block text-sm font-medium text-slate-700">
          Pin Location on Hyderabad Map <span className="text-red-500">*</span>
        </span>
        <LocationPicker
          latitude={latitude}
          longitude={longitude}
          onChange={(lat, lng) => {
            setLatitude(lat);
            setLongitude(lng);
          }}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="reporter-name" className="block text-sm font-medium text-slate-700">
            Your Name (optional)
          </label>
          <input
            id="reporter-name"
            type="text"
            maxLength={120}
            value={reporterName}
            onChange={(e) => setReporterName(e.target.value)}
            placeholder="Anonymous if left blank"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
        <div>
          <label htmlFor="reporter-contact" className="block text-sm font-medium text-slate-700">
            Phone or Email (optional)
          </label>
          <input
            id="reporter-contact"
            type="text"
            maxLength={160}
            value={reporterContact}
            onChange={(e) => setReporterContact(e.target.value)}
            placeholder="Optional contact for updates"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
      </div>

      <button
        type="submit"
        disabled={submitting}
        className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {submitting ? "Submitting Report..." : "Submit Civic Issue"}
      </button>
    </form>
  );
}
