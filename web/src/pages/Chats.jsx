// Chats with suspects
// All data on this page is SYNTHETIC demo data. Replace the constants in pageValues()
// with calls to the API (see src/app/api.js) when the backend is ready.
import { Fragment, useEffect, useState } from 'react';
import Layout from '../components/Layout.jsx';
import { useApp, baseValues } from '../app/AppContext.jsx';
import { noNav } from '../app/util.js';

const INITIAL_STATE = { plat: 'Telegram', chat: 'tg1', seen: { tg1: true }, modes: { tg1: 'auto', web1: 'man' }, showTr: true, why: {}, sel: 0, retried: false, stopped: {}, stopOpen: false, reason: '', sent: {}, typed: '', draftDone: false, q2: '' };

// Everything the page shows is worked out here from the page state `s`.
function pageValues(s, setState, t) {
const P = (text) => text.split(/\[\[|\]\]/).map((t, i) => ({ t: t, cls: i % 2 ? 'mk' : '' }));
const S = (n, time, text, tr, att) => ({ n: n, me: false, by: 'Suspect', time: time, text: text, tr: tr || '', att: att || '' });
const A = (n, time, text, tr, why, st) => ({ n: n, me: true, by: 'AI', time: time, text: text, tr: tr || '', why: why || '', st: st || 'Delivered' });
const D = (k, v, tag, n) => ({ k: k, v: v, tag: tag, n: n || 0 });
const CH = [
{ id: 'tg1', p: 'Telegram', acct: '@syn_apex_work94', caseId: 'CASE-2026-000142', when: '2 min ago', unread: 0, who: 'AI replying',
msgs: [S(1, '10:58', 'Hello! Part-time job from home. Daily ₹2,000–₹5,000 earning. Interested?'),
A(2, '10:59', 'Yes interested. Enna maadhiri velai? Time evlo aagum?', 'Yes, interested. What kind of work? How much time does it take?', 'Nothing was known about the job yet, so the AI asked an open question.'),
S(3, '11:01', 'Simple YouTube like task only. Our office in [[Madurai]]. Message our senior [[t.me/syn_apex_work94]]'),
A(4, '11:02', 'Ok. Registration fee irukka? Company website irundha anuppunga.', 'OK. Is there a registration fee? Send the company website if there is one.', 'No website had been shared yet, so the AI asked for one.'),
S(5, '11:05', 'Register at [[https://synworkzen.example/register]]. First task pay ₹1,000 to [[synvijay758 @ ybl]] and share screenshot.', '', 'payment_qr.jpg'),
A(6, '11:06', 'Company GST number irukka? Pay panradhukku munnadi company details venum.', 'Does the company have a GST number? I need company details before paying.', 'They asked for money. The AI never pays, so it asked who the company is instead.'),
S(7, '11:09', 'GST not needed sir. Name [[Vijay Kumar]] varum. Fast-a pannunga, slot close aagidum. Our [[Chennai]] office confirm pannum.', 'GST is not needed, sir. The name Vijay Kumar will show. Do it fast, the slot will close. Our Chennai office will confirm.'),
A(8, '11:11', 'UPI limit cross aagudhu. Vera account irukka?', 'My UPI limit is exceeded. Do you have another account?', 'A second payment account helps find the people behind the fraud.', 'fail')],
dets: [D('UPI ID', 'synvijay758@ybl', 'Written by them', 5), D('Website', 'synworkzen.example', 'Written by them', 5), D('Telegram link', 't.me/syn_apex_work94', 'Written by them', 3), D('Name', 'Vijay Kumar', 'They claim', 7), D('Office', 'Madurai or Chennai. The two do not match.', 'They claim', 7), D('Type of fraud', 'Part-time job / task fraud', "AI's guess")],
draft: 'Account holder name enna? Bank verify pannanum.', draftTr: 'What is the account holder name? I need to verify it with the bank.' },
{ id: 'tg2', p: 'Telegram', acct: '@syn_loanfast_tn', caseId: 'CASE-2026-000145', when: '1 hour ago', unread: 1, who: 'AI replying',
msgs: [S(1, '09:52', 'Instant loan ₹50,000 without documents. Need?'), A(2, '09:55', 'Aama venum. Evlo naal la kidaikkum?', 'Yes, I need it. How many days will it take?'), S(3, '10:20', 'Loan approved ₹50,000. Processing fee [[₹2,999]] pay pannunga', 'Loan approved ₹50,000. Pay the processing fee of ₹2,999.')],
dets: [D('Amount asked', '₹2,999 processing fee', 'Written by them', 3), D('Type of fraud', 'Loan app fraud', "AI's guess")],
draft: 'Fee anuppa UPI ID enna?', draftTr: 'What UPI ID should I send the fee to?' },
{ id: 'tg3', p: 'Telegram', acct: '@syn_taskhub_tn', caseId: 'CASE-2026-000131', when: 'Sat, 19 Dec', unread: 0, who: 'Finished', done: true,
msgs: [A(11, '19 Dec, 18:02', 'Ok, task screenshot anuppitten.', 'OK, I sent the task screenshot.'), S(12, '19 Dec, 18:05', 'Ok bro, all done')],
dets: [D('Similar wording', 'Same task script as WhatsApp +91 90000 77120', "AI's guess")] },
{ id: 'wa1', p: 'WhatsApp', acct: '+91 90000 53183', caseId: 'CASE-2026-000139', when: 'Yesterday, 18:42', unread: 2, who: 'Paused for safety', paused: true,
msgs: [S(2, 'Yesterday, 18:30', 'Hello, [[Amazon support]] here. Your refund is pending.'), A(3, 'Yesterday, 18:33', 'Enna refund? Order number theriyala.', 'What refund? I do not know the order number.'), S(4, 'Yesterday, 18:42', 'Install this app for KYC verification')],
dets: [D('Phone number', '+91 90000 53183', 'Written by them', 2), D('Name', 'Amazon support', 'They claim', 2), D('Safety', 'Asked to install an app that can control the phone', "AI's guess", 4)],
draft: 'App install panna mudiyadhu. Vera vazhi irukka?', draftTr: 'I cannot install the app. Is there another way?' },
{ id: 'wa2', p: 'WhatsApp', acct: '+91 90000 77120', caseId: 'CASE-2026-000131', when: 'Fri, 18 Dec', unread: 0, who: 'Finished', done: true,
msgs: [S(1, '18 Dec, 15:10', 'Simple YouTube like task only. Daily earning ₹3,000.')], dets: [D('Similar wording', 'Same task script as Telegram @syn_taskhub_tn', "AI's guess")] },
{ id: 'ig1', p: 'Instagram', acct: 'syn.deal.deal66', caseId: 'Not linked to a case yet', when: 'Thu, 17 Dec', unread: 0, who: 'AI replying',
msgs: [S(1, '17 Dec, 12:04', 'Mega sale 70% off! Pay at [[pay.synworkzen.example]]'), A(2, '17 Dec, 12:06', 'Cash on delivery irukka?', 'Is cash on delivery available?')],
dets: [D('Website', 'pay.synworkzen.example', 'Written by them', 1)], draft: 'Seller phone number kudunga.', draftTr: 'Give me the seller phone number.' },
{ id: 'web1', p: 'Website', acct: 'synworkzen.example', caseId: 'CASE-2026-000137', when: '38 min ago', unread: 1, who: 'Officer replying',
msgs: [Object.assign(A(4, '10:40', 'Can you share the seller GST details?'), { by: 'You (SI R. Kavitha)' }), S(5, '10:42', 'GST later sir. First complete the [[registration fee]].')],
dets: [D('Website', 'synworkzen.example', 'Written by them'), D('Amount asked', 'Registration fee, amount not given', 'Written by them', 5)], draft: 'Fee evlo? Receipt kidaikkuma?', draftTr: 'How much is the fee? Will I get a receipt?' },
{ id: 'web2', p: 'Website', acct: 'pay.synworkzen.example', caseId: 'Reported in 1 complaint', when: 'No chat yet', unread: 0, who: 'Not started', none: true, msgs: [], dets: [] }
];
const PL = ['Telegram', 'WhatsApp', 'Instagram', 'Facebook', 'Website'];
const unreadOf = (c) => s.seen[c.id] ? 0 : c.unread;
const cur = CH.find((c) => c.id === s.chat) || CH[0];
const stopped = !!s.stopped[cur.id];
const mode = cur.done || cur.none || stopped ? 'off' : (s.modes[cur.id] || (cur.paused ? 'paused' : 'auto'));
let msgs = cur.msgs.slice();
if (cur.id === 'tg1' && s.retried) { msgs[7] = Object.assign({}, msgs[7], { st: 'Delivered on second try', time: '11:13' }); msgs.push(S(9, '11:15', 'Indha account-ku anuppunga: [[9990004477793080]], IFSC [[SYNR0508109]]', 'Send it to this account: 9990004477793080, IFSC SYNR0508109')); }
msgs = msgs.concat(s.sent[cur.id] || []);
const dets = cur.dets.concat(cur.id === 'tg1' && s.retried ? [D('Bank account (new)', '9990004477793080, IFSC SYNR0508109', 'Written by them', 9)] : []);
const ST = { auto: ['AI replying', '#EAF5EE', '#1E6B3A'], ask: ['You approve each reply', '#EEF2F7', '#163E7A'], man: ['You are replying', '#FFF7E3', '#8A5A00'], paused: ['Paused for safety', '#FCEEEE', '#B3261E'], off: stopped ? ['Stopped', '#FCEEEE', '#B3261E'] : cur.none ? ['No chat yet', '#EEF2F7', '#4A5868'] : ['Finished', '#EEF2F7', '#4A5868'] }[mode];
const seg = (k) => mode === k ? ['#163E7A', '#fff'] : ['#fff', '#163E7A'];
const setMode = (k) => () => setState({ modes: Object.assign({}, s.modes, { [cur.id]: k }) });
const addSent = (m) => setState({ sent: Object.assign({}, s.sent, { [cur.id]: (s.sent[cur.id] || []).concat([m]) }) });
const WC = { 'AI replying': '#1E6B3A', 'Paused for safety': '#B3261E', 'Officer replying': '#8A5A00' };
const q = (s.q2 || '').trim().toLowerCase();
const qn = q.replace(/[\s+]/g, '');
const hitOf = (c) => { if (!q) return ''; if (c.acct.toLowerCase().replace(/[\s+]/g, '').includes(qn) || c.caseId.toLowerCase().includes(q)) return 'match'; const m = c.msgs.find((x) => x.text.toLowerCase().replace(/\[\[|\]\]/g, '').includes(q)); return m ? 'Message ' + m.n + ': "' + m.text.replace(/\[\[|\]\]/g, '').slice(0, 60) + (m.text.length > 60 ? '…' : '') + '"' : ''; };
const list = q ? CH.filter((c) => hitOf(c)) : CH.filter((c) => c.p === s.plat);
const FL = [
{ id: 'tg1', time: 'Today, 11:11', msg: 'UPI limit cross aagudhu. Vera account irukka?', why: 'Telegram did not accept the message. No reason given.', live: true },
{ id: 'ig1', time: '17 Dec, 12:10', msg: 'Seller phone number kudunga.', why: 'Instagram limits messages to new contacts.', now: 'Not sent. Waiting for a reply from them first.', c: '#8A5A00' },
{ id: 'web1', time: 'Today, 10:38', msg: 'Can you share the seller GST details?', why: 'The website chat box did not load.', now: 'Delivered on second try, 10:40', c: '#1E6B3A' }
];
const fails = FL.map((f) => { const c = CH.find((x) => x.id === f.id); const pending = f.live && !s.retried; return { time: f.time, chat: c.p + ': ' + c.acct, caseId: c.caseId, msg: f.msg, why: f.why,
now: f.live ? (s.retried ? 'Delivered on second try, 11:13' : 'Not delivered') : f.now, c: f.live ? (s.retried ? '#1E6B3A' : '#B3261E') : f.c, canRetry: pending, retry: () => setState({ retried: true }),
open: () => setState({ chat: c.id, plat: c.p, q2: '', seen: Object.assign({}, s.seen, { [c.id]: true }), sel: f.live ? 8 : 0 }) }; });
return {
q2: s.q2 || '', typeQ2: (e) => setState({ q2: e.target.value }), clearQ2: () => setState({ q2: '' }),
searching: !!q, noSearch: !q, q2Summary: list.length + (list.length === 1 ? ' chat found' : ' chats found') + ' on all platforms',
noAcctsText: q ? 'No chat matches "' + s.q2 + '". Try a case number, an account name or a phone number.' : 'No chats on ' + (s.plat === 'Website' ? 'websites' : s.plat) + ' yet.',
fails: fails, failSummary: (s.retried ? 'none waiting.' : '1 waiting to be sent again.') + ' ' + FL.length + ' failures recorded in total.',
failBar: s.retried ? '#1E6B3A' : '#B3261E', failWaiting: s.retried ? '0' : '1', logOpen: !!s.logOpen, toggleLog: () => setState({ logOpen: !s.logOpen }), logLabel: s.logOpen ? 'Hide log' : 'View log',
pickPlat: (e) => setState({ plat: e.target.value }),
plats: [s.plat].concat(PL.filter((x) => x !== s.plat)).map((p) => { const l = CH.filter((c) => c.p === p); const n = l.reduce((a, c) => a + unreadOf(c), 0); return { key: p, label: (p === 'Website' ? 'Websites' : p) + ' (' + l.length + (l.length === 1 ? ' chat' : ' chats') + (n ? ', ' + n + ' new' : '') + ')' }; }),
platName: s.plat === 'Website' ? 'websites' : s.plat,
accts: list.map((c) => { const n = unreadOf(c); const sel = c.id === cur.id; const h = hitOf(c); return { acct: q ? c.p + ': ' + c.acct : c.acct, hasHit: !!h && h !== 'match', hit: h, when: c.caseId + ', ' + c.when, who: s.stopped[c.id] ? 'Stopped' : c.who, wc: WC[c.who] || '#4A5868', unread: n, newDisp: n ? 'inline-block' : 'none', bg: sel ? '#EEF2F7' : '#fff', bl: sel ? '#163E7A' : 'transparent', pick: () => setState({ chat: c.id, plat: c.p, seen: Object.assign({}, s.seen, { [c.id]: true }), sel: 0, stopOpen: false, typed: '', draftDone: false }) }; }),
noAccts: list.length === 0,
chatTitle: cur.p === 'Website' ? 'Website chat: ' + cur.acct : cur.p + ': ' + cur.acct,
caseLine: cur.caseId,
statusText: ST[0], statusBg: ST[1], statusFg: ST[2],
canStop: mode !== 'off',
segA: seg('auto')[0], segAf: seg('auto')[1], segB: seg('ask')[0], segBf: seg('ask')[1], segC: seg('man')[0], segCf: seg('man')[1],
setAuto: setMode('auto'), setAsk: setMode('ask'), setMan: setMode('man'),
alertOn: mode === 'paused', alertText: 'The AI stopped replying because the suspect asked to install an app that can control the phone. Choose who replies next, or stop the chat.',
toggleTr: () => setState({ showTr: !s.showTr }),
msgs: msgs.map((m) => ({ by: m.by, time: m.time, parts: P(m.text), tr: m.tr, trOn: s.showTr && !!m.tr, att: m.att, hasAtt: !!m.att,
al: m.me ? 'flex-end' : 'flex-start', bg: m.st === 'fail' && !s.retried ? '#FCEEEE' : m.me ? '#DCE7F5' : '#fff', bc: m.st === 'fail' && !s.retried ? '#B3261E' : m.me ? '#B7C7DD' : '#C9D2DE', wc: m.me ? '#163E7A' : '#4A5868',
ring: s.sel === m.n ? '3px solid #C8962C' : 'none',
st: m.me ? (m.st === 'fail' ? (s.retried ? 'Delivered on second try' : 'Not delivered') : m.st) : '', stc: m.st === 'fail' && !s.retried ? '#B3261E' : '#4A5868', stw: m.st === 'fail' && !s.retried ? '700' : '400',
fail: m.st === 'fail' && !s.retried,
hasWhy: !!m.why, whyOpen: !!m.why && !!s.why[cur.id + m.n], why: m.why, whyL: s.why[cur.id + m.n] ? 'Hide reason' : 'Why this reply?',
whyT: () => setState({ why: Object.assign({}, s.why, { [cur.id + m.n]: !s.why[cur.id + m.n] }) }) })),
retry: () => setState({ retried: true }),
noMsgs: msgs.length === 0, emptyText: cur.none ? 'No chat with this website yet. The Inspector must approve a chat plan first.' : 'No messages yet.',
cAuto: mode === 'auto', cAsk: mode === 'ask' && !s.draftDone && !!cur.draft, cMan: mode === 'man' || mode === 'paused' || (mode === 'ask' && (s.draftDone || !cur.draft)),
draft: cur.draft || '', draftTr: s.showTr ? (cur.draftTr || '') : '',
sendDraft: () => { setState({ draftDone: true, sent: Object.assign({}, s.sent, { [cur.id]: (s.sent[cur.id] || []).concat([A(99, 'Just now', cur.draft, cur.draftTr, '', 'Approved by you, delivered')]) }) }); },
skipDraft: () => setState({ draftDone: true }),
typed: s.typed, type: (e) => setState({ typed: e.target.value }),
sendTyped: () => { if (s.typed.trim()) setState({ typed: '', sent: Object.assign({}, s.sent, { [cur.id]: (s.sent[cur.id] || []).concat([Object.assign(A(98, 'Just now', s.typed.trim(), '', '', 'Delivered'), { by: 'You (SI R. Kavitha)' })]) }) }); },
cOff: mode === 'off', offText: stopped ? 'This chat was stopped. No more messages can be sent.' : cur.none ? 'Nothing to send yet.' : 'This chat has finished. The record is kept.',
stopOpen: s.stopOpen && mode !== 'off', openStop: () => setState({ stopOpen: true }), closeStop: () => setState({ stopOpen: false, reason: '' }),
pickReason: (e) => setState({ reason: e.target.value }), stopOpacity: s.reason ? '1' : '.5',
confirmStop: () => { if (s.reason) setState({ stopped: Object.assign({}, s.stopped, { [cur.id]: true }), stopOpen: false, reason: '' }); },
dets: dets.map((x) => ({ k: x.k, v: x.v, tag: x.tag, tc: x.tag === 'They claim' ? '#8A5A00' : x.tag === "AI's guess" ? '#5B3BB0' : '#163E7A', hasN: !!x.n, go: () => setState({ sel: x.n }) })),
detCount: dets.length ? String(dets.length) : '', noDets: dets.length === 0
};
}

