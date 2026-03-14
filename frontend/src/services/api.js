/**
 * api.js — All server calls live here.
 * Uses relative URLs so Vite proxy handles routing in dev,
 * and VITE_API_URL override works for production deploys.
 */

// In dev: Vite proxy forwards /api → http://localhost:8000
// In prod: set VITE_API_URL=https://your-backend.com
const SERVER = import.meta.env.VITE_API_URL || "";

// Upload a document and get verification result
export async function uploadDocument(file, form, onProgress) {
  const data = new FormData();
  data.append("file",               file);
  data.append("application_id",     form.applicationId);
  data.append("document_type_hint", form.documentTypeHint || "auto");
  data.append("applicant_name",     form.applicantName    || "");
  data.append("applicant_dob",      form.applicantDob     || "");
  data.append("applicant_father",   form.applicantFather  || "");
  data.append("applicant_state",    form.applicantState   || "");
  data.append("applicant_district", form.applicantDistrict || "");

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${SERVER}/api/upload/document`);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    };

    xhr.onload = () => {
      try {
        const body = JSON.parse(xhr.responseText);
        if (xhr.status >= 200 && xhr.status < 300) resolve(body);
        else reject(body);
      } catch {
        reject({ error: `Server error ${xhr.status}` });
      }
    };

    xhr.onerror = () => reject({ error: "Cannot reach server. Is the backend running?" });
    xhr.send(data);
  });
}

export async function fetchReports(status = null) {
  const url = status
    ? `${SERVER}/api/verification/reports?status=${status}`
    : `${SERVER}/api/verification/reports`;
  const r = await fetch(url);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchReport(documentId) {
  const r = await fetch(`${SERVER}/api/verification/report/${documentId}`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function submitReview(documentId, payload) {
  const r = await fetch(`${SERVER}/api/verification/report/${documentId}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ officer_id: payload.officerId, decision: payload.decision, notes: payload.notes }),
  });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function verifyRecord(documentHash) {
  const r = await fetch(`${SERVER}/api/verification/blockchain/${documentHash}`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchStats() {
  const r = await fetch(`${SERVER}/api/verification/stats`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
