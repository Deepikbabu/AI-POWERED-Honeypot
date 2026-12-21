// App-wide settings shared by every page: language, text size and the new-message pop-up.
import { createContext, useContext, useMemo, useState } from 'react';

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [lang, setLang] = useState('en');
  const [zoom, setZoom] = useState(1);
  const [popup, setPopup] = useState(true); // closing it on one page keeps it closed on the others
  const value = useMemo(() => {
    const ta = lang === 'ta';
    const t = (en, tm) => (ta ? tm : en);
    return { lang, setLang, zoom, setZoom, popup, setPopup, t };
  }, [lang, zoom, popup]);
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside <AppProvider>');
  return ctx;
}

// Labels and handlers used by the page frame (header, menu, footer) on every page.
export function baseValues(s, setState, app) {
  const { t, lang, zoom } = app;
  const ta = lang === 'ta';
  return {
    tSkip: t('Skip to main content', 'முதன்மை உள்ளடக்கத்திற்குச் செல்ல'),
    tText: t('Text size', 'எழுத்து அளவு'),
    tSearch: t('Case number, phone, UPI ID or handle', 'வழக்கு எண், தொலைபேசி, UPI ID'),
    tFind: t('Search', 'தேடு'),
    tLogout: t('Log out', 'வெளியேறு'),
    nHome: t('Home', 'முகப்பு'),
    nCases: t('Cases', 'வழக்குகள்'),
    nConv: t('Chats with suspects', 'சந்தேக நபர்களுடன் உரையாடல்கள்'),
    nCorr: t('Matches with past complaints', 'பழைய புகார்களுடன் பொருத்தம்'),
    nRep: t('Reports', 'அறிக்கைகள்'),
    nHelp: t('Help', 'உதவி'),
    enBg: ta ? 'transparent' : '#163E7A',
    taBg: ta ? '#163E7A' : 'transparent',
    toEn: () => app.setLang('en'),
    toTa: () => app.setLang('ta'),
    zoom: String(zoom),
    smaller: () => app.setZoom(Math.max(0.9, +(zoom - 0.1).toFixed(1))),
    normal: () => app.setZoom(1),
    bigger: () => app.setZoom(Math.min(1.3, +(zoom + 0.1).toFixed(1))),
    qVal: s.q || '',
    qChange: (e) => setState({ q: e.target.value }),
    qSearch: () => {},
    popupOn: app.popup,
    closePopup: () => app.setPopup(false),
  };
}
