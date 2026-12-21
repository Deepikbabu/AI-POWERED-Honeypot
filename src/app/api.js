// Where the pages will get real data from the FastAPI backend.
// Today every page uses SYNTHETIC demo data written inside the page file.
// When an endpoint is ready, call it from the page (for example in a useEffect) and
// put the result into the page state in place of the demo constant.

const BASE = import.meta.env.VITE_API_BASE || '/api';

export async function api(path, options = {}) {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    ...options,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} for ${path}`);
  return res.json();
}

// Endpoints named in the case-intake spec (adjust to match the backend):
export const getActiveEngagements = () => api('/engagements/active');
export const checkEngagement = (body) => api('/engagements/check', { method: 'POST', body: JSON.stringify(body) });
