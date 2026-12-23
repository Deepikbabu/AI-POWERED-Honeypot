// Reports
// All data on this page is SYNTHETIC demo data. Replace the constants in pageValues()
// with calls to the API (see src/app/api.js) when the backend is ready.
import { Fragment, useEffect, useState } from 'react';
import Layout from '../components/Layout.jsx';
import { useApp, baseValues } from '../app/AppContext.jsx';
import { noNav } from '../app/util.js';
import { downloadCsv, downloadWord, printPdf } from '../app/download.js';

const INITIAL_STATE = { fmt: 'PDF', dl: '', rq: 'CASE-2026-000142', open: false, cid: 'CASE-2026-000142', when: 'all', hf: 'all', added: [], toast: '' };

// Everything the page shows is worked out here from the page state `s`.
function pageValues(s, setState, t) {
const K = (k, v) => ({ k: k, v: v });
const CASES = {
'CASE-2026-000142': { sub: 'Telegram @syn_apex_work94, Coimbatore, part-time job fraud', ver: 3, io: 'SI R. Kavitha',
caseRows: [K('Case number', 'CASE-2026-000142'), K('FIR / CSR', 'FIR 412/2026, Cyber Crime PS, Coimbatore City'), K('ISR No.', 'ISR/CBE/2026/0412'), K('NCRP acknowledgement', '31112600417'), K('Date of complaint', '14 December 2026'), K('Type of fraud', 'Part-time job / task fraud'), K('Money lost', '₹46,500'), K('Investigating officer', 'SI R. Kavitha')],
sus: [{ k: 'Telegram account', v: '@syn_apex_work94', src: 'Complaint and chat' }, { k: 'UPI ID', v: 'synvijay758@ybl', src: 'Written by them, message 5' }, { k: 'Bank account', v: '9990004477793080, IFSC SYNR0508109', src: 'Written by them, message 9' }, { k: 'Website', v: 'synworkzen.example', src: 'Written by them, message 5' }, { k: 'Name', v: 'Vijay Kumar', src: 'They claim, message 7' }, { k: 'Office', v: 'Madurai, later Chennai. Does not match.', src: 'They claim, messages 3 and 7' }],
chats: [K('Telegram @syn_apex_work94', '21 Dec 2026, 10:58 to 11:15. 9 messages. AI replied, approved by Inspector M. Senthil.'), K('Messages not delivered', '1. Message 8 failed at 11:11 and was delivered on the second try at 11:13.')],
links: [K('UPI ID synvijay758@ybl', 'Same detail in 4 complaints: Coimbatore, Madurai, Salem, Vellore. ₹3.2 lakh reported lost.'), K('Website synworkzen.example', 'Same main site as pay.synworkzen.example in Instagram chat syn.deal.deal66.')],
ev: [{ k: 'Telegram chat record, 9 messages', d: '21 Dec, 11:20', v: '9f2c…e41a' }, { k: 'whatsapp_chat_export.zip', d: '14 Dec, 16:20', v: '7d0e…19ac' }, { k: 'payment_screenshot_1.jpg', d: '14 Dec, 16:21', v: 'a3f1…4be2' }, { k: 'bank_statement_dec.pdf', d: '14 Dec, 16:24', v: 'c92b…07d1' }, { k: 'Snapshot of synworkzen.example/register', d: '15 Dec, 10:05', v: '2f6c…d810' }],
summary: 'The suspect offered a work-from-home task job on Telegram, sent a registration website and asked for ₹1,000 to a UPI ID that also appears in four complaints from four districts. They later gave a bank account and two different office locations. Next step: ask the bank for the KYC details of the UPI ID and the bank account.' },
'CASE-2026-000139': { sub: 'WhatsApp +91 90000 53183, Thoothukudi link, customer care fraud', ver: 1, io: 'SI R. Kavitha',
caseRows: [K('Case number', 'CASE-2026-000139'), K('FIR / CSR', 'CSR 288/2026, Cyber Crime PS, Coimbatore City'), K('Date of complaint', '18 December 2026'), K('Type of fraud', 'Customer care / KYC fraud'), K('Money lost', 'No, nothing was paid'), K('Investigating officer', 'SI R. Kavitha')],
sus: [{ k: 'WhatsApp number', v: '+91 90000 53183', src: 'Complaint and chat' }, { k: 'Name', v: 'Amazon support', src: 'They claim, message 2' }],
chats: [K('WhatsApp +91 90000 53183', '20 Dec 2026, 18:30 to 18:42. 3 messages. Paused by the AI for safety: asked to install a remote-control app.')],
links: [K('Phone +91 90000 53183', 'Same number in complaint NCRP …2210, Thoothukudi, 2 Oct 2026.')],
ev: [{ k: 'WhatsApp chat record, 3 messages', d: '20 Dec, 18:45', v: '47cf…e2a9' }],
summary: 'The suspect posed as Amazon support and asked the victim to install an app for KYC. The AI paused the chat for safety. The same number appears in an earlier complaint from Thoothukudi.' },
'CASE-2026-000145': { sub: 'Telegram @syn_loanfast_tn, Madurai link, loan app fraud', ver: 1, io: 'SI R. Kavitha',
caseRows: [K('Case number', 'CASE-2026-000145'), K('Date of complaint', '19 December 2026'), K('Type of fraud', 'Loan app fraud'), K('Money lost', 'Not known yet'), K('Investigating officer', 'SI R. Kavitha')],
sus: [{ k: 'Telegram account', v: '@syn_loanfast_tn', src: 'Complaint and chat' }, { k: 'Amount asked', v: '₹2,999 processing fee', src: 'Written by them, message 3' }],
chats: [K('Telegram @syn_loanfast_tn', '21 Dec 2026, 09:52 to 10:20. 3 messages. AI replying.')],
links: [K('No approved links yet', 'Links are waiting for the officer to check them.')],
ev: [{ k: 'Telegram chat record, 3 messages', d: '21 Dec, 10:25', v: 'd94e…2b7f' }],
summary: 'The suspect offered an instant loan without documents and asked for a ₹2,999 processing fee before paying out.' }
};
const H0 = [
{ day: 0, when: 'Today, 11:22', cid: 'CASE-2026-000142', file: 'CASE-2026-000142-report-v2.pdf', fmt: 'PDF', by: 'SI R. Kavitha' },
{ day: 0, when: 'Today, 11:20', cid: 'CASE-2026-000142', file: 'CASE-2026-000142-details.csv', fmt: 'CSV', by: 'SI R. Kavitha' },
{ day: 1, when: 'Yesterday, 18:50', cid: 'CASE-2026-000139', file: 'CASE-2026-000139-report-v1.doc', fmt: 'Word', by: 'SI R. Kavitha' },
{ day: 4, when: 'Thu, 17 Dec, 15:05', cid: 'CASE-2026-000142', file: 'CASE-2026-000142-report-v1.pdf', fmt: 'PDF', by: 'Insp. M. Senthil' },
{ day: 12, when: '9 Dec, 10:40', cid: 'CASE-2026-000131', file: 'CASE-2026-000131-report-v1.pdf', fmt: 'PDF', by: 'SI R. Kavitha' }
];
const ext = { PDF: 'pdf', Word: 'doc', CSV: 'csv' };
const r = CASES[s.cid] || null;
const q = (s.rq || '').trim().toLowerCase();
const picks = Object.keys(CASES).filter((id) => !q || id.toLowerCase().includes(q)).map((id) => ({ id: id, sub: CASES[id].sub, pick: () => setState({ cid: id, rq: id, open: false, toast: '' }) }));
const dlf = s.dl || s.fmt;
const all = s.added.concat(H0);
const inWhen = (h) => s.when === 'today' ? h.day === 0 : s.when === 'week' ? h.day <= 6 : s.when === 'month' ? h.day <= 30 : true;
const hist = all.filter((h) => inWhen(h) && (s.hf === 'all' || h.fmt === s.hf));
const csvRows = [];
if (r) { r.caseRows.forEach((x) => csvRows.push({ s: 'case', k: x.k, v: x.v, h: '' })); r.sus.forEach((x) => csvRows.push({ s: 'suspect', k: x.k, v: x.v, h: '' })); r.links.forEach((x) => csvRows.push({ s: 'link', k: x.k, v: x.v, h: '' })); r.ev.forEach((x) => csvRows.push({ s: 'evidence', k: x.k, v: 'added ' + x.d, h: x.v })); }
return {
fmts: ['PDF', 'Word', 'CSV'].map((f, i) => ({ label: f, bg: s.fmt === f ? '#163E7A' : '#fff', fg: s.fmt === f ? '#fff' : '#163E7A', bl: i ? '1px solid #163E7A' : '0', pick: () => setState({ fmt: f, dl: '' }) })),
qv: s.rq, typeQ: (e) => setState({ rq: e.target.value, open: true }),
showPicks: s.open && !!q, picks: picks, noPicks: picks.length === 0,
prevLabel: r ? (s.fmt === 'CSV' ? 'CSV table for ' : s.fmt + ' report for ') + s.cid : 'no case chosen',
dlOpts: [dlf].concat(['PDF', 'Word', 'CSV'].filter((f) => f !== dlf)).map((f) => ({ v: f })),
pickDl: (e) => setState({ dl: e.target.value }),
dlOp: r ? '1' : '.5',
download: () => { if (!r) { setState({ toast: '' }); return; } const ver = r.ver + s.added.filter((h) => h.cid === s.cid && h.fmt !== 'CSV').length; const file = s.cid + (dlf === 'CSV' ? '-details.csv' : '-report-v' + ver + '.' + ext[dlf]); setState({ added: [{ day: 0, when: 'Today, just now', cid: s.cid, file: file, fmt: dlf, by: 'SI R. Kavitha', isNew: true }].concat(s.added), toast: 'Downloaded ' + file + '. Recorded in the audit log.' }); },
toastOn: !!s.toast, toast: s.toast,
empty: !r, docOn: !!r && s.fmt !== 'CSV', csvOn: !!r && s.fmt === 'CSV',
r: r ? Object.assign({ caseId: s.cid }, r) : { caseId: '', ver: '', io: '', caseRows: [], sus: [], chats: [], links: [], ev: [], summary: '' },
csvRows: csvRows,
pickWhen: (e) => setState({ when: e.target.value }), pickHf: (e) => setState({ hf: e.target.value }),
hist: hist.map((h) => ({ file: h.file, fmt: h.fmt, when: h.when, by: h.by, bg: h.isNew ? '#EAF5EE' : '#fff', open: () => setState({ cid: CASES[h.cid] ? h.cid : s.cid, rq: CASES[h.cid] ? h.cid : s.rq, open: false }) })),
noHist: hist.length === 0, histCount: hist.length + (hist.length === 1 ? ' file' : ' files')
};
}

