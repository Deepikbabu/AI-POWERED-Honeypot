// Page frame: accessibility bar, header with search, main menu, footer and the new-message pop-up.
// Converted from the approved sample design. Every page renders inside it.
import { Fragment } from 'react';
import { noNav } from '../app/util.js';

export default function Layout({ v, active, children }) {
  return (
    <>
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <div style={{ background: "#0B2550", color: "#DCE4F0", fontSize: "13px" }}>
        <div className="wrap" style={{ display: "flex", flexWrap: "wrap", gap: "6px 18px", alignItems: "center", justifyContent: "space-between", paddingTop: "6px", paddingBottom: "6px" }}>
          <div style={{ display: "flex", gap: "18px", flexWrap: "wrap" }}>
            <a href="#main" style={{ color: "#DCE4F0" }}>
              {v.tSkip}
            </a>
            <span>
              Prototype for evaluation. Not an official system.
            </span>
          </div>
          <div style={{ display: "flex", gap: "6px", alignItems: "center", flexWrap: "wrap" }}>
            <span>
              {v.tText}
            </span>
            {' '}
            <button className="acc" type="button" onClick={v.smaller} aria-label="Decrease text size">
              A-
            </button>
            {' '}
            <button className="acc" type="button" onClick={v.normal} aria-label="Normal text size">
              A
            </button>
            {' '}
            <button className="acc" type="button" onClick={v.bigger} aria-label="Increase text size">
              A+
            </button>
            {' '}
            <span style={{ width: "1px", height: "18px", background: "#5E7598", margin: "0 6px" }} />
            {' '}
            <button className="acc" type="button" onClick={v.toEn} style={{ background: v.enBg }}>
              English
            </button>
            {' '}
            <button className="acc" type="button" onClick={v.toTa} style={{ background: v.taBg }}>
              தமிழ்
            </button>
          </div>
        </div>
      </div>
      <header style={{ background: "#fff", borderBottom: "4px solid #C8962C" }}>
        <div className="wrap" style={{ display: "flex", flexWrap: "wrap", gap: "16px", alignItems: "center", justifyContent: "space-between", paddingTop: "14px", paddingBottom: "14px" }}>
          <div style={{ display: "flex", gap: "16px", alignItems: "center" }}>
            <div data-picture-slot="contain" style={{ width: "72px", height: "72px", background: "#EEF2F7", border: "1px dashed #8A9AB0", display: "flex", alignItems: "center", justifyContent: "center", fontSize: "11px", color: "#4A5868", textAlign: "center" }}>
              Approved emblem
            </div>
            <div>
              <div style={{ fontFamily: "'Noto Sans Tamil',sans-serif", fontSize: "18px", fontWeight: "700", color: "#163E7A" }}>
                தமிழ்நாடு இணையவழிக் குற்றப் பிரிவு
              </div>
              <div style={{ fontSize: "20px", fontWeight: "700", color: "#163E7A" }}>
                Tamil Nadu Cyber Crime Wing
              </div>
              <div style={{ fontSize: "14px", color: "#4A5868", marginTop: "2px" }}>
                Online fraud investigation: the AI chats with fraudsters, officers decide
              </div>
            </div>
          </div>
          <div style={{ display: "flex", gap: "14px", alignItems: "center", flexWrap: "wrap" }}>
            <div style={{ display: "flex" }} role="search">
              <label htmlFor="q" style={{ position: "absolute", left: "-9999px" }}>
                Search
              </label>
              {' '}
              <input id="q" placeholder={v.tSearch} value={v.qVal} onChange={v.qChange} style={{ width: "300px", minHeight: "40px", border: "1px solid #8A9AB0", borderRight: "0", padding: "0 12px", font: "14px 'Noto Sans','Noto Sans Tamil',sans-serif", boxSizing: "border-box" }} />
              {' '}
              <button className="btn pri" type="button" onClick={v.qSearch}>
                {v.tFind}
              </button>
            </div>
            <div style={{ fontSize: "13px", lineHeight: "1.4", borderLeft: "1px solid #C9D2DE", paddingLeft: "14px" }}>
              <div style={{ fontWeight: "600" }}>
                SI R. Kavitha
              </div>
              <div style={{ color: "#4A5868" }}>
                Cyber Crime PS, Coimbatore City
              </div>
              <a href="#" onClick={noNav} style={{ fontSize: "13px" }}>
                {v.tLogout}
              </a>
            </div>
          </div>
        </div>
      </header>
      <nav className="nav" aria-label="Main" style={{ background: "#163E7A" }}>
        <div className="wrap" style={{ display: "flex", flexWrap: "wrap", paddingLeft: "8px", paddingRight: "8px" }}>
          <a className={active === "Main.dc.html" ? 'on' : undefined} href="#/">{v.nHome}</a>
          <a className={active === "NewCase.dc.html" ? 'on' : undefined} href="#/cases/new">{v.nCases}</a>
          <a className={active === "Conversation.dc.html" ? 'on' : undefined} href="#/chats">{v.nConv}</a>
          <a className={active === "Correlation.dc.html" ? 'on' : undefined} href="#/links">{v.nCorr}</a>
          <a className={active === "Profile.dc.html" ? 'on' : undefined} href="#/reports">{v.nRep}</a>
          <a className={active === "#" ? 'on' : undefined} href="#" onClick={noNav}>{v.nHelp}</a>
        </div>
      </nav>
      <main id="main" style={{ flex: "1", zoom: v.zoom }}>
        <div className="wrap" style={{ paddingTop: "16px", paddingBottom: "32px", display: "flex", flexDirection: "column", gap: "20px" }}>
          {children}
        </div>
      </main>
      {v.popupOn ? (
        <>
          <div role="status" style={{ position: "fixed", right: "24px", bottom: "24px", width: "340px", background: "#fff", border: "1px solid #163E7A", boxShadow: "0 6px 20px rgba(11,37,80,.25)", zIndex: "10" }}>
            <div style={{ background: "#163E7A", color: "#fff", padding: "8px 12px", fontSize: "13px", fontWeight: "600", display: "flex", justifyContent: "space-between" }}>
              New message
              <button type="button" onClick={v.closePopup} aria-label="Close" style={{ background: "none", border: "0", color: "#fff", cursor: "pointer", font: "600 16px 'Noto Sans',sans-serif" }}>
                ×
              </button>
            </div>
            <div style={{ padding: "12px", fontSize: "14px", lineHeight: "1.5" }}>
              <b>
                @syn_apex_work94
              </b>
              {' '}on Telegram sent a bank account number.
              <br />
              <span className="hint">
                CASE-2026-000142, just now
              </span>
            </div>
            <div style={{ padding: "0 12px 12px", display: "flex", gap: "8px" }}>
              <a className="btn sm pri" href="#/chats">
                Open chat
              </a>
              <button className="btn sm" type="button" onClick={v.closePopup}>
                Later
              </button>
            </div>
          </div>
        </>
      ) : null}
      <footer style={{ background: "#163E7A", color: "#DCE4F0", fontSize: "13px", borderTop: "4px solid #C8962C" }}>
        <div className="wrap" style={{ display: "flex", flexWrap: "wrap", gap: "12px 24px", justifyContent: "space-between", paddingTop: "16px", paddingBottom: "16px" }}>
          <div style={{ display: "flex", gap: "18px", flexWrap: "wrap" }}>
            <a href="#" onClick={noNav} style={{ color: "#fff" }}>
              Help
            </a>
            <a href="#" onClick={noNav} style={{ color: "#fff" }}>
              Accessibility statement
            </a>
            <a href="#" onClick={noNav} style={{ color: "#fff" }}>
              Privacy policy
            </a>
            <a href="#" onClick={noNav} style={{ color: "#fff" }}>
              Audit log
            </a>
          </div>
          <div style={{ lineHeight: "1.6", textAlign: "right" }}>
            Prototype built for the Tamil Nadu Cyber Crime Wing hackathon. All data shown is synthetic.
            <br />
            AI runs on a local server. Cloud AI is turned off. Last updated 21 December 2026, 11:20.
          </div>
        </div>
      </footer>
    </div>
    </>
  );
}
