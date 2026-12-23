// Investigation dashboard
// All data on this page is SYNTHETIC demo data. Replace the constants in pageValues()
// with calls to the API (see src/app/api.js) when the backend is ready.
import { Fragment, useEffect, useState } from 'react';
import Layout from '../components/Layout.jsx';
import { useApp, baseValues } from '../app/AppContext.jsx';
import { noNav } from '../app/util.js';

const INITIAL_STATE = { intro: true, period: 'today', nf: 'all', read: {}, lookupOpen: false, lk: '', lkRun: '', dSel: 0, cq: '', cqRun: '' };

// Everything the page shows is worked out here from the page state `s`.
function pageValues(s, setState, t) {
const per = s.period;
const chats = [
{ day: 0, unread: 3, caseId: 'CASE-2026-000142', account: 'Telegram, @syn_apex_work94', preview: '"GST not needed sir. Name Vijay Kumar varum…"', when: '2 min ago', who: 'AI', href: '#/chats' },
{ day: 0, unread: 0, caseId: 'CASE-2026-000137', account: 'Website chat, synworkzen.example', preview: 'You: "Can you share the seller GST details?"', when: '38 min ago', who: 'Officer (you)', href: '#/chats' },
{ day: 0, unread: 1, caseId: 'CASE-2026-000145', account: 'Telegram, @syn_loanfast_tn', preview: '"Loan approved ₹50,000. Processing fee ₹2,999 pay pannunga"', when: '1 hour ago', who: 'AI', href: '#/chats' },
{ day: 1, unread: 2, caseId: 'CASE-2026-000139', account: 'WhatsApp, +91 90000 53183', preview: '"Install this app for KYC verification"', when: 'Yesterday, 18:42', who: 'Paused for safety', href: '#/chats' },
{ day: 2, unread: 0, caseId: 'CASE-2026-000131', account: 'Telegram, @syn_taskhub_tn', preview: '"Ok bro, all done"', when: 'Sat, 19 Dec', who: 'Finished', href: '#/reports' }
];
const inPer = (r) => per === 'today' ? r.day === 0 : per === 'yest' ? r.day === 1 : per === 'week' ? r.day <= 6 : true;
const cqn = (s.cqRun || '').toLowerCase().replace(/\s+/g, '');
const match = (r) => r.caseId.toLowerCase().includes(cqn);
const rows = chats.filter(cqn ? match : inPer).map((r) => Object.assign({}, r, { fw: r.unread ? '600' : '400', rowBg: r.unread ? '#F4F8FF' : 'transparent', newDisp: r.unread ? 'inline-block' : 'none', newText: r.unread + ' new', wc: r.who === 'Paused for safety' ? '#B3261E' : '#1B2733' }));
const tab = (cur, k) => cur === k ? ['#163E7A', '#fff'] : ['#F3F5F8', '#163E7A'];
const lbl = { today: 'today', yest: 'yesterday', week: 'in the last 7 days', all: 'in total' }[per];
const T = { msg: ['New message', '#163E7A'], delay: ['Delay', '#8A5A00'], appr: ['Approval', '#163E7A'], safe: ['Safety alert', '#B3261E'] };
const allNotes = [
{ id: 1, k: 'safe', text: 'Chat paused for safety. +91 90000 53183 asked us to install an app that controls the phone.', caseId: 'CASE-2026-000139', when: 'Yesterday, 18:42', action: 'Open chat', href: '#/chats' },
{ id: 2, k: 'msg', text: '@syn_apex_work94 sent 3 new messages, including a bank account number.', caseId: 'CASE-2026-000142, Telegram', when: '2 min ago', action: 'Open chat', href: '#/chats' },
{ id: 3, k: 'delay', text: 'A paused chat has had no officer decision for 15 hours.', caseId: 'CASE-2026-000139, WhatsApp', when: 'Today, 09:42', action: 'Decide', href: '#/chats' },
{ id: 4, k: 'appr', text: 'Permission to chat with 3 accounts is waiting for the Inspector.', caseId: 'CASE-2026-000143', when: 'Today, 09:15', action: 'View', href: '#/cases/new' },
{ id: 5, k: 'msg', text: '@syn_loanfast_tn sent 1 new message.', caseId: 'CASE-2026-000145, Telegram', when: '1 hour ago', action: 'Open chat', href: '#/chats' },
{ id: 6, k: 'delay', text: 'A message could not be delivered on Telegram. It needs to be sent again.', caseId: 'CASE-2026-000142', when: 'Today, 11:11', action: 'Open chat', href: '#/chats' },
{ id: 7, k: 'appr', text: 'The same UPI ID was found in a chat and 4 old complaints. Confirm or reject the link.', caseId: 'synvijay758@ybl', when: 'Today, 10:05', action: 'Review', href: '#/links' }
];
const isRead = (n) => !!s.read[n.id];
const notes = allNotes.filter((n) => s.nf === 'all' || n.k === s.nf).map((n) => Object.assign({}, n, {
type: T[n.k][0], tc: T[n.k][1], fw: isRead(n) ? '400' : '600', rowBg: isRead(n) ? '#fff' : '#F4F8FF', dot: isRead(n) ? 'transparent' : (n.k === 'safe' ? '#B3261E' : '#163E7A'),
read: () => setState({ read: Object.assign({}, s.read, { [n.id]: true }) })
}));
const fdef = [['all', 'All'], ['msg', 'New messages'], ['delay', 'Delays'], ['appr', 'Approvals'], ['safe', 'Safety alerts']];
const filters = fdef.map((f) => ({ label: f[1], n: f[0] === 'all' ? allNotes.length : allNotes.filter((n) => n.k === f[0]).length, bg: s.nf === f[0] ? '#163E7A' : '#fff', fg: s.nf === f[0] ? '#fff' : '#163E7A', pick: () => setState({ nf: f[0] }) }));
const apprMine = [
{ what: 'Is this UPI ID link correct?', detail: 'synvijay758@ybl is in 1 chat and 4 complaints.', action: 'Check', href: '#/links' },
{ what: 'Is this phone link correct?', detail: '+91 90000 53183 is in 1 chat and 1 complaint.', action: 'Check', href: '#/links' }
];
const apprOthers = [
{ what: 'Permission to chat with 3 accounts, CASE-2026-000143', who: 'Inspector M. Senthil', since: '09:15 today' },
{ what: 'First WhatsApp message to +91 90000 53183', who: 'SP, Cyber Crime Wing', since: '09:15 today' },
{ what: 'Share report version 2 with the bank, CASE-2026-000142', who: 'SP, Cyber Crime Wing', since: 'yesterday' }
];
const D = [
{ name: 'Chennai', n: 14, loss: '₹18.4 lakh', top: 'Part-time job fraud (6), trading fraud (4)', c: '#163E7A' },
{ name: 'Coimbatore', n: 9, loss: '₹7.9 lakh', top: 'Part-time job fraud (4), fake online shops (3)', c: '#3C73B8' },
{ name: 'Madurai', n: 6, loss: '₹4.1 lakh', top: 'Loan app fraud (3), KYC fraud (2)', c: '#8DB3E2' },
{ name: 'Salem', n: 4, loss: '₹2.6 lakh', top: 'Fake job offers (2), part-time job fraud (2)', c: '#C8962C' },
{ name: 'Vellore', n: 3, loss: '₹1.2 lakh', top: 'KYC fraud (2), loan app fraud (1)', c: '#6B7A8F' }
];
const total = D.reduce((a, d) => a + d.n, 0);
let ang = -Math.PI / 2;
const slices = D.map((d, i) => {
const a0 = ang, a1 = ang + (d.n / total) * Math.PI * 2; ang = a1;
const sel = s.dSel === i, r = sel ? 96 : 88, cx = 100, cy = 100;
const p = (a) => (cx + r * Math.cos(a)).toFixed(1) + ' ' + (cy + r * Math.sin(a)).toFixed(1);
const large = (a1 - a0) > Math.PI ? 1 : 0;
return { name: d.name, n: d.n, c: d.c, d: 'M ' + cx + ' ' + cy + ' L ' + p(a0) + ' A ' + r + ' ' + r + ' 0 ' + large + ' 1 ' + p(a1) + ' Z', sw: sel ? 3 : 1.5, fw: sel ? '700' : '400', pick: () => setState({ dSel: i }) };
});
const ds = D[s.dSel];
const DB = {
'synvijay758@ybl': [
{ kind: 'Complaint', rec: 'NCRP 31112600417', det: 'Coimbatore, 14 Dec 2026, ₹46,500 lost', open: 'Open complaint', href: '#' },
{ kind: 'Complaint', rec: 'NCRP …0388', det: 'Madurai, 2 Dec 2026, ₹1.1 lakh lost', open: 'Open complaint', href: '#' },
{ kind: 'Complaint', rec: 'NCRP …0398', det: 'Salem, 28 Nov 2026, ₹92,000 lost', open: 'Open complaint', href: '#' },
{ kind: 'Complaint', rec: 'NCRP …0452', det: 'Vellore, 9 Dec 2026, ₹71,000 lost', open: 'Open complaint', href: '#' },
{ kind: 'Chat', rec: 'Telegram @syn_apex_work94', det: 'Sent by the fraudster in message 5', open: 'Open chat', href: '#/chats' }
],
'9000053183': [
{ kind: 'Complaint', rec: 'NCRP …2210', det: 'Thoothukudi, 2 Oct 2026', open: 'Open complaint', href: '#' },
{ kind: 'Chat', rec: 'WhatsApp +91 90000 53183', det: 'Paused chat, CASE-2026-000139', open: 'Open chat', href: '#/chats' }
]
};
const norm = (v) => (v || '').toLowerCase().replace(/\s+/g, '').replace(/^\+?91/, '').replace(/^0/, '');
const hit = DB[norm(s.lkRun)] || null;
const runLookup = (v) => setState({ lookupOpen: true, lk: v, lkRun: v });
return {
qSearch: () => runLookup(s.q || ''),
closeLookup: () => setState({ lookupOpen: false }),
lookupOpen: s.lookupOpen, lkVal: s.lk, lkChange: (e) => setState({ lk: e.target.value }), lkRun: () => runLookup(s.lk),
lkHas: !!hit, lkRows: hit || [],
lkSummary: hit ? ('"' + s.lkRun + '" was found in ' + hit.length + ' records. A shared detail is a lead, not proof it is the same person.') : ('No records found for "' + s.lkRun + '". Check the spelling, or enter a phone number without +91.'),
notes: notes, noNotes: notes.length === 0, filters: filters,
unreadCount: allNotes.filter((n) => !isRead(n)).length,
markAll: () => { const r = {}; allNotes.forEach((n) => { r[n.id] = true; }); setState({ read: r }); },
apprMine: apprMine, apprOthers: apprOthers, mineN: String(apprMine.length), othersN: String(apprOthers.length), doneToday: '3 approved today.',
tToday: t('Today', 'இன்று'), tYest: t('Yesterday', 'நேற்று'), tWeek: t('Last 7 days', 'கடந்த 7 நாட்கள்'), tAll: t('All dates', 'அனைத்து நாட்கள்'),
rows: rows, noRows: rows.length === 0,
engSummary: cqn ? (rows.length + (rows.length === 1 ? ' chat found' : ' chats found')) : rows.length + (rows.length === 1 ? ' chat ' : ' chats ') + lbl,
emptyText: cqn ? ('No chat found for case number "' + s.cqRun + '". Check the number and try again.') : 'No chats had messages in this period.',
pSel: (e) => setState({ period: e.target.value }),
cqVal: s.cq, cqChange: (e) => setState({ cq: e.target.value }), cqRun: () => setState({ cqRun: s.cq }), cqOn: !!cqn, cqClear: () => setState({ cq: '', cqRun: '' }),
pToday: () => setState({ period: 'today' }), pYest: () => setState({ period: 'yest' }), pWeek: () => setState({ period: 'week' }), pAll: () => setState({ period: 'all' }),
pTodayBg: tab(per, 'today')[0], pTodayFg: tab(per, 'today')[1], pYestBg: tab(per, 'yest')[0], pYestFg: tab(per, 'yest')[1], pWeekBg: tab(per, 'week')[0], pWeekFg: tab(per, 'week')[1], pAllBg: tab(per, 'all')[0], pAllFg: tab(per, 'all')[1],
slices: slices, dName: ds.name, dCases: ds.n, dShare: Math.round(ds.n / total * 100) + '%', dLoss: ds.loss, dTop: ds.top
};
}

