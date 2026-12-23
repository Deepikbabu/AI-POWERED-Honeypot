// Register a new case
// All data on this page is SYNTHETIC demo data. Replace the constants in pageValues()
// with calls to the API (see src/app/api.js) when the backend is ready.
import { Fragment, useEffect, useState } from 'react';
import Layout from '../components/Layout.jsx';
import { useApp, baseValues } from '../app/AppContext.jsx';
import { noNav } from '../app/util.js';

const INITIAL_STATE = { d: {}, submitted: false, extra: [], link: '', stage: 1, fraud: '', allow: {}, chosen: {}, confirmed: false, pickErr2: false, idec: '', pickErr: false, accts: [{ p: 'Telegram', v: '@syn_apex_work94' }, { p: 'WhatsApp', v: '+91 90000 53183' }, { p: 'Website', v: 'https://synworkzen.example' }] };

// Everything the page shows is worked out here from the page state `s`.
function pageValues(s, setState, t) {
const d = s.d, st = s.stage;
const lab = (k) => d[k] === 'link' ? 'Linked to this case' : d[k] === 'ignore' ? 'Ignored' : 'Not decided';
const set = (k, v) => () => setState({ d: Object.assign({}, d, { [k]: v }) });
const base = [
{ name: 'whatsapp_chat_export.zip', type: 'WhatsApp chat export', added: '14 Dec 2026, 16:20 by HC S. Meena', hash: '7d0e…19ac', found: '212 messages read. Found 1 UPI ID, 2 phone numbers, 1 website.', color: '#1B2733' },
{ name: 'payment_screenshot_1.jpg', type: 'Screenshot', added: '14 Dec 2026, 16:21 by HC S. Meena', hash: 'a3f1…4be2', found: 'Text read from image. Found UPI ID synvijay758@ybl and ₹10,000.', color: '#1B2733' },
{ name: 'bank_statement_dec.pdf', type: 'Bank statement (PDF)', added: '14 Dec 2026, 16:24 by HC S. Meena', hash: 'c92b…07d1', found: 'Found 4 transfers and 1 new bank account. Waiting for your confirmation.', color: '#163E7A' },
{ name: 'call_recording_1204.m4a', type: 'Call recording', added: '15 Dec 2026, 10:02 by SI R. Kavitha', hash: '51e8…aa93', found: 'Not processed. Speech-to-text is not switched on.', color: '#4A5868' },
{ name: 'https://synworkzen.example/register', type: 'Link: fraud website', added: '15 Dec 2026, 10:05 by SI R. Kavitha', hash: 'Snapshot 2f6c…d810', found: 'Page snapshot saved by the controlled browser.', color: '#1B2733' }
];
const evidence = s.extra.concat(base).map((e) => st === 1 ? Object.assign({}, e, { found: 'Will be read when you submit the case.', color: '#4A5868' }) : e);
const names = ['1. Case and evidence', '2. Suspect details', '3. Check records', '4. Plan the chat', '5. Inspector approves'];
const steps = names.map((n, i) => { const k = i + 1; const done = k < st || (k === 5 && s.submitted); const cur = k === st && !(k === 5 && s.submitted);
return { label: n, bar: done ? '#1E6B3A' : cur ? '#163E7A' : '#C9D2DE', bg: cur ? '#EEF2F7' : '#fff', state: k === 5 && s.idec === 'ok' ? 'Approved' : k === 5 && s.submitted ? 'Waiting for Inspector' : done ? 'Done' : cur ? 'You are here' : 'Not open yet' }; });
const ask = (p) => p === 'Website' ? ['Paste the website link', 'https://…', 'Copy the full address from the browser and paste it here.'] : (p === 'Phone number' || p === 'WhatsApp') ? ['Type the phone number', '+91 98765 43210', 'Type the 10-digit mobile number. +91 is added if you leave it out.'] : p === 'Other' ? ['Platform and account name', 'For example: Snapchat, @name', 'Write the platform name, then the account name.'] : ['Account name or username', '@username', 'Type the name exactly as it appears on ' + p + ', for example @syn_apex_work94.'];
const np = s.newP || 'Telegram';
const accts = s.accts.map((a, i) => ({ p: a.p, v: a.v, del: () => setState({ accts: s.accts.filter((x, j) => j !== i) }) }));
return {
steps: steps, evidence: evidence,
linkVal: s.link,
typeLink: (e) => setState({ link: e.target.value }),
addFile: () => setState({ extra: [{ name: 'upi_receipt_2.png', type: 'Screenshot', added: '21 Dec 2026, 11:50 by SI R. Kavitha', hash: 'e47b…3c05', found: 'Text read from image. Found UPI ID synvijay758@ybl and ₹5,000.', color: '#1B2733' }].concat(s.extra) }),
addLink: () => { if (s.link) setState({ link: '', extra: [{ name: s.link, type: 'Link', added: '21 Dec 2026, 11:51 by SI R. Kavitha', hash: 'Made when saved', found: 'Saved as text. Not opened. An officer can ask for a page snapshot.', color: '#4A5868' }].concat(s.extra) }); },
tTitle: t('Register a new case', 'புதிய வழக்கு பதிவு'),
s1Open: st === 1, s1Done: st > 1, go2: () => setState({ stage: 2 }),
s1Hint: st === 1 ? (evidence.length + ' evidence items added. When you submit, the system reads the evidence and lists the suspect details.') : 'Case and evidence submitted at 11:40.',
show2: st >= 2, lock2: st < 2, s2Open: st === 2, s2Done: st > 2, go3: () => setState({ stage: 3 }),
show3: st >= 3, lock3: st < 3, s3Open: st === 3, s3Done: st > 3, go4: () => setState({ stage: 4 }),
show4: st >= 4, lock4: st < 4,
d1: lab(1), d2: lab(2), d3: lab(3),
open1: !d[1], open2: !d[2], open3: !d[3],
a1: set(1, 'link'), a2: set(2, 'link'), x3: set(3, 'ignore'),
resetD: () => setState({ d: {} }),
pickMoney: (e) => setState({ money: e.target.value }), moneyYes: (s.money || 'yes') === 'yes', moneyNo: s.money === 'no' || s.money === 'unknown', moneyHint: s.money === 'no' ? 'No amount needed. Many cases, such as digital arrest threats, fake police calls or harassment, are reported before any money is paid.' : 'You can add the amount later, when the victim or the bank confirms it.',
pickFraud: (e) => setState({ fraud: e.target.value }), fraudOther: s.fraud === 'other',
choices: s.accts.map((a, i) => ({ p: a.p, v: a.v, bc: s.chosen[i] ? '#163E7A' : '#C9D2DE', bg: s.chosen[i] ? '#EEF2F7' : '#fff', tog: () => setState({ chosen: Object.assign({}, s.chosen, { [i]: !s.chosen[i] }), confirmed: false, pickErr2: false }) })),
chosen: s.accts.filter((a, i) => s.chosen[i]),
confirmPick: () => { if (s.accts.some((a, i) => s.chosen[i])) setState({ confirmed: true }); else setState({ pickErr2: true }); },
unconfirm: () => setState({ confirmed: false }),
showCheck: !!s.confirmed,
pickNote: s.pickErr2 ? 'Tick at least one account first.' : s.confirmed ? 'Confirmed. Check the summary below and send it.' : (s.accts.filter((a, i) => s.chosen[i]).length + ' ticked'),
pickNoteC: s.pickErr2 ? '#B3261E' : s.confirmed ? '#1E6B3A' : '#4A5868',
accts: accts, noAccts: accts.length === 0, pickP: (e) => setState({ newP: e.target.value }), typeNew: (e) => setState({ newV: e.target.value }), newV: s.newV || '', newAsk: ask(np)[0], newPh: ask(np)[1], newHelp: ask(np)[2],
addAcct: () => { if ((s.newV || '').trim()) setState({ accts: s.accts.concat([{ p: np, v: s.newV.trim() }]), newV: '' }); },
submit: () => setState({ submitted: true, stage: 5 }),
summary: accts.length ? ('You are sending ' + accts.length + (accts.length === 1 ? ' suspect account' : ' suspect accounts') + ' to the Inspector: ' + accts.map((a) => a.p + ' ' + a.v).join(', ') + '. The Inspector will choose which ones the AI may chat with. Fraud type: ' + (s.fraud === 'other' ? 'Other' : (s.fraud || 'Part-time job / task fraud')) + '.') : 'Add at least one account before you send.',
submitLabel: s.submitted ? 'Sent for approval' : 'Send to the Inspector',
fraudName: s.fraud === 'other' ? 'Other' : (s.fraud || 'Part-time job / task fraud'),
apprTag: s.idec === 'ok' ? 'Approved' : s.idec === 'back' ? 'Sent back' : s.submitted ? 'Waiting for the Inspector' : 'Not sent yet',
apprWait: !s.submitted, apprPick: s.submitted && !s.idec, apprDone: s.idec === 'ok', apprBack: s.idec === 'back',
pick: s.accts.filter((a, j) => s.chosen[j]).map((a, i) => ({ p: a.p, v: a.v, label: 'Allow ' + a.p + ' ' + a.v, bg: s.allow[i] ? '#EAF5EE' : 'transparent',
how: a.p === 'Telegram' ? 'Replies only after they message. Telegram does not let the AI send the first message.' : a.p === 'WhatsApp' ? 'The first message needs an approved WhatsApp message template.' : a.p === 'Website' ? 'Uses the chat box on the website. Stops at logins and CAPTCHAs.' : 'The AI replies in the chat on this platform.',
tog: () => setState({ allow: Object.assign({}, s.allow, { [i]: !s.allow[i] }), pickErr: false }) })),
approveLabel: (() => { const n = s.accts.filter((a, j) => s.chosen[j]).length; return 'Approve chat with ' + n + (n === 1 ? ' account' : ' accounts'); })(),
approve: () => setState({ idec: 'ok' }),
pickNone: !!s.pickErr, pickMsg: 'Tick at least one account, or press "Send back to the officer".',
sendBack: () => setState({ idec: 'back' }),
doneText: 'Approved by Inspector M. Senthil at 12:10. The AI may now chat with: ' + s.accts.filter((a, j) => s.chosen[j]).map((a) => a.p + ' ' + a.v).join(', ') + '. Other accounts will not be contacted.',
};
}