export default function Chats() {
  const app = useApp();
  const [s, setS] = useState(INITIAL_STATE);
  const setState = (patch) => setS((prev) => ({ ...prev, ...patch }));
  useEffect(() => { document.title = "Chats with suspects | TN Cyber Crime Wing"; }, []);
  const v = { ...baseValues(s, setState, app), ...pageValues(s, setState, app.t) };
  return (
    <Layout v={v} active="Conversation.dc.html">
      <div className="page-chats" style={{ display: 'contents' }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "12px", alignItems: "flex-end", justifyContent: "space-between" }}>
          <div>
            <div style={{ fontSize: "13px", color: "#4A5868" }}>
              <a href="#/">
                {v.nHome}
              </a>
              {' '}/ {v.nConv}
            </div>
            <h1 style={{ margin: "6px 0 0", fontSize: "26px", color: "#163E7A" }}>
              {v.nConv}
            </h1>
          </div>
          <button type="button" onClick={v.toggleLog} style={{ display: "inline-flex", gap: "8px", alignItems: "center", border: `1px solid ${v.failBar}`, background: "#fff", padding: "4px 10px", font: "600 13px 'Noto Sans','Noto Sans Tamil',sans-serif", color: "#1B2733", cursor: "pointer" }}>
            <span style={{ width: "8px", height: "8px", borderRadius: "50%", background: v.failBar }} />
            Not delivered: {v.failWaiting}
            <span style={{ color: "#163E7A", textDecoration: "underline", fontWeight: "400" }}>
              {v.logLabel}
            </span>
          </button>
        </div>
        {v.logOpen ? (
          <>
            <section className="panel">
              <div className="ph">
                <span>
                  Messages not delivered
                </span>
                <button className="lnk" type="button" onClick={v.toggleLog} style={{ color: "#fff" }}>
                  Close
                </button>
              </div>
              <div style={{ overflowX: "auto" }}>
                <table className="gt" style={{ minWidth: "820px" }}>
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: "13%" }}>
                        Time
                      </th>
                      <th scope="col" style={{ width: "22%" }}>
                        Chat
                      </th>
                      <th scope="col" style={{ width: "27%" }}>
                        Message
                      </th>
                      <th scope="col" style={{ width: "22%" }}>
                        Why it failed
                      </th>
                      <th scope="col" style={{ width: "16%" }}>
                        Now
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {(v.fails || []).map((f, f_i) => (
                      <Fragment key={f_i}>
                        <tr>
                          <td>
                            {f.time}
                          </td>
                          <td>
                            <button className="lnk" type="button" onClick={f.open}>
                              {f.chat}
                            </button>
                            <br />
                            <span className="hint">
                              {f.caseId}
                            </span>
                          </td>
                          <td>
                            "{f.msg}"
                          </td>
                          <td>
                            {f.why}
                          </td>
                          <td>
                            <span style={{ color: f.c, fontWeight: "600" }}>
                              {f.now}
                            </span>
                            {f.canRetry ? (
                              <>
                                <br />
                                <button className="btn sm" type="button" onClick={f.retry} style={{ marginTop: "4px" }}>
                                  Send again
                                </button>
                              </>
                            ) : null}
                          </td>
                        </tr>
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="pb" style={{ fontSize: "13px", color: "#4A5868", borderTop: "1px solid #E1E6ED" }}>
                Every failed message is kept in this log with its time and reason, even after it is sent again. The full log is in the audit record.
              </div>
            </section>
          </>
        ) : null}
        <div style={{ display: "flex", flexWrap: "wrap", gap: "20px", alignItems: "flex-start" }}>
          <section className="panel" style={{ flex: "1 1 250px", maxWidth: "300px", minWidth: "0" }}>
            <div className="pb" style={{ borderBottom: "1px solid #C9D2DE", background: "#F6F8FB", display: "flex", flexDirection: "column", gap: "12px" }}>
              <label className="lb">
                Find a chat
                <input value={v.q2} onChange={v.typeQ2} placeholder="Case number, account, phone or a word" />
              </label>
              {v.noSearch ? (
                <>
                  <label className="lb">
                    Platform
                    <select onChange={v.pickPlat}>
                      {(v.plats || []).map((p, p_i) => (
                        <Fragment key={p_i}>
                          <option value={p.key}>
                            {p.label}
                          </option>
                        </Fragment>
                      ))}
                    </select>
                  </label>
                </>
              ) : null}
              {v.searching ? (
                <>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "13px" }}>
                    <span>
                      {v.q2Summary}
                    </span>
                    <button className="lnk" type="button" onClick={v.clearQ2}>
                      Clear
                    </button>
                  </div>
                </>
              ) : null}
            </div>
            {(v.accts || []).map((a, a_i) => (
              <Fragment key={a_i}>
                <button className="acct" type="button" onClick={a.pick} style={{ background: a.bg, boxShadow: `inset 4px 0 0 ${a.bl}` }}>
                  <span style={{ display: "flex", justifyContent: "space-between", gap: "8px", alignItems: "center" }}>
                    <b style={{ wordBreak: "break-all" }}>
                      {a.acct}
                    </b>
                    <span style={{ display: a.newDisp, background: "#B3261E", color: "#fff", fontSize: "12px", fontWeight: "700", minWidth: "20px", padding: "1px 6px", textAlign: "center" }}>
                      {a.unread}
                    </span>
                  </span>
                  {' '}
                  <span style={{ display: "block", fontSize: "13px", color: "#4A5868", marginTop: "2px" }}>
                    {a.when}
                  </span>
                  {a.hasHit ? (
                    <>
                      <span style={{ display: "block", fontSize: "13px", marginTop: "4px", background: "#FFF4CC", padding: "2px 6px" }}>
                        {a.hit}
                      </span>
                    </>
                  ) : null}
                  <span style={{ display: "block", fontSize: "13px", color: a.wc, marginTop: "2px" }}>
                    {a.who}
                  </span>
                </button>
              </Fragment>
            ))}
            {v.noAccts ? (
              <>
                <div className="pb" style={{ fontSize: "14px", color: "#4A5868" }}>
                  {v.noAcctsText}
                </div>
              </>
            ) : null}
          </section>
          <section className="panel" style={{ flex: "999 1 520px", minWidth: "0", display: "flex", flexDirection: "column" }}>
            <div className="ph">
              <span>
                {v.chatTitle}
              </span>
              <span style={{ background: v.statusBg, color: v.statusFg, fontSize: "12px", fontWeight: "600", padding: "2px 8px" }}>
                {v.statusText}
              </span>
            </div>
            <div style={{ padding: "10px 16px", borderBottom: "1px solid #E1E6ED", display: "flex", flexWrap: "wrap", gap: "10px 16px", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ fontSize: "14px", color: "#4A5868" }}>
                {v.caseLine}
              </span>
              {' '}
              <span style={{ display: "flex", gap: "12px", alignItems: "center", flexWrap: "wrap" }}>
                <label style={{ display: "flex", gap: "6px", alignItems: "center", fontSize: "13px", cursor: "pointer" }}>
                  <input type="checkbox" defaultChecked onChange={v.toggleTr} style={{ width: "16px", height: "16px" }} />
                  English translation
                </label>
                {v.canStop ? (
                  <>
                    <button className="btn sm ol-red" type="button" onClick={v.openStop}>
                      Stop chat
                    </button>
                  </>
                ) : null}
              </span>
            </div>
            {v.canStop ? (
              <>
                <div style={{ padding: "10px 16px", borderBottom: "1px solid #C9D2DE", background: "#F6F8FB", display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "center" }}>
                  <span style={{ fontSize: "14px", fontWeight: "600" }}>
                    Who replies
                  </span>
                  <div role="group" aria-label="Who replies in this chat" style={{ display: "inline-flex", border: "1px solid #163E7A", background: "#fff" }}>
                    <button className="seg" type="button" onClick={v.setAuto} style={{ background: v.segA, color: v.segAf }}>
                      AI replies
                    </button>
                    {' '}
                    <button className="seg" type="button" onClick={v.setAsk} style={{ background: v.segB, color: v.segBf, borderLeft: "1px solid #163E7A", borderRight: "1px solid #163E7A" }}>
                      I approve each reply
                    </button>
                    {' '}
                    <button className="seg" type="button" onClick={v.setMan} style={{ background: v.segC, color: v.segCf }}>
                      I reply myself
                    </button>
                  </div>
                </div>
              </>
            ) : null}
            {v.stopOpen ? (
              <>
                <div style={{ padding: "12px 16px", borderBottom: "1px solid #B3261E", background: "#FCEEEE", display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "flex-end" }}>
                  <div style={{ flex: "1 1 100%", fontSize: "14px" }}>
                    <b>
                      Stop this chat?
                    </b>
                    {' '}No more messages will be sent. Their messages are still saved.
                  </div>
                  <label className="lb" style={{ flex: "1 1 240px" }}>
                    Reason
                    <select onChange={v.pickReason}>
                      <option value="">
                        Choose a reason
                      </option>
                      <option value="met">
                        Information needed has been collected
                      </option>
                      <option value="risk">
                        Safety risk
                      </option>
                      <option value="scope">
                        Outside the approved plan
                      </option>
                      <option value="other">
                        Other reason
                      </option>
                    </select>
                  </label>
                  {' '}
                  <button className="btn red" type="button" onClick={v.confirmStop} style={{ opacity: v.stopOpacity }}>
                    Stop chat
                  </button>
                  {' '}
                  <button className="btn" type="button" onClick={v.closeStop}>
                    Cancel
                  </button>
                </div>
              </>
            ) : null}
            {v.alertOn ? (
              <>
                <div style={{ padding: "10px 16px", background: "#FCEEEE", borderBottom: "1px solid #E8B4B0", fontSize: "14px", color: "#8A1F18" }}>
                  {v.alertText}
                </div>
              </>
            ) : null}
            <div style={{ padding: "16px", background: "#EEF2F7", display: "flex", flexDirection: "column", gap: "10px", minHeight: "360px" }}>
              {(v.msgs || []).map((m, m_i) => (
                <Fragment key={m_i}>
                  <div style={{ display: "flex", flexDirection: "column", alignItems: m.al }}>
                    <div className="bub" style={{ background: m.bg, borderColor: m.bc, outline: m.ring }}>
                      <span style={{ display: "block", fontSize: "12px", fontWeight: "600", color: m.wc, marginBottom: "2px" }}>
                        {m.by}
                      </span>
                      {' '}
                      <span>
                        {(m.parts || []).map((x, x_i) => (
                          <Fragment key={x_i}>
                            <span className={x.cls}>
                              {x.t}
                            </span>
                          </Fragment>
                        ))}
                      </span>
                      {m.trOn ? (
                        <>
                          <span style={{ display: "block", color: "#4A5868", fontSize: "14px", marginTop: "4px" }}>
                            {m.tr}
                          </span>
                        </>
                      ) : null}
                      {m.hasAtt ? (
                        <>
                          <span style={{ display: "block", marginTop: "6px", fontSize: "13px", border: "1px solid #C9D2DE", background: "#F6F8FB", padding: "6px 8px" }}>
                            Attachment: {m.att}{' '}
                            <a href="#" onClick={noNav}>
                              View
                            </a>
                          </span>
                        </>
                      ) : null}
                      {m.whyOpen ? (
                        <>
                          <span style={{ display: "block", marginTop: "6px", fontSize: "13px", background: "#fff", borderLeft: "3px solid #163E7A", padding: "6px 8px" }}>
                            {m.why}
                          </span>
                        </>
                      ) : null}
                      <span className="bmeta">
                        <span>
                          {m.time}
                        </span>
                        <span style={{ color: m.stc, fontWeight: m.stw }}>
                          {m.st}
                        </span>
                        {m.hasWhy ? (
                          <>
                            <button className="lnk" type="button" onClick={m.whyT} style={{ fontSize: "12px" }}>
                              {m.whyL}
                            </button>
                          </>
                        ) : null}
                        {m.fail ? (
                          <>
                            <button className="btn sm" type="button" onClick={v.retry}>
                              Send again
                            </button>
                          </>
                        ) : null}
                      </span>
                    </div>
                  </div>
                </Fragment>
              ))}
              {v.noMsgs ? (
                <>
                  <div style={{ margin: "auto", fontSize: "14px", color: "#4A5868", textAlign: "center" }}>
                    {v.emptyText}
                  </div>
                </>
              ) : null}
            </div>
            <div style={{ borderTop: "1px solid #C9D2DE", padding: "12px 16px", background: "#fff" }}>
              {v.cAuto ? (
                <>
                  <div style={{ fontSize: "14px", color: "#4A5868" }}>
                    The AI is replying. To type yourself, choose{' '}
                    <b>
                      I reply myself
                    </b>
                    {' '}above.
                  </div>
                </>
              ) : null}
              {v.cAsk ? (
                <>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", alignItems: "center" }}>
                    <div style={{ flex: "1 1 300px", fontSize: "14px" }}>
                      <span style={{ color: "#4A5868" }}>
                        The AI wants to send:
                      </span>
                      <br />
                      <b>
                        {v.draft}
                      </b>
                      <br />
                      <span style={{ color: "#4A5868" }}>
                        {v.draftTr}
                      </span>
                    </div>
                    <button className="btn" type="button" onClick={v.skipDraft}>
                      Do not send
                    </button>
                    <button className="btn pri" type="button" onClick={v.sendDraft}>
                      Send
                    </button>
                  </div>
                </>
              ) : null}
              {v.cMan ? (
                <>
                  <div style={{ display: "flex", gap: "8px" }}>
                    <label htmlFor="msg" style={{ position: "absolute", left: "-9999px" }}>
                      Your message
                    </label>
                    {' '}
                    <input id="msg" value={v.typed} onChange={v.type} placeholder="Type your message" style={{ flex: "1", minHeight: "42px", border: "1px solid #8A9AB0", padding: "0 12px", font: "15px 'Noto Sans','Noto Sans Tamil',sans-serif", boxSizing: "border-box" }} />
                    {' '}
                    <button className="btn pri" type="button" onClick={v.sendTyped}>
                      Send
                    </button>
                  </div>
                </>
              ) : null}
              {v.cOff ? (
                <>
                  <div style={{ fontSize: "14px", color: "#4A5868" }}>
                    {v.offText}
                  </div>
                </>
              ) : null}
              <div style={{ fontSize: "12px", color: "#4A5868", marginTop: "10px" }}>
                Every message is saved unchanged with a SHA-256 fingerprint as evidence.{' '}
                <a href="#" onClick={noNav}>
                  Download transcript
                </a>
              </div>
            </div>
          </section>
          <section className="panel" style={{ flex: "1 1 260px", maxWidth: "320px", minWidth: "0" }}>
            <div className="ph">
              <span>
                Details found
              </span>
              <span style={{ fontWeight: "400" }}>
                {v.detCount}
              </span>
            </div>
            {(v.dets || []).map((x, x_i) => (
              <Fragment key={x_i}>
                <div className="det">
                  <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", fontSize: "13px", color: "#4A5868" }}>
                    <span>
                      {x.k}
                    </span>
                    <span style={{ color: x.tc }}>
                      {x.tag}
                    </span>
                  </div>
                  <div style={{ fontWeight: "600", marginTop: "2px", wordBreak: "break-all" }}>
                    {x.v}
                  </div>
                  {x.hasN ? (
                    <>
                      <button className="lnk" type="button" onClick={x.go} style={{ fontSize: "13px", marginTop: "2px" }}>
                        Show in chat
                      </button>
                    </>
                  ) : null}
                </div>
              </Fragment>
            ))}
            {v.noDets ? (
              <>
                <div className="pb" style={{ fontSize: "14px", color: "#4A5868" }}>
                  Nothing found yet.
                </div>
              </>
            ) : null}
            <div style={{ padding: "10px 16px", fontSize: "12px", color: "#4A5868", lineHeight: "1.6", background: "#F6F8FB" }}>
              <b>
                Written by them
              </b>
              : exactly as the suspect wrote it.{' '}
              <b>
                They claim
              </b>
              : not checked.{' '}
              <b>
                AI's guess
              </b>
              : check before using.
            </div>
          </section>
        </div>
      </div>
    </Layout>
  );
}