export default function Dashboard() {
  const app = useApp();
  const [s, setS] = useState(INITIAL_STATE);
  const setState = (patch) => setS((prev) => ({ ...prev, ...patch }));
  useEffect(() => { document.title = "Investigation dashboard | TN Cyber Crime Wing"; }, []);
  const v = { ...baseValues(s, setState, app), ...pageValues(s, setState, app.t) };
  return (
    <Layout v={v} active="Main.dc.html">
      <div className="page-dashboard" style={{ display: 'contents' }}>
        {v.lookupOpen ? (
          <>
            <section className="panel">
              <div className="ph">
                <span>
                  Search results
                </span>
                <button className="lnk" type="button" onClick={v.closeLookup} style={{ color: "#fff" }}>
                  Close
                </button>
              </div>
              <div className="pb" style={{ display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "flex-end", borderBottom: "1px solid #E1E6ED" }}>
                <label className="lb" style={{ flex: "1 1 360px" }}>
                  Phone number, UPI ID, bank account, website or username
                  <input value={v.lkVal} onChange={v.lkChange} />
                </label>
                {' '}
                <button className="btn pri" type="button" onClick={v.lkRun}>
                  Search
                </button>
              </div>
              <div className="pb" style={{ fontSize: "14px", paddingBottom: "8px" }}>
                {v.lkSummary}
              </div>
              {v.lkHas ? (
                <>
                  <div style={{ overflowX: "auto" }}>
                    <table className="gt" style={{ minWidth: "640px" }}>
                      <thead>
                        <tr>
                          <th scope="col" style={{ width: "20%" }}>
                            Found in
                          </th>
                          <th scope="col" style={{ width: "26%" }}>
                            Record
                          </th>
                          <th scope="col" style={{ width: "34%" }}>
                            Details
                          </th>
                          <th scope="col" style={{ width: "20%" }}>
                            Open
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {(v.lkRows || []).map((r, r_i) => (
                          <Fragment key={r_i}>
                            <tr>
                              <td>
                                {r.kind}
                              </td>
                              <td style={{ fontWeight: "600" }}>
                                {r.rec}
                              </td>
                              <td>
                                {r.det}
                              </td>
                              <td>
                                <a href={r.href}>
                                  {r.open}
                                </a>
                              </td>
                            </tr>
                          </Fragment>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : null}
            </section>
          </>
        ) : null}
        <div style={{ display: "flex", flexWrap: "wrap", gap: "20px", alignItems: "flex-start" }}>
          <div style={{ flex: "999 1 620px", minWidth: "0", display: "flex", flexDirection: "column", gap: "20px" }}>
            <section className="panel">
              <div className="ph">
                <span>
                  Active chats with fraudsters
                </span>
                <span className="lt">
                  {v.engSummary}
                </span>
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "flex-end", padding: "12px 16px", borderBottom: "1px solid #E1E6ED", background: "#F6F8FB" }}>
                <label className="lb" style={{ flex: "0 1 200px" }}>
                  Show chats from
                  <select onChange={v.pSel}>
                    <option value="today">
                      {v.tToday}
                    </option>
                    <option value="yest">
                      {v.tYest}
                    </option>
                    <option value="week">
                      {v.tWeek}
                    </option>
                    <option value="all">
                      {v.tAll}
                    </option>
                  </select>
                </label>
                {' '}
                <label className="lb" style={{ flex: "1 1 320px" }}>
                  Find a chat by case number
                  <input value={v.cqVal} onChange={v.cqChange} placeholder="For example CASE-2026-000142 or 000142" />
                </label>
                {' '}
                <button className="btn pri" type="button" onClick={v.cqRun}>
                  Find
                </button>
                {v.cqOn ? (
                  <>
                    <button className="btn" type="button" onClick={v.cqClear}>
                      Clear
                    </button>
                  </>
                ) : null}
              </div>
              <div style={{ overflowX: "auto" }}>
                <table className="gt" style={{ minWidth: "600px" }}>
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: "28%" }}>
                        Case and account
                      </th>
                      <th scope="col" style={{ width: "40%" }}>
                        Last message
                      </th>
                      <th scope="col" style={{ width: "14%" }}>
                        Time
                      </th>
                      <th scope="col" style={{ width: "18%" }}>
                        Who is chatting
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {(v.rows || []).map((r, r_i) => (
                      <Fragment key={r_i}>
                        <tr style={{ background: r.rowBg }}>
                          <td>
                            <a href={r.href} style={{ fontWeight: "600" }}>
                              {r.caseId}
                            </a>
                            {' '}
                            <span className="tag" style={{ color: "#163E7A", display: r.newDisp }}>
                              {r.newText}
                            </span>
                            <br />
                            <span style={{ color: "#4A5868", fontSize: "13px" }}>
                              {r.account}
                            </span>
                          </td>
                          <td style={{ fontWeight: r.fw }}>
                            {r.preview}
                          </td>
                          <td>
                            {r.when}
                          </td>
                          <td style={{ color: r.wc }}>
                            {r.who}
                          </td>
                        </tr>
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
              {v.noRows ? (
                <>
                  <div style={{ fontSize: "14px", color: "#4A5868", padding: "16px" }}>
                    {v.emptyText}
                  </div>
                </>
              ) : null}
            </section>
            <section className="panel">
              <div className="ph">
                <span>
                  Notifications{' '}
                  <span style={{ fontWeight: "400" }}>
                    ({v.unreadCount} new)
                  </span>
                </span>
                <button className="lnk" type="button" onClick={v.markAll} style={{ color: "#fff" }}>
                  Mark all as read
                </button>
              </div>
              <div role="group" aria-label="Show notifications" style={{ display: "flex", flexWrap: "wrap", gap: "6px", padding: "12px 16px", borderBottom: "1px solid #C9D2DE", background: "#F6F8FB" }}>
                {(v.filters || []).map((f, f_i) => (
                  <Fragment key={f_i}>
                    <button className="chipf" type="button" onClick={f.pick} style={{ background: f.bg, color: f.fg }}>
                      {f.label} ({f.n})
                    </button>
                  </Fragment>
                ))}
              </div>
              {(v.notes || []).map((n, n_i) => (
                <Fragment key={n_i}>
                  <div className="note" style={{ background: n.rowBg }}>
                    <span className="dot" style={{ background: n.dot }} />
                    <div style={{ flex: "1", minWidth: "0" }}>
                      <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                        <span className="tag" style={{ color: n.tc }}>
                          {n.type}
                        </span>
                        <span className="hint">
                          {n.when}
                        </span>
                      </div>
                      <div style={{ fontSize: "15px", marginTop: "4px", lineHeight: "1.45", fontWeight: n.fw }}>
                        {n.text}
                      </div>
                      <div className="hint" style={{ marginTop: "2px" }}>
                        {n.caseId}
                      </div>
                    </div>
                    <a className="btn sm" href={n.href} onClick={n.read}>
                      {n.action}
                    </a>
                  </div>
                </Fragment>
              ))}
              {v.noNotes ? (
                <>
                  <div style={{ padding: "16px", fontSize: "14px", color: "#4A5868" }}>
                    Nothing here right now.
                  </div>
                </>
              ) : null}
            </section>
          </div>
          <div style={{ flex: "1 1 380px", minWidth: "0", display: "flex", flexDirection: "column", gap: "20px" }}>
            <section className="panel">
              <div className="ph">
                <span>
                  Approvals
                </span>
              </div>
              <div className="pb" style={{ fontSize: "15px", lineHeight: "1.5", borderBottom: "1px solid #E1E6ED" }}>
                <b style={{ color: "#B3261E" }}>
                  {v.mineN} need your decision.
                </b>
                {' '}{v.othersN} are waiting for someone else.
              </div>
              <div style={{ padding: "10px 16px 4px", fontSize: "13px", fontWeight: "700", color: "#B3261E" }}>
                Waiting for you
              </div>
              {(v.apprMine || []).map((a, a_i) => (
                <Fragment key={a_i}>
                  <div style={{ padding: "10px 16px", borderBottom: "1px solid #E1E6ED", display: "flex", gap: "10px", alignItems: "center", justifyContent: "space-between" }}>
                    <div style={{ minWidth: "0" }}>
                      <div style={{ fontSize: "14px", fontWeight: "600" }}>
                        {a.what}
                      </div>
                      <div className="hint" style={{ marginTop: "2px" }}>
                        {a.detail}
                      </div>
                    </div>
                    <a className="btn sm pri" href={a.href} style={{ flex: "0 0 auto" }}>
                      {a.action}
                    </a>
                  </div>
                </Fragment>
              ))}
              <div style={{ padding: "14px 16px 4px", fontSize: "13px", fontWeight: "700", color: "#4A5868" }}>
                Waiting for someone else
              </div>
              {(v.apprOthers || []).map((a, a_i) => (
                <Fragment key={a_i}>
                  <div style={{ padding: "10px 16px", borderBottom: "1px solid #E1E6ED" }}>
                    <div style={{ fontSize: "14px" }}>
                      {a.what}
                    </div>
                    <div className="hint" style={{ marginTop: "2px" }}>
                      With{' '}
                      <b style={{ color: "#1B2733" }}>
                        {a.who}
                      </b>
                      , since {a.since}
                    </div>
                  </div>
                </Fragment>
              ))}
              <div style={{ padding: "12px 16px", fontSize: "14px", color: "#1E6B3A" }}>
                {v.doneToday}
              </div>
            </section>
            <section className="panel">
              <div className="ph">
                <span>
                  Cases by district, December 2026
                </span>
              </div>
              <div className="pb" style={{ display: "flex", flexWrap: "wrap", gap: "16px", alignItems: "center" }}>
                <svg viewBox="0 0 200 200" width="200" height="200" role="img" aria-label="Pie chart of cases by district" style={{ flex: "0 0 auto" }}>
                  {(v.slices || []).map((p, p_i) => (
                    <Fragment key={p_i}>
                      <path d={p.d} fill={p.c} stroke="#fff" strokeWidth={p.sw} onClick={p.pick} style={{ cursor: "pointer" }} />
                    </Fragment>
                  ))}
                </svg>
                <div style={{ flex: "1 1 140px", minWidth: "0" }}>
                  {(v.slices || []).map((p, p_i) => (
                    <Fragment key={p_i}>
                      <button className="leg" type="button" onClick={p.pick} style={{ fontWeight: p.fw }}>
                        <span style={{ width: "14px", height: "14px", background: p.c, flex: "0 0 auto" }} />
                        <span style={{ flex: "1" }}>
                          {p.name}
                        </span>
                        <span>
                          {p.n}
                        </span>
                      </button>
                    </Fragment>
                  ))}
                </div>
              </div>
              <div style={{ padding: "12px 16px", borderTop: "1px solid #E1E6ED", background: "#F6F8FB", fontSize: "14px", lineHeight: "1.6" }}>
                <b style={{ fontSize: "15px" }}>
                  {v.dName}
                </b>
                : {v.dCases} cases ({v.dShare} of all), {v.dLoss} reported lost.
                <br />
                Most common: {v.dTop}.
                <br />
                <a href="#" onClick={noNav}>
                  See {v.dName} cases
                </a>
              </div>
              <div style={{ padding: "8px 16px 12px", fontSize: "13px", color: "#4A5868" }}>
                Press a district in the chart or the list to see its details.
              </div>
            </section>
          </div>
        </div>
      </div>
    </Layout>
  );
}
