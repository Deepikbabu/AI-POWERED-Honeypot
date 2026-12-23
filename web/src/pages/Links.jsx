// Links between records
// All data on this page is SYNTHETIC demo data. Replace the constants in pageValues()
// with calls to the API (see src/app/api.js) when the backend is ready.
import { Fragment, useEffect, useState } from 'react';
import Layout from '../components/Layout.jsx';
import { useApp, baseValues } from '../app/AppContext.jsx';
import { noNav } from '../app/util.js';

const INITIAL_STATE = { tab: 'past', q: '', chk: { w3: 'no' }, sent: false, idec: '', how: true };

// Everything the page shows is worked out here from the page state `s`.
function pageValues(s, setState, t) {
const L = (id, tab, str, kind, what, a, b, why, ev, fixed) => ({ id: id, tab: tab, str: str, kind: kind, what: what, a: a, b: b, why: why, ev: ev || [], fixed: fixed || '' });
const ALL = [
L('p1', 'past', 'strong', 'Same detail', 'UPI ID synvijay758@ybl', 'Telegram chat @syn_apex_work94, message 5 (CASE-2026-000142)', '4 complaints: Coimbatore, Madurai, Salem, Vellore', '₹3.2 lakh reported lost, all part-time job fraud.', [['Telegram message 5', '92fd…0e7c'], ['Complaint NCRP …0417', 'a71c…3e02'], ['Complaint NCRP …0388', '5d0b…91fa'], ['Complaint NCRP …0398', 'c3e8…0d47'], ['Complaint NCRP …0452', '18f6…b2c9']]),
L('p2', 'past', 'strong', 'Same detail', 'Phone +91 90000 53183', 'WhatsApp chat, message 2 (CASE-2026-000139)', 'Complaint NCRP …2210, Thoothukudi, 2 Oct 2026', 'The victim wrote it as 090000 53183. Same number.', [['WhatsApp message 2', '2e91…d5c0'], ['Complaint NCRP …2210', '6b3a…e8d1']]),
L('p3', 'past', 'medium', 'Same scam pattern', 'Same task script', 'Telegram chat @syn_taskhub_tn (CASE-2026-000131)', 'WhatsApp chat +91 90000 77120', 'Same steps on two platforms: like videos, pay a fee, VIP task, slot closing. No shared phone, UPI ID or website.', [['Telegram messages 1 to 6', '6c3e…90b4'], ['WhatsApp message 1', 'b58a…1c77']]),
L('p4', 'past', 'strong', 'Same detail', 'Bank account 9990004477793080', 'bank_statement_dec.pdf (CASE-2026-000143)', '3 complaints: Chennai, Tiruppur, Erode', '₹1.9 lakh reported lost.', [['bank_statement_dec.pdf', 'c92b…07d1'], ['Complaint NCRP …0730', '9e14…a6b3']]),
L('p5', 'past', 'weak', 'Same name they claim', 'Name "Vijay Kumar"', 'Telegram chat @syn_apex_work94, message 7', '12 past complaints mention this name', 'A very common name. Use only with a stronger match.', [['Telegram message 7', 'c6e9…41d2']]),
L('l1', 'live', 'strong', 'Same detail', 'UPI ID synvijay758@ybl', 'New complaint NCRP 31112600519, Tiruppur, ₹38,000. Arrived today 14:02', 'Telegram chat @syn_apex_work94 and 4 older complaints', 'The new complaint names the same UPI ID.', [['Complaint NCRP …0519', '0f5d…c218']]),
L('l2', 'live', 'strong', 'Same detail', 'UPI ID loanfast.pay@oksbi', 'Telegram chat @syn_loanfast_tn, new message at 13:40', 'Complaint NCRP …0611, Madurai, loan app fraud', 'The suspect sent the same UPI ID asked for in the complaint.', [['Telegram message 4', '7d21…5a9e'], ['Complaint NCRP …0611', 'e3b0…442c']]),
L('l3', 'live', 'medium', 'Same scam pattern', 'Same fake sale message', 'Instagram chat syn.deal.deal66, new chat at 12:15', '2 complaints in Chennai, fake online shop', 'Wording is almost the same: 70% off, pay first, no cash on delivery.', [['Instagram message 1', '0d6b…f4e3']]),
L('w1', 'web', 'strong', 'Same website', 'synworkzen.example', 'Telegram chat @syn_apex_work94, message 5, and the complaint', 'pay.synworkzen.example in Instagram chat syn.deal.deal66', 'Same main website. Page snapshots were saved.', [['Snapshot of synworkzen.example/register', '2f6c…d810'], ['Snapshot of pay.synworkzen.example', '8a40…17be']]),
L('w2', 'web', 'medium', 'Same payment page', 'taskzen-pay.example', 'Reported in complaint NCRP …0398, Salem', 'synworkzen.example', 'Different website name, but its payment page shows the same UPI ID synvijay758@ybl.', [['Snapshot of taskzen-pay.example', '41c9…e07a']]),
L('w3', 'web', 'weak', 'Common website', 'amazon.in', '2 chats mention it', 'Not linked', 'A well-known shopping site. Shown for context only.', [], 'auto')
];
const T = { past: 'Past records', live: 'Live: new chats and complaints', web: 'Websites' };
const S = { strong: ['Strong match', '#1E6B3A'], medium: ['Possible match', '#8A5A00'], weak: ['Weak, context only', '#4A5868'] };
const q = (s.q || '').trim().toLowerCase().replace(/\s+/g, '');
const inQ = (x) => !q || (x.what + x.a + x.b + x.why).toLowerCase().replace(/\s+/g, '').includes(q);
const list = ALL.filter((x) => x.tab === s.tab && (s.tab !== 'past' || inQ(x)));
const set = (id, v) => () => setState({ chk: Object.assign({}, s.chk, { [id]: v }) });
const locked = s.sent && s.idec !== 'back';
const yes = ALL.filter((x) => s.chk[x.id] === 'yes');
const no = ALL.filter((x) => s.chk[x.id] === 'no' && !x.fixed);
const left = ALL.filter((x) => !x.fixed).length - yes.length - no.length;
const evRows = [];
yes.forEach((x) => x.ev.forEach((e, i) => evRows.push({ link: i === 0 ? x.what : '', fw: i === 0 ? '600' : '400', item: e[0], sha: e[1] })));
return {
howOpen: s.how, toggleHow: () => setState({ how: !s.how }), howLabel: s.how ? 'Hide how records are matched' : 'How are records matched?',
tabs: ['past', 'live', 'web'].map((k) => ({ label: T[k], n: ALL.filter((x) => x.tab === k).length, bg: s.tab === k ? '#163E7A' : '#fff', fg: s.tab === k ? '#fff' : '#163E7A', pick: () => setState({ tab: k }) })),
tabNote: s.tab === 'past' ? 'New chats and cases compared with complaints and chats already on record. Search to find a past record.' : s.tab === 'live' ? 'Checked automatically the moment a new chat message or complaint arrives. Last check at 14:05.' : 'Websites found in chats and complaints, compared with each other.',
colA: s.tab === 'live' ? 'What just arrived' : s.tab === 'web' ? 'Where it was found' : 'New record',
colB: s.tab === 'live' ? 'Matches' : s.tab === 'web' ? 'Related to' : 'Past record',
showSearch: s.tab === 'past', qv: s.q, typeQ: (e) => setState({ q: e.target.value }), hasQ: !!q, clearQ: () => setState({ q: '' }),
items: list.map((x) => { const v = s.chk[x.id]; return { strength: S[x.str][0], sc: S[x.str][1], kind: x.kind, what: x.what, a: x.a, b: x.b, why: x.why,
bg: v === 'yes' ? '#EAF5EE' : v === 'no' ? '#F6F8FB' : 'transparent',
open: !v && !locked, done: !!v, canUndo: !locked && !x.fixed,
result: x.fixed ? 'Not used: common website' : v === 'yes' ? 'Correct' : 'Not correct', rc: v === 'yes' ? '#1E6B3A' : '#4A5868',
yes: set(x.id, 'yes'), no: set(x.id, 'no'), undo: set(x.id, '') }; }),
noItems: list.length === 0, noItemsText: q ? 'Nothing in past records matches "' + s.q + '". Try a phone number, UPI ID, website or case number.' : 'Nothing here right now.',
checkSummary: s.idec === 'ok' ? (yes.length + (yes.length === 1 ? ' link was' : ' links were') + ' approved and added to the report.') : locked ? (yes.length + (yes.length === 1 ? ' link sent.' : ' links sent.') + ' Waiting for the Inspector.') : (yes.length + ' marked correct, ' + no.length + ' not correct, ' + left + ' not checked yet. Only links marked correct are sent.'),
yesCount: String(yes.length), sendLabel: 'Send ' + yes.length + (yes.length === 1 ? ' correct link' : ' correct links') + ' to the Inspector', canSend: !locked && yes.length > 0,
send: () => setState({ sent: true, idec: '' }),
apprTag: s.idec === 'ok' ? 'Approved' : s.idec === 'back' ? 'Sent back' : s.sent ? 'Waiting for the Inspector' : 'Not sent yet',
inspOn: s.sent && !s.idec, approved: yes.map((x) => ({ what: x.what, a: x.a, b: x.b })),
approve: () => setState({ idec: 'ok' }), sendBack: () => setState({ idec: 'back' }),
backOn: s.idec === 'back', doneOn: s.idec === 'ok', evRows: evRows
};
}