export default function Reports() {
  const app = useApp();
  const [s, setS] = useState(INITIAL_STATE);
  const setState = (patch) => setS((prev) => ({ ...prev, ...patch }));
  useEffect(() => { document.title = "Reports | TN Cyber Crime Wing"; }, []);
  const v = { ...baseValues(s, setState, app), ...pageValues(s, setState, app.t) };
  // Make the Download button produce a real file, as well as adding it to the history.
  const recordDownload = v.download;
  v.download = () => {
    if (!s.cid) return;
    const fmt = s.dl || s.fmt;
    recordDownload();
    if (fmt === 'CSV') downloadCsv(v.csvRows, s.cid + '-details.csv');
    else if (fmt === 'Word') {
      if (s.fmt === 'CSV') setState({ fmt: 'Word' });
      setTimeout(() => downloadWord('.page-reports .report-doc', s.cid + '-report.doc'), 50);
    } else {
      if (s.fmt === 'CSV') setState({ fmt: 'PDF' });
      setTimeout(printPdf, 50);
    }
  };
  return (
    <Layout v={v} active="Profile.dc.html">
      <div className="page-reports" style={{ display: 'contents' }}>
        <div>
          <div style={{ fontSize: "13px", color: "#4A5868" }}>
            <a href="#/">
              {v.nHome}
            </a>
            {' '}/ {v.nRep}
          </div>
          <h1 style={{ margin: "6px 0 0", fontSize: "26px", color: "#163E7A" }}>
            {v.nRep}
          </h1>
        </div>
        <section className="panel">
          <div className="pb" style={{ display: "flex", flexWrap: "wrap", gap: "20px", alignItems: "flex-end" }}>
            <div style={{ flex: "0 0 auto" }}>
              <div style={{ fontSize: "14px", fontWeight: "600", marginBottom: "6px" }}>
                Report format
              </div>
              <div role="group" aria-label="Report format" style={{ display: "inline-flex", border: "1px solid #163E7A" }}>
                {(v.fmts || []).map((f, f_i) => (
                  <Fragment key={f_i}>
                    <button className="seg" type="button" onClick={f.pick} style={{ background: f.bg, color: f.fg, borderLeft: f.bl }}>
                      {f.label}
                    </button>
                  </Fragment>
                ))}
              </div>
            </div>
            <div style={{ flex: "1 1 360px", position: "relative" }}>
              <label className="lb">
                Case number
                <input value={v.qv} onChange={v.typeQ} placeholder="Type a case number, for example 000142" />
              </label>
              {v.showPicks ? (
                <>
                  <div style={{ position: "absolute", left: "0", right: "0", top: "100%", zIndex: "5", border: "1px solid #8A9AB0", borderTop: "0", background: "#fff", boxShadow: "0 4px 12px rgba(11,37,80,.15)" }}>
                    {(v.picks || []).map((p, p_i) => (
                      <Fragment key={p_i}>
                        <button className="pick" type="button" onClick={p.pick}>
                          <b>
                            {p.id}
                          </b>
                          <br />
                          <span className="hint">
                            {p.sub}
                          </span>
                        </button>
                      </Fragment>
                    ))}
                    {v.noPicks ? (
                      <>
                        <div style={{ padding: "10px 12px", fontSize: "14px", color: "#4A5868" }}>
                          No case found with that number.
                        </div>
                      </>
                    ) : null}
                  </div>
                </>
              ) : null}
            </div>
          </div>
        </section>
        {v.toastOn ? (
          <>
            <div role="status" style={{ border: "1px solid #1E6B3A", background: "#EAF5EE", padding: "10px 16px", fontSize: "14px" }}>
              {v.toast}
            </div>
          </>
        ) : null}
        <div style={{ display: "flex", flexWrap: "wrap", gap: "20px", alignItems: "flex-start" }}>
          <div style={{ flex: "999 1 640px", minWidth: "0" }}>
            <div className="paper">
              <div className="no-print" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px", padding: "10px 16px", borderBottom: "1px solid #E1E6ED", background: "#F6F8FB", flexWrap: "wrap" }}>
                <span style={{ fontSize: "13px", color: "#4A5868" }}>
                  Preview: {v.prevLabel}
                </span>
                {' '}
                <span style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                  <label style={{ position: "absolute", left: "-9999px" }} htmlFor="dlfmt">
                    Download as
                  </label>
                  {' '}
                  <select id="dlfmt" onChange={v.pickDl} style={{ minHeight: "38px", border: "1px solid #8A9AB0", padding: "0 8px", font: "14px 'Noto Sans','Noto Sans Tamil',sans-serif" }}>
                    {(v.dlOpts || []).map((o, o_i) => (
                      <Fragment key={o_i}>
                        <option value={o.v}>
                          {o.v}
                        </option>
                      </Fragment>
                    ))}
                  </select>
                  {' '}
                  <button className="btn pri" type="button" onClick={v.download} aria-label="Download report" style={{ display: "inline-flex", gap: "6px", alignItems: "center", opacity: v.dlOp }}>
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                      <path d="M12 4v11M7 10l5 5 5-5" />
                      <path d="M4 19h16" />
                    </svg>
                    Download
                  </button>
                </span>
              </div>
              {v.empty ? (
                <>
                  <div style={{ padding: "80px 24px", textAlign: "center", color: "#4A5868", fontSize: "15px", lineHeight: "1.6" }}>
                    Type a case number above and choose the case.
                    <br />
                    The report fills in by itself from the case, its chats and its approved links.
                  </div>
                </>
              ) : null}
              {v.docOn ? (
                <>
                  <div className="report-doc" style={{ padding: "32px 40px 40px" }}>
                    <div style={{ display: "flex", gap: "16px", alignItems: "center", borderBottom: "3px double #163E7A", paddingBottom: "14px" }}>
                      <div style={{ width: "56px", height: "56px", border: "1px dashed #8A9AB0", fontSize: "10px", color: "#4A5868", display: "flex", alignItems: "center", justifyContent: "center", textAlign: "center" }}>
                        Approved emblem
                      </div>
                      <div style={{ flex: "1" }}>
                        <div style={{ fontSize: "18px", fontWeight: "700", color: "#163E7A" }}>
                          Tamil Nadu Cyber Crime Wing
                        </div>
                        <div style={{ fontSize: "14px" }}>
                          Investigation report: {v.r.caseId}
                        </div>
                      </div>
                      <div style={{ fontSize: "13px", textAlign: "right", lineHeight: "1.5" }}>
                        Version {v.r.ver}
                        <br />
                        21 December 2026
                        <br />
                        Restricted
                      </div>
                    </div>
                    <h2 className="sh">
                      1. Case details
                    </h2>
                    <table className="rt">
                      <tbody>
                        {(v.r.caseRows || []).map((x, x_i) => (
                          <Fragment key={x_i}>
                            <tr>
                              <th scope="row">
                                {x.k}
                              </th>
                              <td>
                                {x.v}
                              </td>
                            </tr>
                          </Fragment>
                        ))}
                      </tbody>
                    </table>
                    <h2 className="sh">
                      2. Suspect accounts and details
                    </h2>
                    <table className="rt">
                      <thead>
                        <tr>
                          <th scope="col" style={{ width: "26%" }}>
                            Type
                          </th>
                          <th scope="col" style={{ width: "40%", background: "#F3F5F8" }}>
                            Value
                          </th>
                          <th scope="col" style={{ width: "34%", background: "#F3F5F8" }}>
                            How we know
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {(v.r.sus || []).map((x, x_i) => (
                          <Fragment key={x_i}>
                            <tr>
                              <td>
                                {x.k}
                              </td>
                              <td style={{ overflowWrap: "anywhere" }}>
                                {x.v}
                              </td>
                              <td>
                                {x.src}
                              </td>
                            </tr>
                          </Fragment>
                        ))}
                      </tbody>
                    </table>
                    <h2 className="sh">
                      3. Chats with the suspect
                    </h2>
                    <table className="rt">
                      <tbody>
                        {(v.r.chats || []).map((x, x_i) => (
                          <Fragment key={x_i}>
                            <tr>
                              <th scope="row">
                                {x.k}
                              </th>
                              <td>
                                {x.v}
                              </td>
                            </tr>
                          </Fragment>
                        ))}
                      </tbody>
                    </table>
                    <h2 className="sh">
                      4. Links approved by the Inspector
                    </h2>
                    <table className="rt">
                      <tbody>
                        {(v.r.links || []).map((x, x_i) => (
                          <Fragment key={x_i}>
                            <tr>
                              <th scope="row">
                                {x.k}
                              </th>
                              <td>
                                {x.v}
                              </td>
                            </tr>
                          </Fragment>
                        ))}
                      </tbody>
                    </table>
                    <h2 className="sh">
                      5. Evidence and fingerprints
                    </h2>
                    <table className="rt">
                      <thead>
                        <tr>
                          <th scope="col" style={{ width: "50%" }}>
                            Item
                          </th>
                          <th scope="col" style={{ width: "22%", background: "#F3F5F8" }}>
                            Added
                          </th>
                          <th scope="col" style={{ width: "28%", background: "#F3F5F8" }}>
                            Fingerprint (SHA-256)
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {(v.r.ev || []).map((x, x_i) => (
                          <Fragment key={x_i}>
                            <tr>
                              <td>
                                {x.k}
                              </td>
                              <td>
                                {x.d}
                              </td>
                              <td style={{ fontFamily: "'Noto Sans', sans-serif" }}>
                                {x.v}
                              </td>
                            </tr>
                          </Fragment>
                        ))}
                      </tbody>
                    </table>
                    <h2 className="sh">
                      6. Summary
                    </h2>
                    <p style={{ fontSize: "14px", lineHeight: "1.6", margin: "0" }}>
                      {v.r.summary}
                    </p>
                    <p style={{ fontSize: "12px", color: "#4A5868", margin: "6px 0 0" }}>
                      Summary drafted by the AI and checked by the investigating officer. A link between records is a lead, not proof of identity.
                    </p>
                    <div style={{ display: "flex", justifyContent: "space-between", marginTop: "40px", fontSize: "13px", gap: "20px", flexWrap: "wrap" }}>
                      <div>
                        ______________________
                        <br />
                        {v.r.io}
                        <br />
                        Investigating officer
                      </div>
                      <div>
                        ______________________
                        <br />
                        Inspector M. Senthil
                        <br />
                        Approved by
                      </div>
                    </div>
                  </div>
                </>
              ) : null}
              {v.csvOn ? (
                <>
                  <div style={{ padding: "16px", fontSize: "13px", color: "#4A5868" }}>
                    A CSV file is a plain table that opens in Excel. Each row is one detail.
                  </div>
                  <div style={{ overflowX: "auto", padding: "0 16px 16px" }}>
                    <table className="rt" style={{ minWidth: "720px" }}>
                      <thead>
                        <tr>
                          <th scope="col" style={{ width: "20%" }}>
                            section
                          </th>
                          <th scope="col" style={{ width: "24%", background: "#F3F5F8" }}>
                            field
                          </th>
                          <th scope="col" style={{ width: "34%", background: "#F3F5F8" }}>
                            value
                          </th>
                          <th scope="col" style={{ width: "22%", background: "#F3F5F8" }}>
                            sha256
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {(v.csvRows || []).map((x, x_i) => (
                          <Fragment key={x_i}>
                            <tr>
                              <td>
                                {x.s}
                              </td>
                              <td>
                                {x.k}
                              </td>
                              <td style={{ overflowWrap: "anywhere" }}>
                                {x.v}
                              </td>
                              <td>
                                {x.h}
                              </td>
                            </tr>
                          </Fragment>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : null}
            </div>
          </div>
          <section className="panel" style={{ flex: "1 1 340px", minWidth: "0" }}>
            <div className="ph">
              <span>
                Download history
              </span>
              <span style={{ fontWeight: "400" }}>
                {v.histCount}
              </span>
            </div>
            <div className="pb" style={{ borderBottom: "1px solid #E1E6ED", background: "#F6F8FB", display: "flex", gap: "10px", flexWrap: "wrap" }}>
              <label className="lb" style={{ flex: "1 1 140px" }}>
                When
                <select onChange={v.pickWhen}>
                  <option value="all">
                    All dates
                  </option>
                  <option value="today">
                    Today
                  </option>
                  <option value="week">
                    Last 7 days
                  </option>
                  <option value="month">
                    Last 30 days
                  </option>
                </select>
              </label>
              {' '}
              <label className="lb" style={{ flex: "1 1 120px" }}>
                Format
                <select onChange={v.pickHf}>
                  <option value="all">
                    All formats
                  </option>
                  <option value="PDF">
                    PDF
                  </option>
                  <option value="Word">
                    Word
                  </option>
                  <option value="CSV">
                    CSV
                  </option>
                </select>
              </label>
            </div>
            {(v.hist || []).map((h, h_i) => (
              <Fragment key={h_i}>
                <div style={{ padding: "10px 16px", borderBottom: "1px solid #E1E6ED", background: h.bg }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", alignItems: "center" }}>
                    <b style={{ fontSize: "14px", overflowWrap: "anywhere" }}>
                      {h.file}
                    </b>
                    <span className="tag" style={{ color: "#163E7A" }}>
                      {h.fmt}
                    </span>
                  </div>
                  <div className="hint" style={{ marginTop: "2px" }}>
                    {h.when}, by {h.by}
                  </div>
                  <button className="lnk" type="button" onClick={h.open} style={{ fontSize: "13px", marginTop: "2px" }}>
                    Open this case
                  </button>
                </div>
              </Fragment>
            ))}
            {v.noHist ? (
              <>
                <div className="pb" style={{ fontSize: "14px", color: "#4A5868" }}>
                  No downloads in this period.
                </div>
              </>
            ) : null}
            <div style={{ padding: "10px 16px", fontSize: "12px", color: "#4A5868", background: "#F6F8FB" }}>
              Every download is recorded in the audit log with the officer, time and file fingerprint.
            </div>
          </section>
        </div>
      </div>
    </Layout>
  );
}