export default function NewCase() {
  const app = useApp();
  const [s, setS] = useState(INITIAL_STATE);
  const setState = (patch) => setS((prev) => ({ ...prev, ...patch }));
  useEffect(() => { document.title = "Register a new case | TN Cyber Crime Wing"; }, []);
  const v = { ...baseValues(s, setState, app), ...pageValues(s, setState, app.t) };
  return (
    <Layout v={v} active="NewCase.dc.html">
      <div className="page-newcase" style={{ display: 'contents' }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "12px", alignItems: "flex-end", justifyContent: "space-between" }}>
          <div>
            <div style={{ fontSize: "13px", color: "#4A5868" }}>
              <a href="#/">
                {v.nHome}
              </a>
              {' '}/{' '}
              <a href="#" onClick={noNav}>
                {v.nCases}
              </a>
              {' '}/ {v.tTitle}
            </div>
            <h1 style={{ margin: "6px 0 0", fontSize: "26px", color: "#163E7A" }}>
              {v.tTitle}
            </h1>
            <div style={{ fontSize: "14px", color: "#4A5868", marginTop: "2px" }}>
              Case number CASE-2026-000143, saved as draft at 11:02
            </div>
          </div>
          <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
            <button className="btn" type="button">
              Fill from an existing complaint
            </button>
            <button className="btn" type="button">
              Save draft
            </button>
          </div>
        </div>
        <ol aria-label="Steps" style={{ listStyle: "none", margin: "0", padding: "0", display: "grid", gridTemplateColumns: "repeat(5, minmax(0, 1fr))", border: "1px solid #C9D2DE", background: "#fff", fontSize: "14px" }}>
          {(v.steps || []).map((st, st_i) => (
            <Fragment key={st_i}>
              <li style={{ padding: "12px 14px", borderRight: "1px solid #C9D2DE", borderBottom: `4px solid ${st.bar}`, background: st.bg }}>
                <b>
                  {st.label}
                </b>
                <br />
                <span className="hint">
                  {st.state}
                </span>
              </li>
            </Fragment>
          ))}
        </ol>
        <section className="panel">
          <div className="ph">
            <span>
              1. Case details and evidence
            </span>
            <span className="lt">
              Fields marked{' '}
              <span style={{ color: "#FFD7D3" }}>
                *
              </span>
              {' '}are required
            </span>
          </div>
          <div className="pb" style={{ borderBottom: "1px solid #E1E6ED", background: "#F6F8FB" }}>
            <div style={{ fontSize: "14px", fontWeight: "600", marginBottom: "4px" }}>
              Already registered at a police station? Fetch the FIR or CSR from CCTNS
            </div>
            <div className="hint" style={{ marginBottom: "10px" }}>
              Fills the fields below from the station record. You can still change them.
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(5, minmax(0, 1fr))", gap: "12px", alignItems: "end" }}>
              <label className="lb">
                Record type
                <select>
                  <option>
                    FIR
                  </option>
                  <option>
                    CSR
                  </option>
                </select>
              </label>
              {' '}
              <label className="lb">
                District
                <select>
                  <option>
                    Coimbatore City
                  </option>
                  <option>
                    Chennai
                  </option>
                  <option>
                    Madurai
                  </option>
                </select>
              </label>
              {' '}
              <label className="lb">
                Police station
                <select>
                  <option>
                    Cyber Crime PS
                  </option>
                </select>
              </label>
              {' '}
              <label className="lb">
                Year
                <select>
                  <option>
                    2026
                  </option>
                  <option>
                    2025
                  </option>
                </select>
              </label>
              {' '}
              <label className="lb">
                Number
                <span style={{ display: "flex" }}>
                  <input defaultValue="412" style={{ borderRight: "0" }} />
                  <button className="btn pri" type="button">
                    Fetch
                  </button>
                </span>
              </label>
            </div>
          </div>
          <div className="pb" style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: "16px" }}>
            <label className="lb">
              <span>
                ISR No.{' '}
                <span className="req">
                  *
                </span>
              </span>
              <input defaultValue="ISR/CBE/2026/0412" />
            </label>
            {' '}
            <label className="lb">
              Complaint reference
              <input defaultValue="CMP-CBE-2026-1187" />
            </label>
            {' '}
            <label className="lb">
              NCRP acknowledgement number
              <input defaultValue="31112600417" />
            </label>
            {' '}
            <label className="lb">
              FIR number
              <input placeholder="Leave empty if not registered" />
            </label>
            {' '}
            <label className="lb">
              Date of complaint
              <input defaultValue="14/12/2026" />
            </label>
            {' '}
            <label className="lb">
              <span>
                District{' '}
                <span className="req">
                  *
                </span>
              </span>
              <select>
                <option>
                  Coimbatore
                </option>
                <option>
                  Chennai
                </option>
                <option>
                  Madurai
                </option>
                <option>
                  Salem
                </option>
              </select>
            </label>
            {' '}
            <label className="lb">
              <span>
                Police station{' '}
                <span className="req">
                  *
                </span>
              </span>
              <input defaultValue="Cyber Crime PS, Coimbatore City" />
            </label>
            {' '}
            <label className="lb">
              <span>
                Was money lost?{' '}
                <span className="req">
                  *
                </span>
              </span>
              <select onChange={v.pickMoney}>
                <option value="yes">
                  Yes
                </option>
                <option value="no">
                  No, nothing was paid
                </option>
                <option value="unknown">
                  Not known yet
                </option>
              </select>
            </label>
          </div>
          {v.moneyYes ? (
            <>
              <div className="pb" style={{ paddingTop: "0", display: "flex", flexWrap: "wrap", gap: "16px" }}>
                <label className="lb" style={{ flex: "0 1 260px" }}>
                  Amount lost (₹)
                  <input defaultValue="46,500" placeholder="Total of all payments" />
                </label>
                <span className="hint" style={{ alignSelf: "flex-end", paddingBottom: "10px" }}>
                  Add up every payment the victim made. You can change this later.
                </span>
              </div>
            </>
          ) : null}
          {v.moneyNo ? (
            <>
              <div className="pb" style={{ paddingTop: "0" }}>
                <div className="hint">
                  {v.moneyHint}
                </div>
              </div>
            </>
          ) : null}
          <div className="pb" style={{ paddingTop: "0", display: "flex", flexWrap: "wrap", gap: "16px" }}>
            <label className="lb" style={{ flex: "2 1 460px" }}>
              Background information{' '}
              <span className="hint">
                Restricted. Visible only to officers on this case. Never sent to AI services outside this server.
              </span>
              <textarea style={{ minHeight: "100px", padding: "10px", lineHeight: "1.5" }} defaultValue={"Victim was contacted on Telegram with an offer to earn money by liking YouTube videos. Paid \u20b946,500 in four transfers to a UPI ID and a bank account after a \"VIP task\". Screenshots received."} />
            </label>
            <div className="lb" style={{ flex: "1 1 280px" }}>
              Linked complaints and records{' '}
              <table className="gt" style={{ fontWeight: "400" }}>
                <tbody>
                  <tr>
                    <td>
                      NCRP 31112600398
                    </td>
                    <td>
                      Salem
                    </td>
                  </tr>
                  <tr>
                    <td>
                      CASE-2026-000131
                    </td>
                    <td>
                      Coimbatore
                    </td>
                  </tr>
                </tbody>
              </table>
              <button className="btn sm" type="button" style={{ alignSelf: "flex-start" }}>
                Add a reference
              </button>
            </div>
          </div>
          <div className="pb" style={{ borderTop: "1px solid #C9D2DE", paddingBottom: "0" }}>
            <h2 style={{ margin: "0", fontSize: "17px", color: "#163E7A" }}>
              Evidence from the complainant
            </h2>
            <div className="hint" style={{ marginTop: "2px" }}>
              Chat exports, screenshots, receipts, recordings and links
            </div>
          </div>
          <div className="pb" style={{ display: "flex", flexWrap: "wrap", gap: "20px" }}>
            <div style={{ flex: "1 1 420px", border: "2px dashed #8A9AB0", background: "#F6F8FB", padding: "20px", textAlign: "center" }}>
              <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#163E7A" strokeWidth="1.8" aria-hidden="true">
                <path d="M12 16V4M7 9l5-5 5 5" />
                <path d="M4 16v4h16v-4" />
              </svg>
              <div style={{ fontSize: "15px", fontWeight: "600", marginTop: "6px" }}>
                Drag files here, or
              </div>
              <button className="btn pri" type="button" onClick={v.addFile} style={{ marginTop: "8px" }}>
                Choose files
              </button>
              <div className="hint" style={{ marginTop: "10px", lineHeight: "1.6" }}>
                Accepted: WhatsApp chat export (.txt or .zip), Telegram export (.json or .html), screenshots (.jpg, .png), PDF receipts and bank statements, call recordings (.mp3, .m4a), videos (.mp4). Up to 50 MB per file.
              </div>
            </div>
            <div style={{ flex: "1 1 380px", display: "flex", flexDirection: "column", gap: "12px" }}>
              <div style={{ fontSize: "15px", fontWeight: "600" }}>
                Add a link the complainant shared
              </div>
              <label className="lb">
                Link
                <input value={v.linkVal} onChange={v.typeLink} placeholder="https://, t.me/\u2026, wa.me/\u2026 or a payment link" />
              </label>
              {' '}
              <label className="lb">
                What is it?
                <select>
                  <option>
                    Website used for the fraud
                  </option>
                  <option>
                    Social media profile
                  </option>
                  <option>
                    Telegram or WhatsApp group invite
                  </option>
                  <option>
                    Payment link
                  </option>
                  <option>
                    App download link
                  </option>
                </select>
              </label>
              {' '}
              <button className="btn" type="button" onClick={v.addLink} style={{ alignSelf: "flex-start" }}>
                Save link
              </button>
              <div className="hint" style={{ lineHeight: "1.6" }}>
                Links are saved as text and are never opened automatically. An officer can ask the controlled browser to save a snapshot of the page.
              </div>
            </div>
          </div>
          <div style={{ overflowX: "auto", borderTop: "1px solid #E1E6ED" }}>
            <table className="gt" style={{ minWidth: "860px" }}>
              <thead>
                <tr>
                  <th scope="col" style={{ width: "26%" }}>
                    File or link
                  </th>
                  <th scope="col" style={{ width: "15%" }}>
                    Type
                  </th>
                  <th scope="col" style={{ width: "15%" }}>
                    Added
                  </th>
                  <th scope="col" style={{ width: "18%" }}>
                    File fingerprint (SHA-256)
                  </th>
                  <th scope="col" style={{ width: "26%" }}>
                    What was found
                  </th>
                </tr>
              </thead>
              <tbody>
                {(v.evidence || []).map((e, e_i) => (
                  <Fragment key={e_i}>
                    <tr>
                      <td style={{ fontWeight: "600", wordBreak: "break-all" }}>
                        {e.name}
                      </td>
                      <td>
                        {e.type}
                      </td>
                      <td>
                        {e.added}
                      </td>
                      <td>
                        {e.hash}
                      </td>
                      <td>
                        <span style={{ color: e.color }}>
                          {e.found}
                        </span>
                      </td>
                    </tr>
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pb" style={{ borderTop: "1px solid #E1E6ED", fontSize: "14px", lineHeight: "1.6", background: "#F6F8FB" }}>
            <b>
              What happens to uploads:
            </b>
            {' '}the original file is stored on the police server and never changed. Its fingerprint (SHA-256) is made the moment the file is added, so any later copy can be checked against it. The details inside the files are read after you submit the case. The extraction agent reads text from chats, screenshots and PDFs and lists what it finds under Suspect details, marked "Please confirm". Removing a file needs a reason and is recorded in the audit log.
          </div>
          <div className="pb" style={{ borderTop: "1px solid #E1E6ED", display: "flex", gap: "10px", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap" }}>
            <span className="hint">
              {v.s1Hint}
            </span>
            {v.s1Open ? (
              <>
                <button className="btn pri" type="button" onClick={v.go2}>
                  Submit case and read the evidence
                </button>
              </>
            ) : null}
            {v.s1Done ? (
              <>
                <span className="tag" style={{ color: "#1E6B3A" }}>
                  Submitted
                </span>
              </>
            ) : null}
          </div>
        </section>
        {v.show2 ? (
          <>
            <section className="panel">
              <div className="ph">
                <span>
                  2. Suspect details
                </span>
                <span className="lt">
                  Found in the complaint and the evidence
                </span>
              </div>
              <div className="pb" style={{ fontSize: "14px", background: "#F6F8FB", borderBottom: "1px solid #E1E6ED" }}>
                The system read the evidence and found these details. Check each one. Fix anything marked in red.
              </div>
              <div style={{ overflowX: "auto" }}>
                <table className="gt" style={{ minWidth: "760px" }}>
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: "14%" }}>
                        Platform
                      </th>
                      <th scope="col" style={{ width: "15%" }}>
                        Type
                      </th>
                      <th scope="col" style={{ width: "27%" }}>
                        As entered
                      </th>
                      <th scope="col" style={{ width: "30%" }}>
                        Check result
                      </th>
                      <th scope="col" style={{ width: "14%" }}>
                        Source
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>
                        Telegram
                      </td>
                      <td>
                        Username
                      </td>
                      <td>
                        @syn_apex_work94
                      </td>
                      <td>
                        <span className="tag" style={{ color: "#1E6B3A" }}>
                          Valid
                        </span>
                      </td>
                      <td>
                        Complaint
                      </td>
                    </tr>
                    <tr>
                      <td>
                        UPI
                      </td>
                      <td>
                        UPI ID
                      </td>
                      <td>
                        synvijay758 @ ybl
                      </td>
                      <td>
                        <span className="tag" style={{ color: "#1E6B3A" }}>
                          Valid
                        </span>
                        {' '}saved as synvijay758@ybl
                      </td>
                      <td>
                        Complaint
                      </td>
                    </tr>
                    <tr>
                      <td>
                        Phone call
                      </td>
                      <td>
                        Mobile number
                      </td>
                      <td>
                        090000 53183
                      </td>
                      <td>
                        <span className="tag" style={{ color: "#1E6B3A" }}>
                          Valid
                        </span>
                        {' '}saved as +91 90000 53183
                      </td>
                      <td>
                        Officer
                      </td>
                    </tr>
                    <tr>
                      <td>
                        Website
                      </td>
                      <td>
                        Website address
                      </td>
                      <td>
                        https://synworkzen.example/register
                      </td>
                      <td>
                        <span className="tag" style={{ color: "#1E6B3A" }}>
                          Valid
                        </span>
                        {' '}site: synworkzen.example
                      </td>
                      <td>
                        Complaint
                      </td>
                    </tr>
                    <tr style={{ background: "#F6F8FB" }}>
                      <td>
                        Bank
                      </td>
                      <td>
                        Account number
                      </td>
                      <td>
                        9990004477793080, IFSC SYNR0508109
                      </td>
                      <td>
                        <span className="tag" style={{ color: "#163E7A" }}>
                          Please confirm
                        </span>
                        {' '}Read from bank_statement_dec.pdf{' '}
                        <button className="lnk" type="button">
                          Confirm
                        </button>
                      </td>
                      <td>
                        Evidence file
                      </td>
                    </tr>
                    <tr style={{ background: "#FCEEEE" }}>
                      <td>
                        WhatsApp
                      </td>
                      <td>
                        Mobile number
                      </td>
                      <td>
                        90000 5318
                      </td>
                      <td>
                        <span className="tag" style={{ color: "#B3261E" }}>
                          Fix this
                        </span>
                        {' '}Only 9 digits. Indian mobile numbers have 10.
                      </td>
                      <td>
                        Officer
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div className="pb" style={{ borderTop: "1px solid #E1E6ED", display: "flex", gap: "10px", justifyContent: "space-between", flexWrap: "wrap" }}>
                <button className="btn sm" type="button">
                  Add another suspect detail
                </button>
                {v.s2Open ? (
                  <>
                    <button className="btn pri" type="button" onClick={v.go3}>
                      Confirm details and check old records
                    </button>
                  </>
                ) : null}
                {v.s2Done ? (
                  <>
                    <span className="tag" style={{ color: "#1E6B3A" }}>
                      Confirmed
                    </span>
                  </>
                ) : null}
              </div>
            </section>
          </>
        ) : null}
        {v.lock2 ? (
          <>
            <section className="panel">
              <div className="ph" style={{ background: "#5C6B7E" }}>
                <span>
                  2. Suspect details
                </span>
                <span className="lt">
                  Not open yet
                </span>
              </div>
              <div className="pb" style={{ fontSize: "14px", color: "#4A5868" }}>
                Opens after you submit the case and evidence. The system will read the evidence and list the phone numbers, UPI IDs, accounts and websites it finds.
              </div>
            </section>
          </>
        ) : null}
        {v.show3 ? (
          <>
            <section className="panel">
              <div className="ph">
                <span>
                  3. Check against existing records
                </span>
                <span className="lt">
                  Checked just now
                </span>
              </div>
              <div style={{ overflowX: "auto" }}>
                <table className="gt" style={{ minWidth: "760px" }}>
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: "22%" }}>
                        Suspect detail
                      </th>
                      <th scope="col" style={{ width: "38%" }}>
                        Also found in
                      </th>
                      <th scope="col" style={{ width: "12%" }}>
                        Match
                      </th>
                      <th scope="col" style={{ width: "28%" }}>
                        Your decision
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>
                        synvijay758@ybl
                      </td>
                      <td>
                        4 complaints (Coimbatore, Madurai, Salem, Vellore), ₹3.2 lakh reported in total, and 1 Telegram chat
                      </td>
                      <td>
                        Same value
                      </td>
                      <td>
                        {v.d1}
                      </td>
                    </tr>
                    <tr>
                      <td>
                        +91 90000 53183
                      </td>
                      <td>
                        1 complaint (Thoothukudi, 2 Oct 2026) and 1 WhatsApp chat
                      </td>
                      <td>
                        Same value
                      </td>
                      <td>
                        {v.d2}
                      </td>
                    </tr>
                    <tr>
                      <td>
                        synworkzen.example
                      </td>
                      <td>
                        pay.synworkzen.example in 1 Instagram chat
                      </td>
                      <td>
                        Same main site
                      </td>
                      <td>
                        {v.d3}
                      </td>
                    </tr>
                    <tr>
                      <td>
                        @syn_apex_work94
                      </td>
                      <td>
                        Not found in any existing record
                      </td>
                      <td>
                        None
                      </td>
                      <td>
                        Nothing to decide
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div className="pb" style={{ borderTop: "1px solid #E1E6ED", display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "center", justifyContent: "space-between" }}>
                <span className="hint">
                  A shared detail is a lead for investigation. It does not prove the accounts belong to the same person.
                </span>
                <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                  {v.open1 ? (
                    <>
                      <button className="btn sm pri" type="button" onClick={v.a1}>
                        Link UPI match
                      </button>
                    </>
                  ) : null}
                  {v.open2 ? (
                    <>
                      <button className="btn sm pri" type="button" onClick={v.a2}>
                        Link phone match
                      </button>
                    </>
                  ) : null}
                  {v.open3 ? (
                    <>
                      <button className="btn sm" type="button" onClick={v.x3}>
                        Ignore website match
                      </button>
                    </>
                  ) : null}
                  <button className="btn sm" type="button" onClick={v.resetD}>
                    Clear decisions
                  </button>
                </div>
              </div>
              <div className="pb" style={{ borderTop: "1px solid #E1E6ED", display: "flex", justifyContent: "flex-end" }}>
                {v.s3Open ? (
                  <>
                    <button className="btn pri" type="button" onClick={v.go4}>
                      Continue to plan the chat
                    </button>
                  </>
                ) : null}
                {v.s3Done ? (
                  <>
                    <span className="tag" style={{ color: "#1E6B3A" }}>
                      Checked
                    </span>
                  </>
                ) : null}
              </div>
            </section>
          </>
        ) : null}
        {v.lock3 ? (
          <>
            <section className="panel">
              <div className="ph" style={{ background: "#5C6B7E" }}>
                <span>
                  3. Check against existing records
                </span>
                <span className="lt">
                  Not open yet
                </span>
              </div>
              <div className="pb" style={{ fontSize: "14px", color: "#4A5868" }}>
                Opens after you confirm the suspect details. Each detail is checked against past complaints and chats.
              </div>
            </section>
          </>
        ) : null}
        {v.show4 ? (
          <>
            <section className="panel">
              <div className="ph">
                <span>
                  4. Plan the chat with the suspect
                </span>
              </div>
              <div className="pb" style={{ fontSize: "15px", lineHeight: "1.6", background: "#F6F8FB", borderBottom: "1px solid #E1E6ED" }}>
                Before the AI talks to the suspect, choose{' '}
                <b>
                  what kind of fraud this is
                </b>
                {' '}and{' '}
                <b>
                  which account the AI should chat with
                </b>
                . The Inspector approves it before any chat starts.
              </div>
              <div className="pb" style={{ borderBottom: "1px solid #E1E6ED" }}>
                <h2 style={{ margin: "0", fontSize: "17px", color: "#163E7A" }}>
                  A. What kind of fraud is this?
                </h2>
                <div className="hint" style={{ margin: "2px 0 10px" }}>
                  The AI uses this to talk the way a real victim of this fraud would.
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: "16px", alignItems: "flex-end" }}>
                  <label className="lb" style={{ flex: "1 1 320px" }}>
                    <span>
                      Type of fraud{' '}
                      <span className="req">
                        *
                      </span>
                    </span>
                    <select onChange={v.pickFraud}>
                      <option value="Part-time job / task fraud">
                        Part-time job / task fraud
                      </option>
                      <option value="Trading and investment fraud">
                        Trading and investment fraud
                      </option>
                      <option value="Fake job offer">
                        Fake job offer
                      </option>
                      <option value="Customer care / KYC fraud">
                        Customer care / KYC fraud
                      </option>
                      <option value="Loan app fraud">
                        Loan app fraud
                      </option>
                      <option value="Fake online shop">
                        Fake online shop
                      </option>
                      <option value="Digital arrest">
                        Digital arrest
                      </option>
                      <option value="other">
                        Other (type it)
                      </option>
                    </select>
                  </label>
                  {v.fraudOther ? (
                    <>
                      <label className="lb" style={{ flex: "1 1 320px" }}>
                        <span>
                          Describe it in a few words{' '}
                          <span className="req">
                            *
                          </span>
                        </span>
                        <input placeholder="For example: fake electricity bill message" />
                      </label>
                    </>
                  ) : null}
                </div>
              </div>
              <div className="pb" style={{ borderBottom: "1px solid #E1E6ED" }}>
                <h2 style={{ margin: "0", fontSize: "17px", color: "#163E7A" }}>
                  B. Which account would you like the AI to chat with?
                </h2>
                <div className="hint" style={{ margin: "2px 0 12px" }}>
                  These accounts came from the complaint. Tick one or more, then press Confirm.
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: "8px", maxWidth: "640px" }}>
                  {(v.choices || []).map((c, c_i) => (
                    <Fragment key={c_i}>
                      <label style={{ display: "flex", gap: "14px", alignItems: "center", padding: "12px 14px", border: `2px solid ${c.bc}`, background: c.bg, cursor: "pointer" }}>
                        <input type="checkbox" onChange={c.tog} style={{ width: "22px", height: "22px", flex: "0 0 auto" }} />
                        {' '}
                        <span style={{ flex: "0 0 110px", fontSize: "16px", fontWeight: "700" }}>
                          {c.p}
                        </span>
                        {' '}
                        <span style={{ flex: "1", fontSize: "15px", wordBreak: "break-all" }}>
                          {c.v}
                        </span>
                      </label>
                    </Fragment>
                  ))}
                </div>
                <div style={{ display: "flex", gap: "12px", alignItems: "center", marginTop: "14px", flexWrap: "wrap" }}>
                  <button className="btn pri" type="button" onClick={v.confirmPick}>
                    Confirm
                  </button>
                  {' '}
                  <span style={{ fontSize: "14px", color: v.pickNoteC }}>
                    {v.pickNote}
                  </span>
                </div>
              </div>
              <div className="pb" style={{ borderTop: "1px solid #E1E6ED" }}>
                <h2 style={{ margin: "0", fontSize: "17px", color: "#163E7A" }}>
                  C. Rules the AI always follows
                </h2>
                <div className="hint" style={{ margin: "2px 0 10px" }}>
                  Nothing to fill in. These apply to every chat and cannot be switched off.
                </div>
                <div style={{ border: "1px solid #B3261E", background: "#FCEEEE", padding: "12px 14px", fontSize: "14px", lineHeight: "1.6" }}>
                  <b style={{ color: "#B3261E" }}>
                    The AI will never
                  </b>
                  <ul style={{ margin: "6px 0 0", paddingLeft: "20px" }}>
                    <li>
                      ask for or give OTPs, passwords, PINs, card, Aadhaar or PAN numbers
                    </li>
                    <li>
                      send money or make any payment
                    </li>
                    <li>
                      send harmful links or files, or pretend to be a real person or official
                    </li>
                    <li>
                      contact any account the Inspector has not approved, or get past CAPTCHAs, logins or limits
                    </li>
                  </ul>
                </div>
              </div>
              {v.showCheck ? (
                <>
                  <div className="pb" style={{ borderTop: "1px solid #C9D2DE", background: "#EEF2F7" }}>
                    <h2 style={{ margin: "0 0 10px", fontSize: "17px", color: "#163E7A" }}>
                      Check and send
                    </h2>
                    <table className="gt" style={{ background: "#fff", maxWidth: "720px" }}>
                      <tbody>
                        <tr>
                          <th scope="row" style={{ width: "34%", textAlign: "left" }}>
                            Type of fraud
                          </th>
                          <td>
                            {v.fraudName}
                          </td>
                        </tr>
                        {(v.chosen || []).map((c, c_i) => (
                          <Fragment key={c_i}>
                            <tr>
                              <th scope="row" style={{ textAlign: "left" }}>
                                AI will chat on {c.p}
                              </th>
                              <td style={{ wordBreak: "break-all" }}>
                                {c.v}
                              </td>
                            </tr>
                          </Fragment>
                        ))}
                        <tr>
                          <th scope="row" style={{ textAlign: "left" }}>
                            Sent to
                          </th>
                          <td>
                            Inspector M. Senthil, for approval
                          </td>
                        </tr>
                      </tbody>
                    </table>
                    <div style={{ display: "flex", gap: "10px", justifyContent: "flex-end", flexWrap: "wrap", marginTop: "12px" }}>
                      <button className="btn" type="button" onClick={v.unconfirm}>
                        Change
                      </button>
                      <button className="btn pri" type="button" onClick={v.submit}>
                        {v.submitLabel}
                      </button>
                    </div>
                  </div>
                </>
              ) : null}
            </section>
          </>
        ) : null}
        {v.lock4 ? (
          <>
            <section className="panel">
              <div className="ph" style={{ background: "#5C6B7E" }}>
                <span>
                  4. Plan the chat with the suspect
                </span>
                <span className="lt">
                  Not open yet
                </span>
              </div>
              <div className="pb" style={{ fontSize: "14px", color: "#4A5868" }}>
                Opens after the record check. Here you choose the type of fraud and the suspect accounts the AI may message.
              </div>
            </section>
          </>
        ) : null}
        <section className="panel">
          <div className="ph">
            <span>
              5. Inspector approves
            </span>
            <span className="lt">
              {v.apprTag}
            </span>
          </div>
          {v.apprWait ? (
            <>
              <div className="pb" style={{ fontSize: "14px", color: "#4A5868" }}>
                After you send the plan, Inspector M. Senthil checks the accounts you chose and either approves them or sends the plan back. The AI starts only after approval.
              </div>
            </>
          ) : null}
          {v.apprPick ? (
            <>
              <div className="pb" style={{ fontSize: "14px", background: "#FFF8E6", borderBottom: "1px solid #E8D9AE" }}>
                This is what{' '}
                <b>
                  Inspector M. Senthil
                </b>
                {' '}sees. Sent by SI R. Kavitha at 11:45. Fraud type: {v.fraudName}.
              </div>
              <div className="pb" style={{ paddingBottom: "4px" }}>
                <h2 style={{ margin: "0", fontSize: "17px", color: "#163E7A" }}>
                  Accounts the officer chose
                </h2>
                <div className="hint" style={{ marginTop: "2px" }}>
                  Approve to let the AI chat with these accounts, or send the plan back to change it. No other account will be contacted.
                </div>
              </div>
              <table className="gt">
                <thead>
                  <tr>
                    <th scope="col" style={{ width: "18%" }}>
                      Platform
                    </th>
                    <th scope="col" style={{ width: "34%" }}>
                      Account
                    </th>
                    <th scope="col" style={{ width: "48%" }}>
                      How the AI can chat there
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {(v.pick || []).map((k, k_i) => (
                    <Fragment key={k_i}>
                      <tr>
                        <td style={{ fontWeight: "600" }}>
                          {k.p}
                        </td>
                        <td style={{ wordBreak: "break-all" }}>
                          {k.v}
                        </td>
                        <td>
                          {k.how}
                        </td>
                      </tr>
                    </Fragment>
                  ))}
                </tbody>
              </table>
              <div className="pb" style={{ borderTop: "1px solid #E1E6ED", display: "flex", flexWrap: "wrap", gap: "12px", alignItems: "flex-end", justifyContent: "space-between" }}>
                <label className="lb" style={{ flex: "1 1 360px" }}>
                  Note to the officer (optional)
                  <input placeholder="For example: do not contact the website yet" />
                </label>
                <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                  <button className="btn" type="button" onClick={v.sendBack}>
                    Send back to the officer
                  </button>
                  <button className="btn pri" type="button" onClick={v.approve}>
                    {v.approveLabel}
                  </button>
                </div>
              </div>
              {v.pickNone ? (
                <>
                  <div className="pb" style={{ paddingTop: "0", fontSize: "14px", color: "#B3261E" }}>
                    {v.pickMsg}
                  </div>
                </>
              ) : null}
            </>
          ) : null}
          {v.apprDone ? (
            <>
              <div className="pb" style={{ fontSize: "14px", lineHeight: "1.6", display: "flex", flexWrap: "wrap", gap: "12px", justifyContent: "space-between", alignItems: "center" }}>
                <span>
                  {v.doneText}
                </span>
                <a className="btn pri" href="#/chats">
                  Open the chat page
                </a>
              </div>
            </>
          ) : null}
          {v.apprBack ? (
            <>
              <div className="pb" style={{ fontSize: "14px", color: "#8A5A00" }}>
                Sent back to SI R. Kavitha at 12:08. Change the plan in step 4 and send it again.
              </div>
            </>
          ) : null}
        </section>
      </div>
    </Layout>
  );
}