export default function Links() {
  const app = useApp();
  const [s, setS] = useState(INITIAL_STATE);
  const setState = (patch) => setS((prev) => ({ ...prev, ...patch }));
  useEffect(() => { document.title = "Links between records | TN Cyber Crime Wing"; }, []);
  const v = { ...baseValues(s, setState, app), ...pageValues(s, setState, app.t) };
  return (
    <Layout v={v} active="Correlation.dc.html">
      <div className="page-links" style={{ display: 'contents' }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "12px", alignItems: "flex-end", justifyContent: "space-between" }}>
          <div>
            <div style={{ fontSize: "13px", color: "#4A5868" }}>
              <a href="#/">
                {v.nHome}
              </a>
              {' '}/ {v.nCorr}
            </div>
            <h1 style={{ margin: "6px 0 0", fontSize: "26px", color: "#163E7A" }}>
              Links between records
            </h1>
            <div style={{ fontSize: "14px", color: "#4A5868", marginTop: "4px", maxWidth: "760px", lineHeight: "1.5" }}>
              The system finds records that look connected. You check each link. The Inspector approves. Approved links go into the report with their evidence.
            </div>
          </div>
          <button className="btn sm" type="button" onClick={v.toggleHow}>
            {v.howLabel}
          </button>
        </div>
        {v.howOpen ? (
          <>
            <section className="panel">
              <div className="ph">
                <span>
                  How are records matched?
                </span>
                <button className="lnk" type="button" onClick={v.toggleHow} style={{ color: "#fff" }}>
                  Close
                </button>
              </div>
              <div style={{ overflowX: "auto" }}>
                <table className="gt" style={{ minWidth: "760px" }}>
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: "24%" }}>
                        What is compared
                      </th>
                      <th scope="col" style={{ width: "46%" }}>
                        Example
                      </th>
                      <th scope="col" style={{ width: "30%" }}>
                        How strong
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>
                        <b>
                          Same detail
                        </b>
                        <br />
                        <span className="hint">
                          phone, UPI ID, bank account, wallet, email
                        </span>
                      </td>
                      <td>
                        synvijay758@ybl in a Telegram chat and in 4 complaints. Spaces, +91 and a leading 0 are ignored, so 090000 53183 and +91 90000 53183 count as the same.
                      </td>
                      <td>
                        <span className="str" style={{ color: "#1E6B3A", borderColor: "#1E6B3A" }}>
                          Strong match
                        </span>
                      </td>
                    </tr>
                    <tr>
                      <td>
                        <b>
                          Same website
                        </b>
                        <br />
                        <span className="hint">
                          same main site, same payment page
                        </span>
                      </td>
                      <td>
                        pay.synworkzen.example and synworkzen.example are on the same main site.
                      </td>
                      <td>
                        <span className="str" style={{ color: "#1E6B3A", borderColor: "#1E6B3A" }}>
                          Strong match
                        </span>
                      </td>
                    </tr>
                    <tr>
                      <td>
                        <b>
                          Same scam pattern
                        </b>
                        <br />
                        <span className="hint">
                          same steps and wording, any platform
                        </span>
                      </td>
                      <td>
                        A Telegram chat and a WhatsApp chat use the same task script: like videos, pay a fee, "VIP task", slot closing. Same pattern on different platforms.
                      </td>
                      <td>
                        <span className="str" style={{ color: "#8A5A00", borderColor: "#8A5A00" }}>
                          Possible match
                        </span>
                        <br />
                        <span className="hint">
                          Needs a shared detail, or your judgement
                        </span>
                      </td>
                    </tr>
                    <tr>
                      <td>
                        <b>
                          Same file or image
                        </b>
                        <br />
                        <span className="hint">
                          fingerprint (SHA-256) of a QR code or screenshot
                        </span>
                      </td>
                      <td>
                        The same payment QR image sent in two different chats.
                      </td>
                      <td>
                        <span className="str" style={{ color: "#1E6B3A", borderColor: "#1E6B3A" }}>
                          Strong match
                        </span>
                      </td>
                    </tr>
                    <tr>
                      <td>
                        <b>
                          Same name or office they claim
                        </b>
                      </td>
                      <td>
                        "Vijay Kumar", "Chennai office". Fraudsters reuse common names, so this is never enough alone.
                      </td>
                      <td>
                        <span className="str" style={{ color: "#4A5868", borderColor: "#8A9AB0" }}>
                          Weak, context only
                        </span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div className="pb" style={{ fontSize: "14px", background: "#F6F8FB", borderTop: "1px solid #E1E6ED" }}>
                A link is a lead for investigation. It does not prove two accounts belong to the same person. Well-known sites like amazon.in are never linked automatically.
              </div>
            </section>
          </>
        ) : null}
        <section className="panel">
          <div role="tablist" aria-label="Type of link" style={{ display: "flex", gap: "4px", padding: "12px 16px 0", borderBottom: "1px solid #C9D2DE", flexWrap: "wrap", background: "#F6F8FB" }}>
            {(v.tabs || []).map((t, t_i) => (
              <Fragment key={t_i}>
                <button className="tab" role="tab" type="button" onClick={t.pick} style={{ background: t.bg, color: t.fg }}>
                  {t.label}{' '}
                  <span style={{ fontWeight: "400" }}>
                    ({t.n})
                  </span>
                </button>
              </Fragment>
            ))}
          </div>
          <div className="pb" style={{ borderBottom: "1px solid #E1E6ED", fontSize: "14px", color: "#4A5868" }}>
            {v.tabNote}
          </div>
          {v.showSearch ? (
            <>
              <div className="pb" style={{ borderBottom: "1px solid #E1E6ED", display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "flex-end" }}>
                <label className="lb" style={{ flex: "1 1 420px" }}>
                  Search past records
                  <input value={v.qv} onChange={v.typeQ} placeholder="Phone number, UPI ID, bank account, website, name or case number" />
                </label>
                {v.hasQ ? (
                  <>
                    <button className="btn" type="button" onClick={v.clearQ}>
                      Clear
                    </button>
                  </>
                ) : null}
              </div>
            </>
          ) : null}
          <div style={{ overflowX: "auto" }}>
            <table className="gt" style={{ minWidth: "980px" }}>
              <thead>
                <tr>
                  <th scope="col" style={{ width: "13%" }}>
                    Match
                  </th>
                  <th scope="col" style={{ width: "17%" }}>
                    What is shared
                  </th>
                  <th scope="col" style={{ width: "20%" }}>
                    {v.colA}
                  </th>
                  <th scope="col" style={{ width: "22%" }}>
                    {v.colB}
                  </th>
                  <th scope="col" style={{ width: "28%" }}>
                    Is this link correct?
                  </th>
                </tr>
              </thead>
              <tbody>
                {(v.items || []).map((x, x_i) => (
                  <Fragment key={x_i}>
                    <tr style={{ background: x.bg }}>
                      <td>
                        <span className="str" style={{ color: x.sc, borderColor: x.sc }}>
                          {x.strength}
                        </span>
                        <br />
                        <span className="hint">
                          {x.kind}
                        </span>
                      </td>
                      <td style={{ fontWeight: "600", overflowWrap: "anywhere" }}>
                        {x.what}
                      </td>
                      <td>
                        {x.a}
                      </td>
                      <td>
                        {x.b}
                        <br />
                        <span className="hint">
                          {x.why}
                        </span>
                      </td>
                      <td>
                        {x.open ? (
                          <>
                            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                              <button className="btn sm pri" type="button" onClick={x.yes}>
                                Correct
                              </button>
                              <button className="btn sm" type="button" onClick={x.no}>
                                Not correct
                              </button>
                            </div>
                          </>
                        ) : null}
                        {x.done ? (
                          <>
                            <span style={{ fontWeight: "600", color: x.rc }}>
                              {x.result}
                            </span>
                            {x.canUndo ? (
                              <>
                                <button className="lnk" type="button" onClick={x.undo} style={{ fontSize: "13px" }}>
                                  Change
                                </button>
                              </>
                            ) : null}
                          </>
                        ) : null}
                      </td>
                    </tr>
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
          {v.noItems ? (
            <>
              <div className="pb" style={{ fontSize: "14px", color: "#4A5868" }}>
                {v.noItemsText}
              </div>
            </>
          ) : null}
        </section>
        <section className="panel">
          <div className="ph">
            <span>
              Send for approval
            </span>
            <span style={{ fontWeight: "400" }}>
              {v.apprTag}
            </span>
          </div>
          <div className="pb" style={{ display: "flex", flexWrap: "wrap", gap: "12px", alignItems: "center", justifyContent: "space-between", fontSize: "15px" }}>
            <span>
              {v.checkSummary}
            </span>
            {v.canSend ? (
              <>
                <button className="btn pri" type="button" onClick={v.send}>
                  {v.sendLabel}
                </button>
              </>
            ) : null}
          </div>
          {v.inspOn ? (
            <>
              <div className="pb" style={{ fontSize: "14px", background: "#FFF8E6", borderTop: "1px solid #E8D9AE", borderBottom: "1px solid #E8D9AE" }}>
                This is what{' '}
                <b>
                  Inspector M. Senthil
                </b>
                {' '}sees. Sent by SI R. Kavitha at 16:20.
              </div>
              <table className="gt">
                <thead>
                  <tr>
                    <th scope="col" style={{ width: "30%" }}>
                      Link
                    </th>
                    <th scope="col" style={{ width: "70%" }}>
                      Checked by the officer
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {(v.approved || []).map((y, y_i) => (
                    <Fragment key={y_i}>
                      <tr>
                        <td style={{ fontWeight: "600", wordBreak: "break-all" }}>
                          {y.what}
                        </td>
                        <td>
                          {y.a} and {y.b}
                        </td>
                      </tr>
                    </Fragment>
                  ))}
                </tbody>
              </table>
              <div className="pb" style={{ display: "flex", gap: "8px", justifyContent: "flex-end", flexWrap: "wrap" }}>
                <button className="btn" type="button" onClick={v.sendBack}>
                  Send back to the officer
                </button>
                <button className="btn pri" type="button" onClick={v.approve}>
                  Approve and add to the report
                </button>
              </div>
            </>
          ) : null}
          {v.backOn ? (
            <>
              <div className="pb" style={{ fontSize: "14px", color: "#8A5A00", borderTop: "1px solid #E1E6ED" }}>
                Sent back by Inspector M. Senthil at 16:31. Check the links again and send them.
              </div>
            </>
          ) : null}
        </section>
        {v.doneOn ? (
          <>
            <section className="panel">
              <div className="ph">
                <span>
                  Added to the report
                </span>
                <span style={{ fontWeight: "400" }}>
                  Approved by Inspector M. Senthil at 16:32
                </span>
              </div>
              <div className="pb" style={{ fontSize: "14px", borderBottom: "1px solid #E1E6ED" }}>
                These links and their evidence are now in the case report. Each item keeps its fingerprint (SHA-256), so anyone can check it was not changed.
              </div>
              <div style={{ overflowX: "auto" }}>
                <table className="gt" style={{ minWidth: "760px" }}>
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: "28%" }}>
                        Link
                      </th>
                      <th scope="col" style={{ width: "44%" }}>
                        Evidence
                      </th>
                      <th scope="col" style={{ width: "28%" }}>
                        Fingerprint (SHA-256)
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {(v.evRows || []).map((e, e_i) => (
                      <Fragment key={e_i}>
                        <tr>
                          <td style={{ fontWeight: e.fw, wordBreak: "break-all" }}>
                            {e.link}
                          </td>
                          <td>
                            {e.item}
                          </td>
                          <td>
                            {e.sha}
                          </td>
                        </tr>
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="pb" style={{ display: "flex", justifyContent: "flex-end", borderTop: "1px solid #E1E6ED" }}>
                <a className="btn pri" href="#/reports">
                  Open the report
                </a>
              </div>
            </section>
          </>
        ) : null}
      </div>
    </Layout>
  );
}
